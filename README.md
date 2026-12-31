# Open Frontiers Computer Agent (OFCA)

**This is a fork of [NVIDIA Open Computer Agent (NOCA)](https://github.com/NVIDIA/NOCA), where we build and test improvements to it.** NOCA is made by NVIDIA. This fork is an independent project by [Open Frontiers](https://openfrontiers.xyz). NVIDIA does not sponsor, review or support it.

A computer-use agent works in a browser or on a desktop by looking at the screen, clicking and typing. NOCA gives researchers an open one to study. We use it to ask one question: **how efficient can computer-use agents get, and what would let small models do this work well?**

It is experimental. Don't use it with patient data or other sensitive records.

**[Documentation](open-frontiers/docs/README.md)**: how it works, what we are testing and why, and how we test.

## Our goals

1. **Find out how efficient computer-use agents can get.** We measure accuracy, time, tokens and cost for the same task before and after each change.
2. **Make small, open-weight models better at computer use,** especially models that run on your own hardware.
3. **Learn which tools help them most.** Ordinary code can do the typing, reading, counting and checking, which leaves the model with fewer decisions to get wrong.
4. **Learn where those tools belong.** Some may work best inside the agent, and others as add-ons that any agent can use, such as [Browsy](https://github.com/GhostPeony/browsy).
5. **Try small models in different roles:** alone, as helpers to a larger model, or as a group that splits up a task.
6. **Let agents learn from mistakes,** and keep a lesson only when tests show that it helps.
7. **Fit more agents on one machine,** and find out what limits them.
8. **Stay current with NVIDIA's releases,** and publish our tests with their limits so others can check or reuse the work.

## Experiments

**Web forms** are the first experiment. NOCA fills them in one field at a time, and each answer can be checked exactly. The use we have in mind is research data entry, such as copying clinical trial results into a web system. The target is 100% accuracy on forms the agent fills in and submits.

**Small models** are the second. We ran an 8-billion-parameter model on the same kind of forms and changed the agent around it. [Small models](open-frontiers/docs/small-models.md) has the results.

## What is different from NOCA

| Change | Status |
|---|---|
| `fill_form` sets every field of a web form in one browser command, then reads each value back from the page. The agent then submits the form when that is part of its task. This ability comes from our add-on [Browsy](https://github.com/GhostPeony/browsy), rebuilt as part of NOCA's browser service. | Working, tested with two models |
| `fill_form` also lists the fields that are still empty, with every choice in their menus. | Working, tested with one model |
| The agent can't submit the same form with the same details twice during a task. A different record, or a corrected value, goes through. | New, not in the results below |
| A wrong dropdown command can be corrected, and a menu choice can be given by its text. The task used to stop there. | New, not in the results below |
| When the browser refuses a command, such as a click on something that has moved, the agent can correct it and continue. The task used to end there ([issue #120](https://github.com/NVIDIA/NOCA/issues/120)). | Working |
| Small slips in a small model's plans and commands are accepted or repaired by code, and [settings for small models](open-frontiers/docs/small-models.md) can be switched on. | Working, tested with one small model |
| Several agents running side by side, measured | Planned |
| Lessons kept from failed tasks | Being tested, not included yet |

This fork is based on NOCA v0.0.2, released December 23, 2026. It also includes [NVIDIA's later fix](https://github.com/NVIDIA/NOCA/pull/238) that stops requests from reaching the browser and terminal services without the access token.

## Results so far: web forms

The forms come from [FormFactory](https://arxiv.org/abs/2506.01520). Six of the 21 cases are medical study enrollment and patient consent forms, with made-up people. The agent filled in and submitted each form on a practice website, and a form counts as correct only if the website received it once with every field right.

| Qwen4 35B, run locally, 21 forms submitted | NOCA | This fork |
|---|---:|---:|
| Accuracy | 16 of 21 correct | 18 of 21 correct |
| Average time per form | 77 seconds | 48 seconds |
| Average tokens per form | 120K | 60K |

In an earlier round with Claude Sonnet 5.6, the agent filled in six forms without submitting them.

| Claude Sonnet 5.6, 6 forms filled in | NOCA | This fork |
|---|---:|---:|
| Accuracy | 6 of 6 correct | 6 of 6 correct |
| Average time per form | 55 seconds | 27 seconds |
| Average tokens per form | 158K | 48K |

These are early results. Each version tried each form once, and both were based on NOCA v0.0.1. The NOCA runs with Qwen4 35B also had the fix for issue #120.

A much smaller model, NVIDIA's Nemotron 3.5 Bolt E4B with 8 billion parameters, got 13 of 29 new requests completely right. Qwen4 35B got 20 of the same 29. [Small models](open-frontiers/docs/small-models.md) has the details.

## Install

This has been tried on Ubuntu 24.04 on ARM64, with a local Multipass virtual machine. You need a working NOCA v0.0.2 setup first, so follow [NVIDIA's installation guide](https://nvidia-noca.docs.buildwithfern.com/noca/docs/quickstart) and run one task with it. You also need Git and Docker.

This fork changes two parts of NOCA: the agent, and the browser service inside the virtual machine. The script builds both on your computer.

```bash
git clone https://github.com/GhostPeony/open-frontiers-computer-agent.git
cd open-frontiers-computer-agent
open-frontiers/setup.sh build
```

Find the name of your virtual machine with `noca vm list`, then install the browser service in it. This restarts NOCA's services there, so do it when no task is running.

```bash
open-frontiers/setup.sh install YOUR_VM
```

Create a sandbox that uses the new agent and link it to the virtual machine. If another sandbox is linked to it, unlink that one first with `noca sandbox unlink`.

```bash
noca sandbox create --name ofca --agent-image localhost/ofca:v0.0.2 --pull-policy never --skip-image-verification
noca sandbox link ofca YOUR_VM
```

NOCA normally checks NVIDIA's signature on the agent image. An image you build yourself has no signature, which is why this command skips that check. The build starts from NVIDIA's published v0.0.2 image, pinned by its digest.

Then use `noca` as usual, with `ofca` as the sandbox. How NOCA itself works is described in [NVIDIA's readme](README-NOCA.md), kept here unchanged.

To put NVIDIA's browser service back:

```bash
open-frontiers/setup.sh restore YOUR_VM
```

Please send questions and problems with this fork to [hello@openfrontiers.xyz](mailto:hello@openfrontiers.xyz), not to NVIDIA. If a problem also happens in NVIDIA's own release, report it to them.

## License

NOCA is copyright NVIDIA CORPORATION & AFFILIATES and licensed under [Apache 2.0](LICENSE). Our changes use the same license. NVIDIA's [NOTICE](NOTICE) and third-party notices are kept, and files we changed say so at the top. NVIDIA and NOCA are NVIDIA's names, used here only to say what this project is based on.
