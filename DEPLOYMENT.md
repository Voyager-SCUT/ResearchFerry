ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited. We share this work to support the research community, advance science and benefit humanity. The affiliation identifies the author only. See the [personal research license](LICENSE). Third-party costs are separate.

# ResearchFerry | Beginner’s guide

[Project home](README.md) · [中文指南](DEPLOYMENT.zh-CN.md)

**Start with GitHub alone.** Stop after step 1 for figures and tables. Complete steps 2–5 to send results to your Google Drive. Step 6 adds optional assistant access and desktop sync.

Use a personal account, an empty private repository and synthetic data. Handle sign-in, consent and billing decisions yourself. Keep passwords, verification codes, tokens and private keys out of chat. Review [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) and [usage terms](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features). Compute and storage can incur charges.

**If an assistant is helping you set up**, try “Walk me through this guide using synthetic data. Check access and existing projects first. Let me sign in and approve any charges. Stop before overwriting any existing work. Give me a run link and evidence for each completed step.”

## Pick a path

| Goal | Prepare | Success |
|---|---|---|
| Reproduce and download | A personal GitHub account with Actions enabled. No Google account or licensed statistics package required | Step 1, two ZIPs |
| Automatic Drive delivery | Your own Google account, Drive space and permission to manage an isolated Google Cloud project | Steps 2–5 and a verified readback. Stop for a budget decision if billing is required |
| Mobile requests | An assistant authorized for the private repository, workflow dispatch and downloads | Preview first in step 6. An already queued hosted job can continue when your computer is off |
| Many papers | A trusted management host that you control | Step 7. Your credentials and provisioning must be configured separately |

Check your Actions usage and the [test record](docs/ACCEPTANCE.md). An automatic initial check may precede your manual run. Download the two ZIPs from the manual run with a simulation job.

## 1. Run the examples in a browser

1. [Sign in to GitHub](https://github.com/login). On the full template page choose **Use this template → Create a new repository**. Select your personal account as owner, name the repository `PensionDemo`, select **Private** and leave **Include all branches** off.
2. Check for `.github/workflows/reproduce.yml` and `Dofiles/ResearchDemo/`. If you only have the guides and starter kit, obtain the matching template source first.
3. Choose **Actions → Research → Run workflow → main → Run workflow**. Open the new run and click each job to see its logs.

| Where to look | What to expect |
|---|---|
| selftest | `DISPATCH_TESTS_OK count=17` and `PROJECT_OFFLINE_TEST_OK`. Also look for STARTER_PANEL_VERIFIED and the StarterPanel-…zip panel bundle |
| simulation | `CLEAN_REBUILD_OK` and `PAIRED_RESULTS_VERIFIED rows=120 outcomes=3`. The first marker checks tables and plots rebuilt from computed outputs |
| Summary and Artifacts | Mean saving rises by about 0.623833. The full bundle contains two figures in both languages, tables and code. Save a copy before the configured 14-day retention period ends |

Manual tests leave Drive untouched. Skipped `drive_data`, `demo_input` and `demo_output` jobs are expected. To test other parameters, edit `Dofiles/ResearchDemo/parameters.json` in your private test repository and manually rerun that branch. The Drive parameter file is separate.

## 2. Prepare Drive and the offline helper

Download the [starter kit](docs/ResearchFerry-Starter.zip). Extract the outer archive only. In [My Drive](https://drive.google.com/), create an empty `PensionDemo` folder with two subfolders.

| Location | Action |
|---|---|
| `Raw_data/` | Upload the supplied `demo.xlsx`, `demo.dta`, `demo.mat` and `parameters.json` |
| `Results/` | Upload the original `Latest.zip` yourself. Keep this placeholder file and its ID for future updates |
| Your computer | Keep `Config/` and the offline helper `Setup.en.html` here |

Avoid shortcuts, spreadsheet conversion, resaving the workbook or repacking the ZIP. The initial request checks SHA-256 digests of the original files. Changing the bytes can fail the check.

Open `Setup.en.html` in a desktop browser. Fill in sections 1–3 and click **Generate**. This page generates text locally. It cannot create resources or verify account permissions.

| Required values | Where to find them |
|---|---|
| GitHub username and repository name | Last two parts of the repository URL. Preserve capitalization |
| Numeric owner and repository IDs | On `main`, choose **Add file → Create new file**. Save the contents of `Config/show-ids.yml` as `.github/workflows/show-ids.yml`. Commit, run **Actions → Show project IDs → Run workflow**, and copy both numbers from the summary |
| Google Cloud project ID and project number | Select a project you can manage in the [console](https://console.cloud.google.com/). Copy both distinct values from project information |
| Three folder IDs and the ZIP ID | Open the project, `Raw_data` and `Results`. Copy each ID after `folders/`. For the ZIP, copy the portion between `/d/` and the next slash in the file link |

## 3. Give the workflow temporary access to Drive

1. Check billing and permissions using [Google’s setup guide](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines). Under **APIs & Services**, enable the Google Drive, IAM, Cloud Resource Manager, IAM Service Account Credentials and Security Token Service APIs. Contact your administrator if restricted.
2. Replace `N` with the numeric repository ID. Under **IAM & Admin**, create a service account named `paper-N` and a global workload identity pool with the same ID. Add an OIDC provider named `github-N` with issuer `https://token.actions.githubusercontent.com` and the default audience. No JSON private key is needed.
3. Open `Config/oidc-mapping.csv`. Add all 10 mapping rows, skipping the header. The first maps `google.subject` to `assertion.repository_id`. Paste the helper’s full attribute condition into the provider. Keep the checks on owner, repository, actor, event, branch and workflow.
4. In the pool, choose **Grant access → Service account impersonation**. Select the service account and restrict the filter to `subject` equal to `N`. Match the principal against the helper’s output. Grant **Workload Identity User** only to that principal.
5. Keep Drive general access **Restricted**. Share `PensionDemo` with the generated service account email as **Viewer**. Grant **Editor** on the single file `Results/Latest.zip` only. Allow input downloads. Folder access extends to descendants, so keep unauthorized material outside this folder.

## 4. Send a panel result to Drive

Under **Code**, create `research-cloud` from `main`. As the personal repository owner, commit directly to this branch. Wait for each run to finish before proceeding.

1. Replace `Dofiles/drive.json` with the helper’s configuration. Make a normal commit without a run marker.
2. Copy the original `Config/project_request.json` into `Dofiles/project_request.json`. Use the commit title `[drive-data] Run synthetic panel 001`. Keep `demo.json` unchanged.
3. Open **Actions → Research → drive_data** for that commit. Find three `PROJECT_FILE_VERIFIED` lines. Match the 64-character digests after `PROJECT_AGGREGATES_VERIFIED` and `PROJECT_DRIVE_READBACK_VERIFIED`.
4. Download `Latest.zip` from its original file ID. In `Tables/metrics.json`, check that `request_id` is `demo-direct-001`, `commit` matches your commit, and `run_id` matches the number at the end of the run URL. Open `Tables/results.xlsx`.

**Expected results.** The panel has 30 households over four periods. Each file has 120 rows, four columns and no missing values, with `match=true`. The keys are `household` and `period`. Regressing `saving` on `pension` yields slopes of **0.3185284150** for pooled OLS and **−0.3753472222** for household fixed effects. The three files encode the same panel. The estimators use different sources of variation. The sign change alone cannot establish causality.

## 5. Preserve the last result and run again

**Archive before every update.** Copy the verified `Latest.zip` to your archive, name it after the paper and run ID, and check that it opens. Keep the original file in place. Both tasks share the same destination. Run them one at a time.

- **Repeat the panel.** Edit only `Dofiles/project_request.json`. Set `request_id` to `demo-direct-002` and `previous_zip` to the current readback digest. Commit as `[drive-data] Run synthetic panel 002`. Verify the new run ID, unchanged inputs and both slopes. Archive again.
- **Send the simulation figures.** In section 4 of the helper, enter the Drive ID of the original `parameters.json` and the latest ZIP readback digest. Regenerate. Add or change only `Dofiles/demo_run.json`. Commit as `[demo-run] Run synthetic simulation 001`. Check that `demo_input`, `simulation` and `demo_output` all passed. Look for `DEMO_DRIVE_READBACK_VERIFIED` and download the figures. Recalculate input digests after parameter edits and use a fresh request ID for each subsequent run.

A matching digest checks file integrity. Replication also requires the original code, inputs, sample rules, parameters and environment, followed by independent execution and comparison. ZIP digests can differ when run metadata changes.

## 6. Optional assistant and desktop access

Load the entire `.agents/skills/dispatch-research/` directory in an assistant that supports custom skills and script execution. Connect GitHub and Drive as needed. Check read, commit, trigger, log, download and archive access separately. With read-only access, review and commit changes yourself in GitHub. The dispatcher also needs individual Drive file IDs when preparing a panel request. Copying a template does not install the skill or transfer Drive permissions.

**First prompt.** “Use dispatch-research for a preview only. Check the environment, inputs, target branch and upload destination for PensionDemo. Identify missing permissions. Leave files unchanged and do not start a run.”

For Mac or Windows, install [Drive for desktop](https://support.google.com/drive/answer/13401938?hl=en) and choose streaming or mirroring. Open the same project’s `Results` folder locally and verify the run ID. Keep a separate backup because deletions can sync too.

## Troubleshooting

| Symptom | First checks |
|---|---|
| No run button | Workflow on the default branch, Actions enabled, write access |
| Green check but no Drive update | Actual job, branch, owner, title and changed files. Manual tests skip Drive |
| 403 or digest conflict | Identity mappings, principal, sharing and current file versions. Preserve the files and investigate before sending a fresh request |
| Unsupported data or method | Panel limits are three files, 128 MiB combined and 16 MiB for the summary ZIP. Use formula-free XLSX values, named two-dimensional real MAT matrices and coded DTA values. Confirm data-use permissions and computing requirements first |

[Create from template](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template) · [Run a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) · [Drive sharing](https://developers.google.com/workspace/drive/api/guides/manage-sharing) · [Connect GitHub to ChatGPT](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt)


## 7. Create a paper by name

In your private copy, choose **Actions → Plan a private paper → Run workflow** with SamplePaper. PAPER_PLAN_READY means preview only. To manage several projects, start from a separate clean private template. Preserve the defaults on main, keeping private configuration on research-cloud and outside Git. Never promote a modified research project into a blank template.

1. Start with the [single-paper guide](admin/README.md) or initialize the [multi-paper manager](admin/MANAGER.md) once. Preview with `python3 -I -B admin/manager.py plan SamplePaper`.
2. Load the [project skill](.agents/skills/start-paper-project/SKILL.md) in an assistant with permission to run scripts on a trusted host. Ask “Paper name SamplePaper. Preview only.” Verify all destinations, access and costs before authorizing creation and the first synthetic test. Administration requires additional tools. Browser replication does not.
3. Without Google Cloud, complete step 1 and use the optional [assistant transfer](.agents/skills/dispatch-research/references/assistant-transfer.md) for synthetic results. Request the run ID, digests and archive. This is a separate channel from native Drive transfer.
4. Follow the [acceptance checklist](docs/ACCEPTANCE.md) and keep a recovery copy. Stop for review if extra sharing or billing is requested.
