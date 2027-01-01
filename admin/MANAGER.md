本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager.

按[项目许可](../LICENSE)免费供个人非商业科研使用。禁止收费或商业化。Free for personal noncommercial research under the [project license](../LICENSE). No paid distribution or commercial use.

# ResearchFerry · 多论文管理端 / Multi-paper manager

**建项前检查。** 本地与已审核的 `main` 均须保留原版 `Dofiles/ResearchDemo/parameters.json`，包括 LF 换行。另开试验分支修改模型参数。

**Before provisioning**, keep the original `Dofiles/ResearchDemo/parameters.json` with LF line endings locally and on the reviewed `main`. Change model parameters on a separate test branch.

请将管理端主目录保留在“我的云端硬盘”根目录，避免重名。Keep the manager’s home folder directly under My Drive, with a unique name.

## 中文指南

**用途。** 用自己的个人私库管理多篇论文。每篇论文独立建私库、建云盘文件夹、上传模拟数据、登记源代码版本，并由管理端运行首次面板验收。原始研究数据不会被自动导入。单篇论文可直接采用[网页部署](../DEPLOYMENT.zh-CN.md)，跳过本指南。

**当前验证范围。** `python3 -I -B admin/test_manager.py` 用模拟的远端服务验证建项、两篇论文的隔离、输出和归档检查。实际 GitHub、Google 账号授权与云端读写须在自己的私有环境单独验收。电脑上执行的管理脚本需要保持在线到归档和复核结束。已有托管作业可以独立运行。

### 一次性准备

1. 选择自己的个人 GitHub 私库作为管理端。先依[直连教程](../DEPLOYMENT.zh-CN.md)完成面板回传，归档旧结果。保留空白 `main`，把配置留在 `research-cloud`。在 Settings → General 启用 Template repository。不得直接使用公开上游或带有历史资料的仓库。独立用户只用本人的授权，不能复用维护者的账号。
2. 在可信的本机或自有管理环境使用独立 Python 3.12 环境，进入**已审查的管理端 main 检出目录**。先检查 `admin/requirements.txt`，再执行 `python3 -m pip install -r admin/requirements.txt`。以 LF 换行检出，保持工作流和分析程序与已审查版本逐字节相同。安装 GitHub CLI 和 Google Cloud CLI，按[管理员指南](README.md)完成授权。用 `gh auth status` 核对个人身份，需能从私有模板生成新私库、读写私库内容和读取运行记录。私库生成涉及工作流文件，遵守账号的工作流权限和组织策略。
3. 用个人 Google OAuth 桌面应用和应用默认凭据（ADC）登录。可使用 `gcloud auth application-default login --client-id-file=CLIENT_FILE --scopes=https://www.googleapis.com/auth/drive.file`，把 CLIENT_FILE 换为自己保存在仓库以外的 OAuth 客户端文件。该命令会更新所在环境的 ADC，请使用独立管理环境。应用仅管理自己可见的文件，不能遍历整个云盘查重。不要向聊天发送凭证。本流程不需要服务账号私钥。
4. 从 GitHub 查阅管理端 `main` 和 `research-cloud` 分支最新提交。核对完整代码、工作流、服务账号与输入权限。确保当前没有运行中的作业。将以下命令的 OWNER/HOST、ACCOUNT、MAIN_SHA、CLOUD_SHA 替换为个人仓库全名、Drive 所有者邮箱和两条分支完整的 40 位提交号。
5. `python3 -I -B admin/manager.py init OWNER/HOST --email ACCOUNT --main MAIN_SHA --cloud CLOUD_SHA --apply`。只执行一次。此操作在个人云盘根部创建仅本人可见的 ResearchFerry-Papers-管理端编号 文件夹，生成 `~/.config/researchferry/manager.json`。可用 `--config` 选择其他仓库外私有路径。不会修改模板 main、重设身份或替换已有配置。

### 以后每篇论文

- 离线预演执行 `python3 -I -B admin/manager.py plan "PaperOne"`。用论文项目名替换 PaperOne。只检查名称和规划目录，不查远端。中文标题会生成带摘要后缀的仓库短名。
- 确认允许创建私库、上传模拟数据、共享目录、运行和归档后，执行 `python3 -I -B admin/manager.py create "PaperOne" --apply`。若初始化使用了自定义配置路径，继续传入同一 `--config`。省略 `--apply` 始终为离线预演。一次只处理一篇。
- 可选对话入口见[建项规则](../.agents/skills/start-paper-project/SKILL.md)。助手须有权限在已配置的可信环境执行上述命令。仅开通读权限时由本人执行。环境无法运行脚本时保留“未执行”状态。

| 验收点 | 应有结果 |
|---|---|
| 新论文 | 默认分支仅来自管理端 main，独立私库和云盘目录。12 个一级目录，Figures 下有 CN_BW 和 EN_CR。Raw_data 放三份模拟面板和一份模拟参数 |
| 授权 | 所有者保留归档权。管理端服务账号可读项目目录，只能写指定 Results/Latest.zip。未来放入同一目录的材料可能继承读取权限。限制性材料请单独管理 |
| 登记 | 论文 research-cloud 上的 project.json、project_request.json、project_analysis.py 原件按提交保存到管理端 Dofiles/papers/论文编号。仅管理端持有云端运行配置 |
| 首轮运行 | 管理端 `[paper-run]` 对应 managed_paper 成功。原始数据摘要、提交与运行号匹配。混合 OLS 约 0.3185284150，家庭固定效应约 −0.3753472222 |
| 归档与复核 | 所有者在 Results 保存 仓库名-Run-运行号.zip。归档与当前包逐字节一致。管理端 `[paper-audit]` 对应 audit_paper 只读复核成功后，返回 MANAGED_PROJECT_VERIFIED |

后续回传前归档原结果。需要重新提交面板时，先在论文研究分支更新请求，使用 run-论文编号-唯一短码。按[调度规则](../.agents/skills/dispatch-research/references/actions.md)重新固定三个源文件、输入 ID 与摘要，用新请求提交到管理端。请勿再次运行建项来替代复算。

**中断处理。** 配置目录中会留下每篇论文单独的私有 JSONL 记录。检查最后的提交、运行状态、云盘目标和归档。工具不会自动删除资源或强推。若身份、固定代码、服务账号或目录改变，先复查，禁止盲重试。未完成时保留原记录，人工处理缺失阶段。凭证、配置、日志及云盘编号均不应提交到公共仓库。

## English guide

Use this optional manager for multiple private papers. It creates a repository and a Drive folder per paper, registers pinned sources, checks a synthetic panel and archives the result. It does not import research data. For one paper, use the [browser guide](../DEPLOYMENT.md).

**Evidence boundary.** Run `python3 -I -B admin/test_manager.py` for offline tests with simulated GitHub and Drive services. Verify cloud permissions and transfers independently in your own deployment. Keep the owner-side script online until archival and audit finish. Hosted jobs already in the queue can continue independently.

### Set up once

1. On your own private personal repository, complete the [direct panel walkthrough](../DEPLOYMENT.md) and archive its output. Leave main clean, keep operational configuration on research-cloud and enable **Settings → General → Template repository**. Never select the public upstream or a repository containing old project data.
2. In a trusted, isolated Python 3.12 environment, check out the reviewed main branch with LF line endings. Review and install the dependencies with `python3 -m pip install -r admin/requirements.txt`. Follow the [administrator guide](README.md) to configure GitHub CLI and Google Cloud CLI. Check `gh auth status`. Use your own account with permission to generate private repositories from a workflow-enabled template, write repository contents and inspect Actions runs.
3. Use your own desktop OAuth client with Google Application Default Credentials. Run `gcloud auth application-default login --client-id-file=CLIENT_FILE --scopes=https://www.googleapis.com/auth/drive.file` using an external client file. This replaces ADC in that environment. Use a separate administration environment. Duplicate checks cover files the app can see only. Keep credentials out of chat and repositories. No service account key is required.
4. Review both branches, workflow, runtime identity and sharing. Wait for all running jobs to finish. Replace OWNER/HOST with the private template, ACCOUNT with the Drive owner email, and MAIN_SHA and CLOUD_SHA with the reviewed full 40-character commits of main and research-cloud, respectively.
5. Run `python3 -I -B admin/manager.py init OWNER/HOST --email ACCOUNT --main MAIN_SHA --cloud CLOUD_SHA --apply` once. This creates an owner-only ResearchFerry-Papers folder suffixed by the host ID in My Drive and stores `~/.config/researchferry/manager.json`. Use `--config` for a different private path outside the checkout. Existing configuration and main are left intact.

### Create and verify a paper

- Preview with `python3 -I -B admin/manager.py plan "PaperOne"`. Replace PaperOne with your title. The offline plan checks naming and layout only. Unicode titles receive a deterministic slug.
- Once explicitly authorized, run `python3 -I -B admin/manager.py create "PaperOne" --apply` with the same custom `--config` if used. Without `--apply` this remains an offline preview. Run one project at a time.
- The optional [project skill](../.agents/skills/start-paper-project/SKILL.md) requires authorized execution on that trusted administration host. With read-only tools, the owner must run the commands.

| Check | Expected result |
|---|---|
| New paper | Only main is copied into a new private repository. Its Drive hierarchy contains 12 folders, CN_BW and EN_CR under Figures, three panel fixtures and one parameter file |
| Sharing | The owner archives results. The host service account can read the project and update only Results/Latest.zip. New material may inherit read access. Keep restricted data outside |
| Registration | The exact project.json, project_request.json and project_analysis.py from the paper’s research-cloud commit are pinned under Dofiles/papers/PAPER_ID on the host. Only the host holds the runtime configuration |
| First run | The host’s `[paper-run]` starts managed_paper. Verify source hashes, commit and run ID. Pooled OLS is about 0.3185284150 and household fixed effects about −0.3753472222 |
| Archive and audit | The owner saves a matching REPO-Run-ID.zip under Results. A separate `[paper-audit]` starts audit_paper with read-only access. Expect MANAGED_PROJECT_VERIFIED only after it passes |

For subsequent analyses, archive the current result first. Update the paper’s request using a fresh run-PAPER_ID-SUFFIX identifier and follow the [dispatch rules](../.agents/skills/dispatch-research/references/actions.md) to pin the three source files, input IDs and digests again. Do not use project creation to rerun an analysis.

**Recovery.** Inspect the private JSONL receipt beside the configuration, the recorded commit and run, and the current Drive objects. The manager performs no automated deletion or force push. Review changed identities, host files or folder permissions before continuing. Recover an interrupted step manually. Keep receipts, identifiers and private configuration out of the public repository.
