# Open Frontiers Computer Agent documentation

Open Frontiers Computer Agent (OFCA) is NVIDIA's Open Computer Agent (NOCA) with changes that we are testing. Most of what you run is NVIDIA's work. These pages cover what we added, why we added it and how we measure it. For everything else they point to NVIDIA's documentation.

| Page | What it covers |
|---|---|
| [How it works](how-it-works.md) | The parts of NOCA, what happens during a task, and where our changes sit |
| [Goals and experiments](goals-and-experiments.md) | The questions we want to answer, what we have learned, and what we plan to test |
| [Small models](small-models.md) | Settings for small models, and how one 8B model did on web forms |
| [How we test](how-we-test.md) | How a run is set up and scored, the results so far, and their limits |
| [Install](../../README.md#install) | Adding this fork to a NOCA setup |

## NVIDIA's documentation

| Topic | Where |
|---|---|
| What NOCA is and when to use it | [NVIDIA's readme](../../README-NOCA.md) |
| Setting it up and running a first task | [Quickstart](https://nvidia-noca.docs.buildwithfern.com/noca/docs/quickstart) |
| All the parts and how they connect | [Architecture](../../hosted_docs/docs/architecture/index.mdx) |
| The browser service and its commands | [Browser service](../../controllers/docs/browser.md) |
| Every command | [CLI reference](../../docs/cli/README.md) |
| NVIDIA's demos, which you can run yourself | [Demo tasks](../../examples/demos/README.md) |
| The research paper | [NVIDIA-Labs Open Computer Agent (NOCA): Secure, Scalable Computer Use](https://arxiv.org/abs/2612.29645) |

The copies in this repository match NOCA v0.0.2, the version this fork is based on. We edited NVIDIA's browser service page to describe the new command. NVIDIA's website may describe a newer version.

If you use NOCA in research, NVIDIA asks you to cite their paper. The citation is in [their readme](../../README-NOCA.md#citation).
