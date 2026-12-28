# SPDX-FileCopyrightText: Copyright (c) 2026 Open Frontiers
# SPDX-License-Identifier: Apache-2.0
"""fill_form in a real Chromium. Set NOCA_TEST_BROWSER to its path; skipped without one."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

BROWSER = os.environ.get("NOCA_TEST_BROWSER")
SCRIPT = r'''
import asyncio, base64, http.server, os, subprocess, tempfile, threading, time

FORM = """<!doctype html><title>Permit</title><form id=f action=/sent method=post>
<label>Name <input id=name name=name></label>
<label>Initial <input id=initial maxlength=1></label>
<label>Day <input id=day type=date></label>
<label>Units <input id=units type=number></label>
<label>Notes <textarea id=notes></textarea></label>
<label>State <select id=state><option value="">Choose<option value=VA>Virginia<option value=WV>West Virginia<option value=WA>Washington</select></label>
<label>Days <select id=days multiple><option>Mon<option>Tue<option>Wed</select></label>
<label><input id=agree type=checkbox> I agree</label>
<label><input id=own type=radio name=tenure value=o> Owner</label>
<label><input id=rent type=radio name=tenure value=r> Renter</label>
<label>Amount <input id=amount></label>
Size <input id=small type=radio name=size value=Small> Small <input id=large type=radio name=size value=Large> Large
<label>Change <input id=change></label>
<label>Phone <input id=phone></label>
<label>Fixed <input id=fixed value=keep readonly></label>
<label>Secret <input id=secret type=password></label>
<label>County <select id=county><option>None<option>Lake<option>Polk</select></label>
<label>City <input id=city></label>
<label>Leave <select id=leave><option>Stay<option>Go</select></label>
<label style="display:none">Unseen <input id=unseen></label>
<button id=send>Send</button></form><form><label>Elsewhere <input id=elsewhere></label></form>
<script>const $ = id => document.getElementById(id); window.typed = 0;
$("name").addEventListener("input", () => window.typed++);
$("amount").onchange = e => { e.target.value = Number(e.target.value).toLocaleString("en-US", {minimumFractionDigits: 2}); };
$("change").onchange = e => { e.target.value = e.target.value.replace("-", ""); };
$("phone").onchange = e => { e.target.value = e.target.value.replace(/(\d{3})(\d{3})(\d{4})/, "($1) $2-$3"); };
$("county").onchange = () => { $("city").value = ""; };
$("leave").onchange = () => { location.href = "/other"; };</script>"""
posts = []


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = (FORM if self.path == "/" else "<title>Other</title><p>Other page").encode()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body)
    def do_POST(self): posts.append(self.path); self.do_GET()
    def log_message(self, *_): pass


async def exercise(address):
    from services.browser_controller import BrowserUseUtil  # reads BROWSER_CDP_URL when imported
    service = BrowserUseUtil(session_id="form-test")
    async def fresh():
        assert not (await service.go_to_url(address)).error
        state = await service.get_current_state()
        assert not state.error, state.error
        browser = await service._ensure_browser()
        return {n.attributes["id"]: i for i, n in browser._cached_selector_map.items() if n.attributes.get("id")}
    async def fill(at, **values):
        result = await service.fill_form([(at[k], v) for k, v in values.items()])
        assert not result.error, result.error
        names = {i: k for k, i in at.items()}
        return {names[f["index"]]: f for f in result.output["fields"]}, result.output["message"]
    at = await fresh()

    # Nothing is touched when an index is wrong or given twice.
    refused = await service.fill_form([(at["name"], "Ada"), (999999, "x")])
    assert refused.status_code == 404 and "nothing was filled" in refused.error
    refused = await service.fill_form([(at["name"], "Ada"), (at["name"], "Bea")])
    assert refused.status_code == 422 and "nothing was filled" in refused.error
    got, _ = await fill(at, city="Reston")
    assert got["city"]["ok"]

    # Half a form is not taken for a whole one: what is still empty is named, with every choice.
    answer = await service.fill_form([(at["name"], "Ada")])
    result, picture = answer.output, base64.b64decode(answer.screenshot)
    assert picture.startswith(b"\x89PNG") and len(picture) > 2000
    empty = {f["name"]: f for f in result["left_empty"]}
    boxes = [(box["name"], box["index"]) for box in result["not_ticked"]]
    assert ("I agree", at["agree"]) in boxes and not {"Name", "Owner", "Renter"} & {name for name, _ in boxes}, boxes
    assert "still empty" in result["message"] and empty["State"]["index"] == at["state"]
    assert empty["State"]["options"] == ["Virginia", "West Virginia", "Washington"]
    assert empty["size"]["options"] == ["Small", "Large"], empty["size"]  # no labels in the page
    got, _ = await fill(at, small="Large"); assert got["small"]["ok"] and got["small"]["value"] == "Large", got
    assert empty["tenure"]["options"] == ["Owner", "Renter"] and len([n for n in empty if n in ("tenure", "Owner", "Renter")]) == 1
    assert not {"City", "Name", "Fixed", "I agree", "County", "Elsewhere", "Unseen", "Send"} & set(empty), empty  # filled, read-only, optional, chosen, another form's, hidden

    good = dict(name="Zoë O'Dell", day="2027-03-09", units="12", notes="Two\nlines", state="Virginia",
                days=["Mon", "Wed"], agree=True, rent=True, secret="hunter2", city="Reston", county="Lake")
    got, message = await fill(at, **good)
    assert message.startswith("11 of 11 "), (message, got)
    assert got["name"]["value"] == "Zoë O'Dell" and got["name"]["name"] == "Name"
    assert got["days"]["value"] == ["Mon", "Wed"] and got["agree"]["value"] is True and got["rent"]["value"] == "Renter"
    assert got["city"]["value"] == "Reston"  # choosing the county emptied it, so it was set again
    assert "hunter2" not in str(got)
    got, _ = await fill(at, own="Owner", agree=False, state="WV")
    assert got["own"]["value"] == "Owner" and got["agree"]["value"] is False and got["state"]["value"] == "West Virginia"

    # The same details are never sent twice, not even with fields left out the second time.
    async def send(at):
        output = (await service.click_element(at["send"])).output
        await asyncio.sleep(.4)
        return output
    at = await fresh(); await fill(at, name="Ada", state="Virginia", city="Reston")
    assert "Clicked" in str(await send(at)) and posts == ["/sent"], posts
    for values in (dict(name="Ada", state="Virginia", city="Reston"), dict(name="Ada", city="Reston")):
        at = await fresh(); await fill(at, **values)
        assert (await send(at))["already_sent"] and posts == ["/sent"], posts
    # Another record, or a corrected value, goes through.
    for n, values in enumerate((dict(name="Bea", state="Virginia", city="Reston"), dict(name="Ada", state="Virginia", city="Vienna")), 2):
        at = await fresh(); await fill(at, **values)
        assert "Clicked" in str(await send(at)) and len(posts) == n, posts
    # A press the page itself stopped sent nothing, so it can be repeated.
    at = await fresh(); await fill(at, name="Cy")
    browser = await service._ensure_browser(); page = await browser.get_or_create_cdp_session()
    async def js(code): await page.cdp_client.send.Runtime.evaluate(params={"expression": code}, session_id=page.session_id)
    await js("document.getElementById('phone').required = true")
    await send(at); assert len(posts) == 3
    await js("document.getElementById('phone').required = false")
    assert "Clicked" in str(await send(at)) and len(posts) == 4, posts
    posts.clear(); at = await fresh()

    # A sent form with something added is asked about once: it can be a retry, or a correction the site wanted.
    base = dict(name="Eve", units="4", city="Reston", state="Virginia", phone="555-2020")
    await fill(at, **base); await send(at); assert posts == ["/sent"], posts
    at = await fresh(); await fill(at, **base, notes="More")
    assert (await send(at))["maybe_already_sent"] and posts == ["/sent"], posts
    assert "Clicked" in str(await send(at)) and len(posts) == 2, posts
    posts.clear(); at = await fresh()

    # Choosing the "Choose" line of a menu leaves it empty, and the result says so.
    output = (await service.fill_form([(at["name"], "Ada"), (at["state"], "Choose")])).output
    assert at["state"] in [field["index"] for field in output["left_empty"]], output
    output = (await service.fill_form([(at["state"], "Virginia")])).output
    assert at["state"] not in [field["index"] for field in output["left_empty"]], output
    at = await fresh()

    # With send_once, a form that was sent and opened again stays unsent, whatever its values. Without it, a new record goes through.
    service.sent_forms.clear(); service.reopened.clear()
    await fill(at, name="Fay", city="Reston"); await service.click_element(at["send"], send_once=True); await asyncio.sleep(.4); assert posts == ["/sent"], posts
    at = await fresh(); await fill(at, name="Gil", city="Vienna")
    assert (await service.click_element(at["send"], send_once=True)).output["already_sent"] and posts == ["/sent"], posts
    assert "Clicked" in str(await send(at)) and len(posts) == 2, posts
    posts.clear(); service.sent_forms.clear(); service.reopened.clear(); at = await fresh()

    # A field's label or its name in the page stands for its number, if it fits only one field. Otherwise nothing is filled.
    output = (await service.fill_form([("Name", "Ada"), ("city", "Reston"), ("tenure", "Renter"), (at["units"], "4")])).output
    assert [f["value"] for f in output["fields"]] == ["Ada", "Reston", "Renter", "4"] and all(f["ok"] for f in output["fields"]), output
    output = (await service.fill_form([("Name", "Bea"), ("Postcode", "1")])).output
    assert output["fields"] == [] and "Postcode" in output["message"] and f"[{at['city']}]" in output["message"], output
    assert (await service.fill_form([(at["units"], "4")])).output["fields"][0]["ok"]
    posts.clear()
    output = (await service.click_element("Sent")).output
    assert not output["clicked"] and f"[{at['send']}] Send" in output["message"] and posts == [], output
    assert "Clicked" in str((await service.click_element("send")).output)
    await asyncio.sleep(.4); assert posts == ["/sent"], posts
    posts.clear(); at = await fresh()

    # A form nobody filled in is not sent at the first press.
    assert (await service.click_element(at["send"])).output["nothing_filled_in"] and posts == []
    at = await fresh()

    # A dropdown takes the choice's text too. Something that is no dropdown is refused, not an unknown failure.
    assert not (await service.select_dropdown_option(at["state"], "west virginia")).error
    assert (await service.fill_form([(at["name"], "Ada")])).output["fields"][0]["ok"]
    for index, choice in ((at["name"], "1"), (at["state"], "Mars")):
        assert (await service.select_dropdown_option(index, choice)).status_code == 422
    await fill(at, **good)

    # What did not work is said, with the value the page still holds.
    got, message = await fill(at, initial="AB", day="March 9", state="Wa", fixed="new", units="many", agree="perhaps", send="x", amount="2350", own="Landlord")
    assert message.startswith("2 of 9 "), (message, got)
    assert got["state"]["name"] == "State" and got["state"]["ok"] and got["state"]["value"] == "Washington"
    assert "at most 1 character" in got["initial"]["problem"] and got["initial"]["value"] == ""
    assert "YYYY-MM-DD" in got["day"]["problem"] and got["day"]["value"] == "2027-03-09"
    assert got["units"]["value"] == "12" and not got["units"]["ok"]
    assert "read-only" in got["fixed"]["problem"] and got["fixed"]["value"] == "keep"
    assert "true or false" in got["agree"]["problem"] and "not a form field" in got["send"]["problem"]
    assert got["amount"]["value"] == "2,350.00" and got["amount"]["ok"]  # the same amount, written the page's way
    assert "Owner | Renter" in got["own"]["problem"]
    got, _ = await fill(at, change="-5", phone="7035550142")
    assert got["change"]["value"] == "5" and not got["change"]["ok"] and "check it" in got["change"]["problem"]
    assert got["phone"]["value"] == "(703) 555-0142" and got["phone"]["ok"]
    got, _ = await fill(at, days=["Mon", "Fri"])
    assert "Mon | Tue | Wed" in got["days"]["problem"] and got["days"]["value"] == ["Mon", "Wed"]

    # A choice that opens another page: said for each field, never reported as filled.
    got, message = await fill(at, leave="Go", name="Late")
    assert not got["leave"]["ok"] and not got["name"]["ok"] and "get the state again" in got["name"]["problem"], got
    await asyncio.sleep(.3)
    assert not posts, "the form was submitted"


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
    chrome = subprocess.Popen([os.environ["NOCA_TEST_BROWSER"], "--headless=new", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=0",
        f"--user-data-dir={profile}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port = os.path.join(profile, "DevToolsActivePort")
        for _ in range(100):
            if os.path.exists(port) and open(port).read().strip(): break
            time.sleep(.1)
        os.environ["BROWSER_CDP_URL"] = "http://127.0.0.1:" + open(port).read().split()[0]
        loop = asyncio.new_event_loop(); loop.run_until_complete(asyncio.wait_for(exercise(f"http://127.0.0.1:{server.server_port}/"), 45))
        print("fill_form passed", flush=True)
        failed = 0
    except BaseException:
        import traceback; traceback.print_exc(); failed = 1
    chrome.terminate(); chrome.wait(10)
os._exit(failed)  # browser-use keeps tasks running that would hold up a normal exit
'''


@unittest.skipUnless(BROWSER, "NOCA_TEST_BROWSER is not set")
class FormFillTests(unittest.TestCase):
    def test_fill_form_in_a_real_browser(self):
        done = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, encoding="utf-8", timeout=60,
                              cwd=Path(__file__).resolve().parents[1] / "browser_controller", env={**os.environ, "ANONYMIZED_TELEMETRY": "false"})
        self.assertEqual(done.returncode, 0, done.stdout[-1500:] + done.stderr[-3000:])


if __name__ == "__main__":
    unittest.main()
