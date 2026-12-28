# How we test

## A test run

1. **The same task for each version.** Each version gets the same form, details, model and settings.
2. **Practice websites on our own machine.** Tests that submit something never use a real website, and all of the people in them are made up.
3. **New cases for the results.** Forms used while building a change count as practice. Results come from details we had not used before.
4. **The website decides the score.** We compare what the website received with the answer key. The agent saying that it finished doesn't count.
5. **A form is right or wrong as a whole.** It has to arrive exactly once with every field right. One wrong field, an unasked tick or a second copy makes it wrong.
6. **Every failure is read.** NOCA records each command and answer, and we use that record to find out what went wrong.

The forms come from [FormFactory](https://arxiv.org/abs/2506.01520), a set made by other researchers. It includes job applications, loan applications, course registrations, an enrollment form for a medical study and a patient consent form.

## Results

### Qwen4 35B, filled in and submitted

This model is open weight and ran locally on an Asus GX10, with thinking turned off.

| 21 forms | NOCA | OFCA |
|---|---:|---:|
| Accuracy | 16 of 21 correct | 18 of 21 correct |
| Average time per form | 77 seconds | 48 seconds |
| Average tokens per form | 120K | 60K |
| Average model requests per form | 21 | 11 |

The score, time and tokens for each run are in [this file](../results/web-forms-qwen4-35b-2026-12-27.csv).

Six of the 21 cases were medical study and consent forms. Both versions got all six right, in an average of 85 seconds with NOCA and 38 seconds with OFCA.

### Claude Sonnet 5.6, filled in but not submitted

| 6 forms | NOCA | OFCA |
|---|---:|---:|
| Accuracy | 6 of 6 correct | 6 of 6 correct |
| Average time per form | 55 seconds | 27 seconds |
| Average tokens per form | 158K | 48K |
| Average cost per form | 36¢ | 11¢ |

## Limits

- **One try per form.** The same agent can do better or worse on another try, so small differences in accuracy may be chance.
- **An older version.** Both tests used NOCA v0.0.1. In the Qwen4 35B test, NOCA also had our fix for [issue #120](https://github.com/NVIDIA/NOCA/issues/120).
- **Later changes are not included.** The move to v0.0.2, the duplicate check and the dropdown fix came afterward. We checked those with a handful of runs, which is enough to see that they work and too few for a score.
- **One answer key was corrected.** The key for a membership form listed only one field. We completed it from the task's text after the runs and scored every version against it.
- **Practice forms.** We have not tested real research systems. Don't use these results to judge whether an agent is safe for patient data.

## Running the code tests

These check the code without a model. You need Python 3.12 and a Chromium browser. Run them from the top of the repository.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r controllers/requirements-build.txt
NOCA_TEST_BROWSER=/path/to/chromium .venv/bin/python controllers/tests/test_form_fill.py
cd controllers && ../.venv/bin/python -m unittest tests.test_browser_endpoint_fixes
```
