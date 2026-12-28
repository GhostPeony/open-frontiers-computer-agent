# How it works

## The parts of NOCA

NOCA keeps the agent apart from the computer it controls. The full description is in [NVIDIA's architecture page](../../hosted_docs/docs/architecture/index.mdx). In short, there are three places where things run.

- **Your computer** runs the `noca` command, which sets everything up, starts tasks and passes the agent's requests to a model. The model can run on your own hardware or come from a provider.
- **The sandbox** runs the agent. It is a container managed by [NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell), which limits the files and network addresses the agent can reach.
- **The target** is the computer the agent works on, usually a virtual machine. Three services run there. One controls the desktop, one controls the browser and one runs terminal commands.

For a browser task, the agent plans the work, carries out each step and then checks whether the request was met. During a step it sends commands such as `navigate`, `state` and `click` to the browser service. `state` returns the page's text with a number next to everything that can be clicked or filled in, and later commands use those numbers.

Each command is normally one request to the model, and each request includes the conversation so far. NOCA's own commands set one field at a time.

## What we changed

Our changes are in the agent and the browser service. The `noca` command, OpenShell, and the desktop and terminal services are NVIDIA's.

### Filling in a whole form

`fill_form` takes a list of fields and values in one command:

```json
{"command": "fill_form", "fields": [
  {"index": 7, "value": "Ada"},
  {"index": 9, "value": "Virginia"},
  {"index": 12, "value": true}
]}
```

The model decides which value belongs in which field, and code does the rest:

1. It checks every field number first. If one is missing or given twice, nothing is filled in.
2. It sets each field and triggers the events the page's own scripts listen for.
3. A menu choice has to match one option. If "New" could mean New York or New Jersey, the command returns the choices and picks neither.
4. After all fields are set, it reads them back from the page. If filling in one field changed another, it sets the changed one again, once.
5. It reports what each field holds, which ones don't hold the value they were given, and which other fields in the form are still empty.

The command never presses the submit button. The agent does that as a separate step.

### Not sending the same form twice

An agent can lose track of what it has already done. In one of our runs, it submitted a form, wrote that it had been received, and then marked the step as failed. NOCA started the form again and a second copy was sent.

The browser service now keeps a record of the forms sent during a task. It stores hashes of the values instead of the values themselves. If the agent presses submit again on the same page and every value was part of an earlier submission, the press is refused. A new or corrected value goes through. If the page stopped the first attempt, for example because a required field was empty, the agent can try again.

The record belongs to the browser session, so the agent can no longer close its session in the middle of a task. NOCA closes it when the task ends.

Two related checks stop the press once and let the agent press again:

- The form has at least two empty text fields and nothing in it was filled in.
- The form holds everything from one that was already sent, plus something new. The agent is told to press again only if the website didn't accept the first one.

The duplicate check has limits:

- It covers one task. A new task with the same details can send the form again.
- It covers a form's own submit button. Some sites use other elements as buttons, and those are not checked.
- It does not check forms that use `method=get`, which is common for searches.
- It would refuse a second record whose details really are identical to the first.

### Correcting a mistake instead of stopping

When the browser service refused a command, such as a click on something no longer on the page, NOCA could end the task. NVIDIA is tracking this as [issue #120](https://github.com/NVIDIA/NOCA/issues/120). In this fork, when the service refused before doing anything, the agent is told so and can try something else. If the outcome is unknown, the task still stops, as NVIDIA designed it.

There are two smaller changes. `select_dropdown` accepts a choice's text as well as its number, and a wrong choice can be corrected. If the agent asks for the contents of an empty tab while another tab holds a page, the answer lists the tabs it can switch to.

## Where the code is

| File | What it does |
|---|---|
| [`form_fill.py`](../../controllers/browser_controller/services/form_fill.py) | The code that runs in the page to set and read fields |
| [`browser_controller.py`](../../controllers/browser_controller/services/browser_controller.py) | `fill_form`, the list of empty fields, and the duplicate check |
| [`clients.py`](../../agent/src/noca_agent/clients.py) | The browser commands and instructions the model sees |
| [`profiles.py`](../../agent/src/noca_agent/profiles.py) | Keeps the browser session open until the task ends |
| [`test_form_fill.py`](../../controllers/tests/test_form_fill.py) | Tests in a real Chromium browser |

To see every change, compare this repository with NVIDIA's `v0.0.2` tag.
