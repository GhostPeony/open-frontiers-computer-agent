"""JavaScript that sets one form field and reports what the field then holds.

It runs in the page with ``this`` bound to the element behind a browser index. Values are
set the way a page expects them: through the native setter, followed by the events that a
person's typing or choosing would cause, so page scripts and frameworks notice them.
"""

# Shared by both functions: find the control behind the element, and read what it holds.
_COMMON = r"""
const clean = text => String(text ?? "").replace(/\s+/g, " ").trim();
const plain = text => clean(text).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const CONTROLS = "input, select, textarea";
let field = this.nodeType === 1 ? this : this.parentElement;
if (field && !field.matches(CONTROLS)) {
  const inside = field.querySelectorAll(CONTROLS);
  field = field.control || (inside.length === 1 ? inside[0] : null);
}
const labelOf = e => {
  const label = e.labels && e.labels[0] && e.labels[0].cloneNode(true);
  if (label) label.querySelectorAll(CONTROLS + ", button").forEach(x => x.remove());
  // Radio buttons share a name, so without a label the value is what tells them apart.
  return clean(label && label.textContent) || clean(e.getAttribute("aria-label") || e.placeholder || (e.type === "radio" && e.value !== "on" && e.value) || e.name || e.id);
};
const isRadio = field && field.type === "radio", isCheckbox = field && field.type === "checkbox";
const group = () => !field.name ? [field] : [...(field.form || field.getRootNode()).querySelectorAll('input[type="radio"]')]
  .filter(e => e.name === field.name && e.form === field.form);
const selected = () => [...field.options].filter(o => o.selected).map(o => clean(o.text));
const holds = () => !field ? null
  : isRadio ? (group().filter(e => e.checked).map(e => labelOf(e) || e.value)[0] ?? null)
  : isCheckbox ? field.checked
  : field.tagName === "SELECT" ? (field.multiple ? selected() : selected()[0] ?? null)
  : field.type === "password" ? (field.value ? "[" + field.value.length + " characters]" : "")
  : field.value;
const report = (ok, problem) => ({ok, problem: problem || null, name: field ? labelOf(field).slice(0, 120) : null, value: holds()});
"""

_MATCH = r"""
// Exact first, then looser. Never a guess between two different options.
const choose = (texts, values, wanted) => {
  const w = clean(wanted), p = plain(wanted);
  const rules = [i => texts[i] === w, i => values[i] === w, i => p && plain(texts[i]) === p,
                 i => p.length > 1 && plain(texts[i]).startsWith(p)];
  for (const rule of rules) {
    const hits = texts.map((_, i) => i).filter(rule);
    if (hits.length) return hits.length === 1 || new Set(hits.map(i => texts[i])).size === 1 ? hits[0] : -2;
  }
  return -1;
};
const offered = texts => texts.filter(Boolean).slice(0, 40).join(" | ");
const unclear = (at, wanted, texts) => (at === -2 ? `"${clean(wanted)}" fits more than one option` : `no option "${clean(wanted)}"`) + `. Options: ${offered(texts)}`;
"""

SET_FIELD = "function (wanted) {" + _COMMON + _MATCH + r"""
if (!field) return report(false, "not a form field; use click or input for it");
if (field.matches(":disabled")) return report(false, "the field is disabled");
const kind = (field.type || "").toLowerCase();
if (["file", "submit", "button", "image", "reset", "hidden"].includes(kind)) return report(false, `a ${kind} control is never set by fill_form`);
const fire = (...types) => types.forEach(t => field.dispatchEvent(new Event(t, {bubbles: true})));

if (isCheckbox) {
  const on = typeof wanted === "boolean" ? wanted : {true: true, yes: true, on: true, checked: true, false: false, no: false, off: false, unchecked: false}[plain(wanted)];
  if (on === undefined) return report(false, "a checkbox needs true or false");
  if (field.checked !== on) field.click();
  return report(field.checked === on, field.checked === on ? null : "the page did not keep the choice");
}
if (isRadio) {
  let target = field;
  if (wanted === false) return report(false, "a radio button can't be cleared; choose another one instead");
  if (wanted !== true) {
    const all = group(), texts = all.map(labelOf), at = choose(texts, all.map(e => e.value), wanted);
    if (at < 0) return report(false, unclear(at, wanted, texts));
    target = all[at];
  }
  if (target.matches(":disabled")) return report(false, "this choice is disabled");
  if (!target.checked) target.click();
  return report(target.checked, target.checked ? null : "the page did not keep the choice");
}
if (field.tagName === "SELECT") {
  const asked = Array.isArray(wanted) ? wanted : [wanted], options = [...field.options], texts = options.map(o => clean(o.text));
  if (!field.multiple && asked.length !== 1) return report(false, "this list takes one choice");
  const hits = asked.map(w => choose(texts, options.map(o => o.value), w)), bad = hits.findIndex(h => h < 0);
  if (bad >= 0) return report(false, unclear(hits[bad], asked[bad], texts));
  if (hits.some(h => options[h].disabled)) return report(false, "this choice is disabled");
  const right = () => field.multiple ? options.every((o, i) => o.selected === hits.includes(i)) : field.selectedIndex === hits[0];
  if (!right()) {
    field.focus();
    if (field.multiple) options.forEach((o, i) => { o.selected = hits.includes(i); }); else field.selectedIndex = hits[0];
    fire("input", "change"); field.blur();
  }
  return report(right(), right() ? null : "the page did not keep the choice");
}
if (Array.isArray(wanted) || typeof wanted === "boolean") return report(false, "this field takes text");
if (field.readOnly) return report(false, "the field is read-only");
const text = String(wanted);
if (field.maxLength > 0 && text.length > field.maxLength) return report(false, `too long: the field takes at most ${field.maxLength} character(s)`);
if (field.value !== text) {
  const proto = field.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const before = field.value;
  field.focus();
  Object.getOwnPropertyDescriptor(proto, "value").set.call(field, text);
  if (text && !field.value) {
    // The browser empties a date, time or number field that is given another format.
    Object.getOwnPropertyDescriptor(proto, "value").set.call(field, before);
    field.blur();
    return report(false, {date: "write the date as YYYY-MM-DD", time: "write the time as HH:MM", month: "write the month as YYYY-MM", number: "this field takes a number"}[kind] || `this ${kind} field does not take that value`);
  }
  field.dispatchEvent(new KeyboardEvent("keydown", {bubbles: true}));
  fire("input");
  field.dispatchEvent(new KeyboardEvent("keyup", {bubbles: true}));
  fire("change"); field.blur();
}
// A page may write the same value its own way: "2350" as "2,350.00", or a phone number with dashes.
const amount = s => /^\$?\s*-?[\d,]*\.?\d+$/.test(s.trim()) ? Number(s.replace(/[$,\s]/g, "")) : NaN;
const phone = s => /^[\d\s()+.-]{7,}$/.test(s) ? s.replace(/\D/g, "") : "";
const same = field.value === text || (isNaN(amount(text)) ? plain(text) && plain(field.value) === plain(text) : !/^0\d/.test(text) && amount(field.value) === amount(text))
  || (phone(text).length >= 7 && phone(field.value) === phone(text));
return report(Boolean(same), same ? null : "the page shows a different value; check it");
}"""

READ_FIELD = "function () {" + _COMMON + " return field && field.isConnected ? report(true) : {ok: false, problem: 'the field is no longer on the page', name: null, value: null}; }"

# Run on a field that was not filled, with one that was. Says what it is if it belongs to the same
# form and is still empty, else null. An unticked box can be an answer, so it is marked.
EMPTY_FIELD = "function (filled) {" + _COMMON + r"""
const mine = field;
field = filled.matches && filled.matches(CONTROLS) ? filled : filled.control || filled;
const same = mine && mine !== field && mine.form === field.form && mine.getRootNode() === field.getRootNode();
field = mine;
if (!same || field.matches(":disabled") || field.readOnly || !field.getClientRects().length) return null;
if (["file", "submit", "button", "image", "reset", "hidden"].includes(field.type)) return null;
const texts = list => list.map(clean).filter(Boolean).slice(0, 40);
const out = {name: labelOf(field).slice(0, 120), key: null, required: field.required};
if (field.type === "checkbox") return field.checked ? null : {...out, box: true};
if (field.type === "radio") {
  const all = group();
  if (all.some(e => e.checked)) return null;
  const legend = field.closest("fieldset")?.querySelector("legend");
  return {...out, name: (clean(legend && legend.textContent) || field.name).slice(0, 120), key: field.name, required: all.some(e => e.required), options: texts(all.map(labelOf))};
}
if (field.tagName === "SELECT") {
  if ([...field.selectedOptions].some(o => o.value !== "")) return null;
  return {...out, options: texts([...field.options].filter(o => o.value !== "" && !o.disabled).map(o => o.text))};
}
return field.value === "" ? out : null;
}"""

# What pressing this element would send. Searches (method get) can be repeated safely, and hidden fields
# change with every page load. __nocaSent counts whether the page really sends a form after the click.
ABOUT_TO_SEND = r"""function () {
  const button = (this.closest ? this : this.parentElement)?.closest('button, input'), form = button && button.form;
  if (!form || !['submit', 'image'].includes(button.type) || (form.getAttribute('method') || '').toLowerCase() === 'get') return {ok: false};
  const values = [];
  for (const e of form.elements) {
    if (e.disabled || ['hidden', 'password', 'submit', 'button', 'image', 'reset', 'fieldset', 'output'].includes(e.type)) continue;
    const name = e.name || e.id;
    if (e.type === 'checkbox' || e.type === 'radio') { if (e.checked) values.push([name, e.value]); }
    else if (e.type === 'select-multiple') for (const o of e.selectedOptions) values.push([name, o.value]);
    else if (e.type === 'file') for (const f of e.files) values.push([name, f.name, f.size]);
    else if (e.value.trim()) values.push([name, e.value.trim()]);
  }
  if (!values.length) return {ok: false};
  const view = this.ownerDocument.defaultView;
  if (view.__nocaSent === undefined) view.addEventListener('submit', () => { view.__nocaSent = 1; }, true);
  view.__nocaSent = 0;
  return {ok: true, page: view.location.href.split('#')[0], values};
}"""

# What an element can be called: a field by its label or its name in the page, a button or link by its text.
CALLED = "function () {" + _COMMON + r"""
const e = this.nodeType === 1 ? this : this.parentElement;
const button = e.matches('button, a, [role="button"], input[type="submit"], input[type="button"], input[type="image"]');
const isField = !button && e.matches(CONTROLS) && !["hidden", "reset"].includes(e.type);
if (!button && !isField) return {ok: false};
const names = button ? [e.innerText, e.tagName === "INPUT" ? e.value : "", e.getAttribute("aria-label")] : [labelOf(e), e.getAttribute("aria-label"), e.placeholder, e.name, e.id];
const forms = [...document.forms];
return {ok: true, button, names: [...new Set(names.map(clean).filter(Boolean))].map(n => n.slice(0, 120)),
        group: e.type === "radio" && e.name ? forms.indexOf(e.form) + " " + e.name : null};
}"""

# On a submit button: what was filled in, chosen or ticked in its form, by label. Leaves out what the page had set itself.
FILLED_IN = "function () {" + _COMMON + r"""
const button = (this.closest ? this : this.parentElement)?.closest('button, input'), out = []; let blank = 0;
for (const e of button && button.form && button.type === 'submit' ? button.form.elements : []) {
  if (!e.disabled && !e.readOnly && e.matches(CONTROLS) && (e.tagName === 'TEXTAREA' || ['text', 'email', 'tel', 'number', 'date', 'url'].includes(e.type)) && !e.value.trim()) blank++;
  if (e.disabled || !e.matches(CONTROLS) || ['hidden', 'password', 'submit', 'button', 'image', 'reset', 'file'].includes(e.type)) continue;
  const name = labelOf(e).slice(0, 200);
  if (e.type === 'checkbox') { if (e.checked && !e.defaultChecked) out.push({name, value: name, ticked: true}); }
  else if (e.type === 'radio') { if (e.checked && !e.defaultChecked) out.push({name: e.name, value: name}); }
  else if (e.tagName === 'SELECT') {
    // Without a marked default the browser itself picks the first choice of a menu.
    const preset = e.multiple || [...e.options].some(o => o.defaultSelected) ? null : [...e.options].find(o => !o.disabled);
    for (const o of e.selectedOptions) if (o.value !== '' && !o.defaultSelected && o !== preset) out.push({name, value: clean(o.text)});
  }
  else if (e.value.trim() && e.value !== e.defaultValue) out.push({name, value: e.value.slice(0, 2000)});
}
return {ok: true, filled: out, blank, page: document.location.href.split('#')[0]};
}"""
