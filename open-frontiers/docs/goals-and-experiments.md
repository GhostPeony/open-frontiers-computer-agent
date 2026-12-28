# Goals and experiments

## The question

We want to know how efficient computer-use agents can get, and what would let small models do this work well.

The idea we are testing is that ordinary code can do some of the work, such as typing, reading a table, counting rows and checking a value. That leaves the model with fewer steps. Each experiment tries this on one kind of task.

We also want to learn which tools belong inside NOCA and which work better as add-ons that any agent can use through the Model Context Protocol (MCP). Our add-on, [Browsy](https://github.com/GhostPeony/browsy), came first. We rebuilt its form filling as `fill_form` here. Finding pages, reading long tables and saving lists are still only in Browsy.

NVIDIA's own [demo tasks](../../examples/demos/README.md) for NOCA cover photo editing, screen recording, finding where a photo was taken, repairing a circuit board design and booking a train.

## Experiments

| Experiment | Question | Status |
|---|---|---|
| Web forms | Does setting all fields in one command save time without losing accuracy? | Tested, see below |
| Lists and tables | Can code collect a long list while the model only decides what to collect? | Early tests in [Browsy](https://github.com/GhostPeony/browsy), not reliable yet |
| Small models | How small can the model be when code does the typing and checking? | [First results](small-models.md) |
| Models working together | Can a larger model plan while a small one uses the browser? | Planned |
| Learning from mistakes | Does a written lesson from a failed task help with the next one? | Started, nothing worth keeping yet |
| Many agents | How many can work side by side on one machine, and what runs out first? | Planned |

### Web forms

We started here because every answer can be checked. The use we have in mind is research data entry, such as copying clinical trial results into a web system. The target is 100% accuracy on forms that the agent fills in and submits, and we are not there yet.

With Qwen4 35B on our own hardware, 18 of 21 submitted forms were correct, compared with 16 of 21 for NOCA. The average time went from 77 to 48 seconds, and the average tokens from 120K to 60K. The difference in accuracy is small enough to be chance. [How we test](how-we-test.md) has the details.

### Small models, tested in a loop

We run a much smaller model on the same forms and improve the results in a loop. [Small models](small-models.md) has the first results.

1. Run a small model on a set of practice forms and score what the website receives.
2. Read the failures and pick the most common cause.
3. Make one change to the tools, the instructions or the settings.
4. Run the practice forms again. Keep the change only if more forms come out right, by a margin set before the run.
5. When the practice score stops improving, test once on new forms that the loop has never used.

The model itself stays the same, so any improvement comes from what we built around it. We report both scores, and the changes that didn't help.

### Results so far

- **Fewer requests.** With `fill_form`, Qwen4 35B made 11 requests per form on average. NOCA made 21.
- **Claude used fewer tokens too.** Claude Sonnet 5.6 used less than a third of the tokens on six forms, with the same accuracy.
- **Duplicates are refused.** An agent sent the same form twice in one of our runs. The browser service now refuses the second one.
- **One lesson made things worse.** We had the agent write down a lesson from its failed forms. With it, 14 of 20 forms were correct instead of 17, so we dropped it.

## Following NVIDIA's work

We follow NOCA's releases and merge them into this fork. Problems that also happen in NVIDIA's release are reported to them, as with [issue #120](https://github.com/NVIDIA/NOCA/issues/120). NVIDIA doesn't accept outside pull requests at the moment.
