ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited. We share this work to support the research community, advance science and benefit humanity. The affiliation identifies the author only. See the [personal research license](LICENSE). Third-party costs are separate.

# ResearchFerry

**English** · [简体中文](README.zh-CN.md) · [Beginner’s guide](DEPLOYMENT.md)

**Run economics code on GitHub Actions, rebuild tables and figures from the same inputs, and check what changed between revisions.**

A referee asks you to change one parameter. Six months after submission, can you find the code, sample and figure you used? ResearchFerry connects each cloud run to a code revision, input checks and outputs you can verify. Start in a browser. Add ChatGPT and Google Drive when you need them.

**V1.0 deployment preview** · Python and GNU Octave · Synthetic data · No local statistics software required

[Deployment paths](CLOUD.md) · [Starter ZIP](docs/ResearchFerry-Starter.zip) · [Project setup](.agents/skills/start-paper-project/SKILL.md) · [Research dispatch](.agents/skills/dispatch-research/SKILL.md)

## Reproduce a figure

1. On the full template repository, choose **Use this template → Create a new repository**. Create a private repository under your personal account. Copy only the default branch.
2. Open **Actions → Research → Run workflow** and select `main`. All you need for this step is a GitHub account.
3. When both `selftest` and `simulation` pass, download the full `ResearchDemo-…` bundle from **Artifacts**. Open `Tables/results.xlsx` and `Figures`.

![Changes in saving and consumption in a two-period model, with saving changes by income](docs/assets/saving-en.png)

**Check your result.** Hold the gross return factor at 1.03 and raise the discount factor from 0.96 to 0.98. Across 20 households and six pension scenarios per household, the 120 paired cases yield an increase in mean saving from 39.240539 to 39.864372, or **0.623833 model units**. Shading shows the range across scenarios. These synthetic data provide no evidence of a real policy effect.

## What can you check?

| Research question | What ResearchFerry does | What to verify |
|---|---|---|
| Does a quick calculation need a cloud run? | An optional skill selects an in-session calculation or an available workflow based on the task, tools and permissions | Preview mode makes no remote changes. Unsupported tasks report the missing requirements |
| Do XLSX, DTA and MAT contain the same sample? | Aligns household and period keys, compares values and estimates once after the checks pass | Three representations of one 120-row panel |
| Did a code change alter the figure? | GitHub records commits. The simulation bundle includes parameters, code, environment records and checksums | Compare estimates and figures separately from version labels |
| Is the Drive result current? | Direct runs check inputs and the previous ZIP, update a designated file and download it again | Match the commit, run ID and readback digest. Archive each version separately |

Once inputs are uploaded and the hosted job is queued, you can turn off your computer. Check progress on a phone. Desktop sync resumes when the device reconnects.

## What works today?

| Status | Scope |
|---|---|
| Verified on two private repositories in one account | Synthetic panel checks, single-regressor pooled OLS and individual fixed-effects point estimates, a two-period model, Excel, and two figures in Chinese monochrome and English color as PDF and 600 dpi PNG |
| Implemented with separate permissions | Drive transfers and readback, task routing and template bundle comparison. Self-tests use bundled synthetic data. Native transfer requires a fresh acceptance test with your own identity |
| Included, separate setup | [Single-paper creation](admin/README.md) and [multi-paper management](admin/MANAGER.md), registration, dispatch, audit and archiving. Tests use simulated remote services. Verify actual provisioning separately |
| Entry points awaiting validation | Native MATLAB and Stata synthetic tests require licenses and suitable runners. Fresh-account deployment and phone-only operation still need independent testing |
| Roadmap | V2 empirical methods including DID, IV, event studies and clustered inference. V3 life-cycle and OLG solvers. V4 table-level replication and revisions. V5 multi-agent collaboration |

**Replication check.** Both regression slopes and all 12 simulation summaries matched across the template and its private copy. An authorized assistant transferred and re-downloaded two synthetic ZIPs. Native Actions-to-Drive access still requires independent verification. See the [test record and limitations](docs/ACCEPTANCE.md).

## Try a request

With `dispatch-research` loaded in a suitably authorized assistant, try this prompt.

“Raise the discount factor from 0.96 to 0.98 in the bundled model. Calculate it in-session, then rerun the same parameters in my private PensionDemo repository. Leave Drive unchanged. Return the run link, both language versions of the figures and the absolute difference in the estimated change in mean saving.”

Reading DTA and MAT files does not run Stata or MATLAB. A general R runner is still on the roadmap. For your own paper, define data permissions, sample rules, methods and acceptance criteria. Contributions with synthetic test cases are welcome. Include expected and actual values. Omit real data, credentials and private links. Consult the repository’s license terms before reusing code or data.

**Our goal is to give every researcher a digital research team.**
