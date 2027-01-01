# ResearchFerry

**More time for research, less time retracing your steps.** · Cloud computing and replication · [Free for personal, noncommercial research](LICENSE)

**English** · [简体中文](README.zh-CN.md) · [Beginner’s guide](DEPLOYMENT.md) · [Reproduce a figure](#reproduce-a-figure) · [Test record](docs/ACCEPTANCE.md)

[Features and status](#3-what-can-researchferry-help-you-do) · [Local research comparison](#4-local-research-vs-researchferry) · [ChatGPT comparison](#chatgpt-alone-or-chatgpt-with-researchferry) · [V1–V5 roadmap](#from-v1-to-v5)

## 1. Do these research problems sound familiar?

How much of your research day goes into reading new papers, building models and making sense of the results? How much disappears into cleaning files, installing software, debugging scripts and repeating calculations?

**One run checks three data files, estimates two regressions, solves a model under two parameter settings and generates Excel results and bilingual figures.** Click **Run workflow** in your private copy. Once the hosted example is queued, close your laptop. Come back to the same run to find the code, parameters and results.

[Try the synthetic example](#reproduce-a-figure) in your private repository with GitHub Actions enabled. No local statistics software, Google Drive setup or AI subscription required.

Researchers worldwide are welcome to [⭐ Star ResearchFerry](https://github.com/Voyager-SCUT/ResearchFerry) and [follow Voyager-SCUT](https://github.com/Voyager-SCUT) for updates from V1 through V5.

**Expand any topic to see the questions researchers face.**

<details>
<summary><strong>1. Data preparation</strong>  · Three files have the same row count. Why did the regression sample change?</summary>

- How much time do you spend cleaning and merging data or constructing variables?
- Do you keep converting files to move between Excel, Stata, MATLAB and Python?
- How often do you find inconsistent variable names, missing values, duplicate observations or incorrect data types?
- After several rounds of edits, can you still find the original dataset?
- Are your files too large to upload repeatedly to ChatGPT, Claude or Gemini?
- Do you have to upload the same data, code and research notes every time you start a new chat?
- If a manual edit changes your sample, can you trace exactly what happened?

</details>

<details>
<summary><strong>2. Programming and numerical models</strong>  · You know the economics. How do you know the code is right?</summary>

- How much research time goes into learning Python, Stata, MATLAB or R?
- Have you ever known exactly which economic question to ask but struggled to turn it into code?
- Do you ask ChatGPT to write code, then copy it to your computer to run it?
- When a script fails, do you send screenshots or error messages to an AI assistant and download another revision?
- How often do you repeat the same cycle of generating, downloading, running and debugging code?
- Does changing one parameter mean rerunning the model, rebuilding tables and redrawing every figure?
- Have you spent weeks or months trying to solve a complex model numerically?
- Even when the program runs, how do you know it implements the equations in your paper correctly?

</details>

<details>
<summary><strong>3. Hardware and software</strong>  · Your model is still running. Can you close your laptop?</summary>

- Are MATLAB or Stata license fees a strain on your research budget?
- How much disk space do Python, R, virtual environments and dependencies take up?
- Does your computer slow down, overheat or run out of memory during large simulations?
- Do you leave your computer on overnight because a calculation is still running?
- Do you have to rebuild your research environment whenever you switch computers or reinstall your operating system?
- Does code that works on a Mac fail on Windows, or vice versa?
- Would you like to launch a calculation from an ordinary laptop or even your phone?

</details>

<details>
<summary><strong>4. AI workflows</strong>  · The assistant writes code. Why are you still moving files by hand?</summary>

- Do you spend your day switching between ChatGPT, Claude, VS Code, MATLAB, Stata, Excel and Word?
- Do uploads, downloads and copy-pasting keep interrupting your train of thought?
- Have you had to learn about MCP, command-line tools, APIs, terminals and plugins just to get an AI assistant to run your code?
- Could you manage routine research tasks in plain language without keeping Codex or Claude Code open?
- Would you like to save tokens and context space by avoiding repeated uploads and long pastes of code or logs?
- Could you use your phone to request a calculation, change a parameter or check results while traveling or commuting?

</details>

<details>
<summary><strong>5. Version control</strong>  · Four files say “final.” Which one did you submit?</summary>

- Do you have files named “final,” “final_revised,” “really_final” and “really_final_2”?
- Do you make a backup copy before every code change?
- Have you ever needed last month’s code only to find you could no longer recover it?
- Can you identify the exact script and parameter values behind each figure in your paper?
- When working on several papers, do you ever mix up their scripts, datasets or results?
- How much work would you lose if your laptop failed or you accidentally deleted a folder?

</details>

<details>
<summary><strong>6. Writing and revisions</strong>  · One parameter changed. How many tables and figures need updating?</summary>

- Do you rebuild publication-ready tables and figures by hand every time a regression changes?
- Do you prepare separate figure styles for Chinese and English manuscripts?
- How often do you adjust fonts, line widths, colors and image resolution by hand?
- When a parameter changes, do the numbers in your abstract, main text, tables and appendix still agree?
- Can you track which revision addresses each referee comment?
- After months in review, how long does it take to understand your own code again?

</details>

<details>
<summary><strong>7. Replication and collaboration</strong>  · Could a coauthor reproduce today’s results in six months?</summary>

- Six months after finishing a paper, can you still rerun your own analysis?
- Has a coauthor ever run the same code and obtained different results?
- Have differences in software versions, operating systems or dependencies prevented someone from reproducing your findings?
- Do you scramble to assemble data, scripts, parameters and replication instructions just before submission?
- What repetitive work would you hand off if you had a digital research team of your own?

</details>

**If any of these sound familiar, ResearchFerry gives you a way to run the same analysis again, inspect what changed and share your work with a coauthor.**

## 2. What is ResearchFerry?

**ResearchFerry lets you use ChatGPT to coordinate research computing and replication in the cloud.** Built for researchers in economics, finance, management, demography and related social sciences, it lets you ask a question on your phone, run the analysis in the cloud and return to your computer to check the figures and continue writing.

Once you connect the [dispatch tool](.agents/skills/dispatch-research/SKILL.md) and grant the necessary permissions, you can use **ChatGPT on a phone, tablet or computer** to help edit code, submit jobs and interpret results. Each paper can have its own private **GitHub** repository for code and version history. **GitHub Actions** runs the analysis, checks the results and generates figures in the cloud. You can also use **Google Drive** to store research materials and receive results.

### From a question on your phone to a figure in your paper

A referee asks whether the average change in saving masks differences across households. You’re away from your desk, so you ask ChatGPT on your phone.

**“In the paper’s two-period model, raise the discount factor from 0.96 to 0.98 and hold everything else fixed. Which household and pension scenario show the largest increase in saving? Give me a household-level comparison table, figures in Chinese and English, and a link to the run.”**

1. **The cloud job can run with your MacBook Pro switched off.** With the inputs uploaded and the job queued on a GitHub-hosted runner, the analysis can proceed without your computer as long as it needs no local services. The example solves the model at both parameter values for the same **20 synthetic households across six pension scenarios**, giving 120 matched comparisons.
2. **Open the results when you’re back at your desk.** Download the results directly from GitHub Actions. If you’ve configured and verified the Google Drive integration, designated workflows can also update `Results/Latest.zip` automatically. With desktop sync enabled, Google Drive resumes syncing when your Mac or Windows computer comes back online.
3. **Trace the figure to the calculation.** Open the `Matched` sheet in `Tables/results.xlsx` and sort `delta_saving` from largest to smallest. With the default inputs, **household 20 in scenario 6 has the largest increase in saving, about 0.774 model units**. A coauthor can use the run ID to find the code revision, parameters and software environment and reproduce the figure.

**V1.0 preview** · Two private repositories under one account independently ran the synthetic examples. **Both regression slopes and all 12 simulation summaries matched.** [See how we checked](docs/ACCEPTANCE.md).

| Tool | Role in a research project |
|---|---|
| **ChatGPT (optional)** | Discuss research design, write and review code, interpret results and draft text. Submitting jobs requires permission. |
| **GitHub** | Keep a private repository for each paper and review changes with coauthors. |
| **GitHub Actions** | Install dependencies, run analyses and checks, and package results for download. |
| **Google Drive (optional)** | Store permitted inputs and outputs. Configure and test native transfers separately. |
| **ResearchFerry template** | Start a paper with standard directories, workflows, synthetic data and verification scripts. |
| **Python** | Read and compare data, estimate regressions, compare scenarios, and generate tables and plots. |
| **GNU Octave** | Run compatible MATLAB code, solve the example model and check optimality conditions. |
| **Mac or Windows** | Edit the manuscript, inspect outputs and optionally configure desktop sync. |
| **Phone or tablet** | Check progress and results in a browser. Remote dispatch depends on account and tool permissions. |

**You only need GitHub to get started.** [Reproduce the example figure](#reproduce-a-figure) in your browser. End-to-end mobile control and native Drive transfers still need independent testing. Follow the [deployment guide](DEPLOYMENT.md) to check permissions and test your setup. If your own computer serves as the runner, keep it online during the job.

## 3. What can ResearchFerry help you do?

### Research problems, features and availability

✅ Verified feature or example　🟡 Setup, further testing or additional work required　🔵 Planned

| Problem | What ResearchFerry offers | V1.0 status |
|---|---|---|
| Time spent preparing data | Check dimensions, missing values and panel keys. Write custom merges and variable definitions for each study. | ✅ Basic checks |
| Incompatible formats | Align XLSX, DTA and MAT by household and period and compare individual values. | ✅ Three formats |
| Time spent coding | Ask an assistant to draft and review code. Verify the equations and assumptions yourself. | 🟡 Assistant required |
| Downloading scripts to run locally | Start existing Actions workflows in a browser. | ✅ Browser runs |
| Sharing screenshots of errors | Find failed steps and logs by run ID. | ✅ Read access required |
| Redrawing plots after every change | Run baseline and alternative scenarios, calculate differences and redraw figures. | ✅ Two-period model |
| Limited laptop resources | Use a hosted runner, subject to its resource limits and quotas. | ✅ Example tested |
| Interrupted calculations | Disconnect after uploading inputs and queuing a self-contained hosted job. | ✅ Hosted runs |
| Complex installations | Let the workflow install Python, GNU Octave and dependencies. | ✅ Example environment |
| License costs | The examples use open-source tools. Native MATLAB and Stata still require licenses. | ✅ Bundled examples |
| Files out of sync | Configure Drive desktop sync and verify versions on each device. | 🟡 Setup required |
| Repeated AI uploads | Configure the workflow to read designated Drive files directly. | 🟡 Native access awaits testing |
| Large datasets | The panel workflow accepts up to three files totaling 128 MiB. Larger jobs need a different setup. | 🟡 Size limit |
| Manual code backups | Compare and restore committed versions with Git. | ✅ Commit history |
| Mixed-up projects | Keep separate private repositories and folders for different papers. | ✅ Private copies |
| Rebuilding each project | Choose **Use this template** and copy only the default branch into a private repository. | ✅ Template tested |
| Bilingual figure formatting | Produce Chinese monochrome and English color figures in PDF and 600 dpi PNG. | ✅ Example tested |
| Unclear provenance | Follow the run ID to the commit, input checksums and outputs. | ✅ Run records |
| Overwritten results | Direct transfer code checks the old digest and reads the new file back. Archive important versions separately. | 🟡 Native writes await testing |
| Irreproducible results | Save code, parameters, dependency records and checksums, then rerun in a second repository. | ✅ Synthetic examples |
| Research away from your desk | Monitor jobs in a browser and authorize an assistant to help dispatch tasks. | 🟡 Phone-only use awaits testing |
| Complex MCP or CLI setup | Run the basic example on GitHub’s website. | ✅ No terminal needed |
| Dependence on one coding assistant | Start existing jobs without keeping Codex or Claude Code open. | ✅ Independent runs |
| Repeated token use | Rerun saved code and inspect relevant logs as needed. | 🟡 Savings unmeasured |
| Literature and writing | Bring verified results to ChatGPT for interpretation and drafting. | 🟡 Partial integration |
| Formatting and referee reports | Link referee comments to edits, exhibits and rerun results. | 🔵 Planned for V4 |

## 4. Local research vs. ResearchFerry

This comparison assumes a manual local workflow. Teams already using Git, scripts and automation can also implement many of these practices locally.

| Task | Typical manual workflow on a local computer | ResearchFerry |
|---|---|---|
| Starting point | Switch between applications. | Start from a project page or an authorized assistant. |
| Writing code | Write or paste scripts into a local editor. | Commit changes and compare revisions line by line. |
| Running code | Execute scripts on your machine. | Run a sequence of steps on a hosted runner. |
| Computing resources | Limited by local hardware. | Limited by runner specifications, time and quotas. |
| Software setup | Maintain each machine separately. | Install example dependencies from workflow settings. |
| Shutting down | Local processes stop. | Independent hosted jobs can continue. |
| Phone access | Connect remotely or return to your computer. | Monitor progress in a browser. Mobile dispatch needs further testing. |
| Data management | Locate inputs by local path. | Keep code in a private repository and use approved storage for data. |
| Backups | Copy and rename scripts. | Keep Git commit history. |
| Parameter changes | Edit, rerun and compare by hand. | Rerun paired scenarios and calculate differences in the example. |
| Figures | Adjust each plot separately. | Generate both language editions from plotting scripts. |
| Result delivery | Organize local files manually. | Download artifacts or configure and verify Drive transfers. |
| Replication | Reassemble the relevant code, data and environment. | Rerun a selected version and compare outputs. |
| New papers | Recreate folders and configuration. | Start an independent copy from the template. |
| Research time | Move files, launch each step and track versions manually. | Automate repeated steps and focus review on the sample, model and conclusions. |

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
