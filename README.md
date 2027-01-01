# ResearchFerry

**More time for research, less time retracing your steps.** · Cloud computing and replication · [Free for personal, noncommercial research](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [Beginner’s guide](DEPLOYMENT.md) · [Reproduce a figure](#reproduce-a-figure) · [Test record](docs/ACCEPTANCE.md)

**Six months after submission, a referee asks you to change one parameter. Can you still find the code, sample and figure you submitted?**

Explore the model in ChatGPT. Rerun it with ResearchFerry in your own private GitHub repository. Each run has an ID that connects the code revision, input checks and results. All you need to try the example is GitHub Actions.

**V1.0 preview** · Two private repositories under one account independently ran the synthetic examples. **Both regression slopes and all 12 simulation summaries matched.** [See how we checked](docs/ACCEPTANCE.md).

Researchers worldwide are welcome to [⭐ Star ResearchFerry](https://github.com/Voyager-SCUT/ResearchFerry) and [follow Voyager-SCUT](https://github.com/Voyager-SCUT) for updates from V1 through V5.

## Where does revision time go?

| Task | What slows you down? | How ResearchFerry V1 helps |
|---|---|---|
| Check samples | Excel, DTA and MAT have the same row count. Are the observations identical? | Align households and periods, check duplicate keys and missing values, then compare entries. |
| Debug code | You keep pasting scripts and screenshots between apps. Which step failed? | Rerun an existing workflow in a browser and find the failed step in its log. |
| Switch devices | A new laptop needs a fresh setup. Can you close it during a run? | The example runs Python and GNU Octave in the cloud. You can disconnect once the hosted job is queued. |
| Resume work | A new chat needs the same code and parameters. | Keep both in a private repository. An authorized assistant can pick up a specific revision. |
| Trace a figure | Three folders say “final.” Which one produced the submitted plot? | Find the commit and compare parameters, tables and figures across revisions. |
| Check a model | The solver finished. Did it find the optimum? | The two-period example checks numerical solutions against the analytical optimum across 120 paired cases. |
| Update figures | One change means redrawing both language editions. | Get an Excel workbook plus Chinese monochrome and English color plots in PDF and 600 dpi PNG. |
| Replicate with a coauthor | How can someone else check the numbers? | Run the example in a separate private copy and compare results. Verify each bundle against its own manifest. |

## ChatGPT alone or ChatGPT with ResearchFerry?

**Use a conversation to explore an idea. When a coauthor needs to rerun it, save the procedure, inputs and checks.**

| Task | Directly in ChatGPT | With ResearchFerry |
|---|---|---|
| Get started | Ask a question and supply files as needed. | Create a private copy and enable Actions. The example needs no Google account, command line or AI subscription. |
| Theory and writing | Explore mechanisms, review derivations and draft replies. | Use updated tables and figures to revise the paper with an assistant. |
| Code and environment | Run Python with packages available in the session. | Specify Python, dependencies and Octave setup in the workflow. The simulation records the environment. |
| Reuse inputs | Reuse project files, upload data or connect a source. | Configure Drive for selected inputs. The panel workflow accepts up to three files totaling 128 MiB. |
| Control access | Manage permissions for workspaces, files and connections. | Choose private repository members. For Drive, share a dedicated folder read-only and allow edits only to the result ZIP. |
| Estimate and simulate | Try alternative specifications interactively. | Tested examples cover single-regressor pooled OLS, individual fixed-effects point estimates and a two-period model. |
| **Change a parameter** | Request another calculation and keep the baseline for comparison. | Run both scenarios with the same code, compute paired differences and redraw the figures. |
| Make figures | Explore designs and styles in conversation. | The example scripts reuse the same Chinese and English styles after parameter changes. |
| **Trace a result** | Consult the chat, analysis code and saved files. | Follow a run ID to the commit, step logs and outputs. Compare code line by line. |
| **Reproduce later** | Assemble scripts, inputs and environment notes for handoff. | The simulation bundle includes code, parameters, versions and checksums for independent reruns. |
| Manage papers | Group chats and files in Projects. | Give each paper a private repository with its own permissions, reviews and history. |
| Work from a phone | Ask questions and view results. | Monitor cloud runs. Assistant dispatch requires authorization. Full phone-only operation awaits testing. |
| Archive results | Download and retain the files you need. | The example requests 14 days of artifact storage. Save copies by run ID. Native Drive delivery awaits independent testing. |
| Setup and cost | Minimal setup. Usage depends on the plan and tools. | Maintain workflows and monitor compute and storage quotas. Reruns reuse the existing code. |

The comparison covers [ChatGPT data analysis](https://help.openai.com/en/articles/8437071-data-analysis-with-chatgpt) and [Projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) without an external workflow. Reproducing a number and validating a research design are separate tests.

## From V1 to V5

| Version | Research tasks | Status |
|---|---|---|
| **V1 · Cloud replication** | Check samples, rerun estimates and simulations, rebuild bilingual figures. | V1.0 synthetic examples verified |
| **V2 · Empirical methods** | Clean data, fit panel, DID, IV and event-study models, cluster standard errors and test robustness. | Planned |
| **V3 · Economic models** | Calibrate and solve life-cycle and overlapping-generations (OLG) models. Run counterfactuals. | Planned |
| **V4 · Manuscript revisions** | Manage references, replicate tables, check numbers in the text, apply journal styles and track referee comments. | Planned |
| **V5 · Multiple agents** | Assign coding, computation and independent checks to separate agents. Researchers review the results. | Long-term goal |

**Next up in V1.1** · Simplify setup and authorization, test deployment across accounts, verify native Drive transfers and improve recovery after failed runs.

[Deployment paths](CLOUD.md) · [Starter ZIP](docs/ResearchFerry-Starter.zip) · [Project setup preview](.agents/skills/start-paper-project/SKILL.md) · [Research dispatch](.agents/skills/dispatch-research/SKILL.md)

## Reproduce a figure

1. On the full template repository, choose **Use this template → Create a new repository**. Create a private repository under your personal account. Copy only the default branch.
2. Open **Actions → Research → Run workflow** and select `main`. All you need for this step is a GitHub account.
3. When both `selftest` and `simulation` pass, download the full `ResearchDemo-…` bundle from **Artifacts**. Open `Tables/results.xlsx` and `Figures`.

![Changes in saving and consumption in a two-period model, with saving changes by income](docs/assets/saving-en.png)

**Check your result.** Hold the gross return factor at 1.03 and raise the discount factor from 0.96 to 0.98. Across 20 households and six pension scenarios per household, the 120 paired cases yield an increase in mean saving from 39.240539 to 39.864372, or **0.623833 model units**. Shading shows the range across scenarios. These synthetic data provide no evidence of a real policy effect.

## What works today?

| Status | Scope |
|---|---|
| Verified on two private repositories in one account | Synthetic panel checks, single-regressor pooled OLS and individual fixed-effects point estimates, a two-period model, Excel, and two figures in Chinese monochrome and English color as PDF and 600 dpi PNG |
| Implemented with separate permissions | Drive transfers and readback, task routing and template bundle comparison. Self-tests use bundled synthetic data. Native transfer requires a fresh acceptance test with your own identity |
| Included, separate setup | [Single-paper creation](admin/README.md) and [multi-paper management](admin/MANAGER.md), registration, dispatch, audit and archiving. Tests use simulated remote services. Verify actual provisioning separately |
| Entry points awaiting validation | Native MATLAB and Stata synthetic tests require licenses and suitable runners. Fresh-account deployment and phone-only operation still need independent testing |

**Drive checks.** An authorized assistant transferred and downloaded two synthetic bundles. Native Actions transfers require a separate test. Check the previous digest before writing, then verify the commit, run ID and readback digest. Archive important results separately.

## Try a request

For a dry run, ask for a preview without commits or Drive writes. For a rerun with `dispatch-research` loaded in a suitably authorized assistant, try this prompt.

“Raise the discount factor from 0.96 to 0.98 in the bundled model. Calculate it in-session, then rerun the same parameters in my private PensionDemo repository. Leave Drive unchanged. Return the run link, both language versions of the figures and the absolute difference in the estimated change in mean saving.”

Reading DTA and MAT files does not run Stata or MATLAB. A general R runner is still on the roadmap. For your own paper, define data permissions, sample rules, methods and acceptance criteria. Contributions with synthetic test cases are welcome. Include expected and actual values. Omit real data, credentials and private links. Consult the repository’s license terms before reusing code or data.

**Our goal is to give every researcher a digital research team.**

---

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited. We share this work to support the research community, advance science and benefit humanity. The affiliation identifies the author only. See the [personal research license](LICENSE). Third-party costs are separate.
