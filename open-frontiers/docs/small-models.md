# Small models

Most of our tests use Qwen4 35B. We also want to know what a much smaller model can do, so we ran NVIDIA's [Nemotron 3.5 Bolt E4B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-BF16) on the same kind of web forms. It has 8 billion parameters, and the compressed file we used is about 6 GB.

At first it got none of three practice forms right. It often stopped before it had filled in anything, because it wrote plans and commands in a slightly different format from the one NOCA expects.

## What we added for small models

These changes are always on. They accept an answer that is clear but written differently:

- Code repairs small slips in a plan, so the model doesn't have to write the plan again.
- `fill_form` accepts several ways of writing the same list of fields, including field names in place of numbers and numbers in place of text.
- A badly quoted answer, where one value has swallowed the next field, is refused before it is typed into the form.
- An agent that keeps repeating a rejected command is stopped.

These are settings. Change them for each model in NOCA's agent configuration:

| Setting | What it does | Default |
|---|---|---|
| `single_step_profile` in `[planning]` | Starts with the request itself as the only step, for tasks that are one piece of work | Off |
| `send_once` in `[forms]` | Sends each form at most once in a task, even if a later attempt has other values | Off |
| `image_input` for a model | Set to `false` for a model that only reads text | On |
| `stop` for a model | Text that ends an answer, for models that go on to make up a tool's result | None |

With `image_input` on, the agent also sees a picture of the filled-in form before it submits.

## Results on requests we hadn't tuned for

We improved the fork on 21 practice forms, then gave both models 29 new requests. A form counts as correct only if the website received it once with every field right. Each model tried each request once, with the same version of the fork.

| 29 new requests | Bolt E4B (8B) | Qwen4 35B |
|---|---:|---:|
| Accuracy | 13 of 29 correct | 20 of 29 correct |
| Fields the website received correctly | 257 of 272 (94%) | 257 of 272 (94%) |
| Average tokens read per form | 70K | 46K |
| Average tokens written per form | 3.4K | 0.9K |

The two models tied on fields because Qwen4 35B filled in one form with ten fields and never submitted it. Bolt's mistakes were spread over more forms. Of the 16 forms it missed, 11 had a single mistake.

Bolt took 97 seconds per form on average. We have no fair time for Qwen4 35B here, because an error in our own final check stopped its tasks after the form was sent. That is fixed.

The requests were new, but they use the same websites as the practice forms.

## What helped

- **Bolt became usable.** On the first 28 of those requests, an early version of these changes got 87% of the fields right in 123 seconds. A later version got 94% in 97 seconds and had no rejected answers, down from 14.
- **It did not get more forms completely right.** Those two versions got 13 and 12 of the 28. On the practice forms the score rose from 13 to 15 or 16 of 21, and that gain didn't carry over.

## What didn't

We tried two more settings and removed both:

- **Asking about values the request didn't seem to give,** before the form was sent. The score didn't go up.
- **Asking about each empty field,** one short question at a time. Two runs of the practice forms got 32 of 42 right, compared with 31 without it. We had set 34 as the lowest score that would count as a gain, so we took it out.

All of these are small tests.
