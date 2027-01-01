本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。仅限个人非商业科研免费使用，禁止收费及商业化，详见[许可条款](../LICENSE)。

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. Free for personal, noncommercial research only. Charging and commercial use are prohibited under the [license](../LICENSE).

# 论文建项工具 · Paper provisioning

[中文部署指南](../DEPLOYMENT.zh-CN.md) · [English setup](../DEPLOYMENT.md) · [多论文管理端 / Multi-paper manager](MANAGER.md)

**建项前检查。** 本地与已审核的 `main` 均须保留原版 `Dofiles/ResearchDemo/parameters.json`，包括 LF 换行。另开试验分支修改模型参数。

**Before provisioning**, keep the original `Dofiles/ResearchDemo/parameters.json` with LF line endings locally and on the reviewed `main`. Change model parameters on a separate test branch.

## 选择方式

浏览器自测无需此工具。以下命令在本人控制的管理机上运行，起点是从 ResearchFerry 默认分支生成的空白个人私库。保留其 `main` 干净，选择 **Settings → General → Template repository**。所有者、程序和身份均由部署者自行提供。

| 需要 | 入口 | 外部变更 |
|---|---|---|
| 只看名称、目录及参数 | `python3 -B admin/create_project.py StudyA` | 无联网、无配置读取、无账号操作 |
| 无凭据预演和单元测试 | 私库中选择 **Actions → Plan a private paper → Run workflow**，仅输入模拟标题 | 只产生 Actions 运行记录，可能消耗额度 |
| 每篇论文独立计算身份 | 按下文配置后运行 `python3 -B admin/create_project.py StudyA --apply` | 新建独立私库、云盘目录、身份和首轮面板结果 |
| 一个计算身份管理多篇论文 | 按[独立管理端指南](MANAGER.md)初始化管理端，再使用 `admin/manager.py` | 在管理端私有研究分支登记论文，生成对应的独立私库和云盘资料 |

### 逐篇独立部署

1. 在可信管理机下载本人私库已审查的默认分支。进入仓库根目录。安装 Python 3.12、GitHub CLI 和 Google Cloud CLI。建议先用 `python3 -m venv .venv` 创建并激活虚拟环境，再执行 `python3 -m pip install -r admin/requirements.txt`。本说明中的命令适用于 Bash。Windows 可用 WSL。
2. 在隔离的管理环境用 `gh auth login` 登录个人账号，确保获准读取私有模板、生成私库、管理研究分支和查看 Actions。用 `gcloud auth login` 登录指定 Google 账号，核实可管理专用项目、API、工作负载身份池和服务账号。确认费用及组织限制，不能在第三方代码或公共运行器中放置管理凭据。
3. 将 `admin/owner.example.json` 复制到仓库外的 `~/.config/researchferry/owner.json`。每项保留字符串类型，核准所有者和仓库的数字编号。用 `gh api repos/OWNER/TEMPLATE` 取用户名、仓库短名、`owner.id` 和 `id`，用 `gh api repos/OWNER/TEMPLATE/branches/main --jq .commit.sha` 取审查通过的完整提交号。将 `OWNER/TEMPLATE` 换为本人私库。填写 Google 邮箱、项目 ID 和项目数字编号。文件只用于本机，建议权限为 0600。
4. 使用已获准的专用 Google Cloud 项目。为其设置标签 `research-ferry=template-N`，其中 N 为私有模板数字编号，避免误用其他项目。若确需新建项目，先核实配额和权限，填写全新项目 ID，将 `project_number` 设为 `NEW`，显式运行 `bash admin/setup-template.sh --create-cloud --apply`。此次仅创建带标签的项目，不自动关联结算账户。按组织要求独立处理结算，再将 `NEW` 换为项目数字编号。已有项目请跳过创建。
5. 运行 `bash admin/setup-template.sh` 只显示操作范围。运行 `bash admin/setup-template.sh --apply` 后，程序会核对模板、账号和项目，启用所需 API，建立或核实模板自己的无密钥身份。已存在的权限、密钥或配置冲突会阻止修改。此步骤不会创建 Drive 文件夹、自动提交模板配置或启动回传。若仅需逐篇直连，也可由管理员预先启用[五项 API](../DEPLOYMENT.zh-CN.md)并跳过模板身份创建。每篇新论文仍会创建自己的身份。
6. 为 Google Drive 创建个人桌面应用 OAuth 客户端，按需配置测试用户。将下载的客户端配置放到仓库外。在独立用户环境执行 `gcloud auth application-default login --client-id-file=PATH --scopes=https://www.googleapis.com/auth/drive.file`，将 PATH 换成实际文件路径。授权必须对应配置中的邮箱。此命令会更新本机应用默认凭据，请勿覆盖其他项目正在使用的凭据。此范围只能看到该应用创建或获准访问的文件。请本人另查云盘根目录是否有未对应用开放的同名项目。
7. 身份与权限确认后，先用模拟论文名预演，再显式运行 `python3 -B admin/create_project.py StudyA --apply`。名称支持中文，必要时仓库名附带稳定的短摘要。管理机需保持运行以轮询和验收。程序在个人云盘根目录创建新的项目及 12 个子目录、两类图目录、三份模拟面板、参数文件和占位包。专用账号获得项目查看权限和单个 ZIP 的编辑权限。未经许可的资料请勿放入该目录。
8. 只有实际 `drive_data` 作业成功、结果包和工作簿核验通过且本地归档写入成功时才会输出 `VERIFIED`。记录和首轮归档保存在 `~/.local/state/researchferry/`。可用 `--config` 和 `--state` 指定仓库外的位置。首次面板验收后，可按[部署指南](../DEPLOYMENT.zh-CN.md)进行图表回传。后续运行前先归档。不要把私人记录提交到仓库。

**中断处理。** 遇到冲突、权限延迟或超时，已创建的资源会保留。先查看本地记录、GitHub 仓库、运行和云盘现状。检查未完成的步骤后再决定如何恢复。不得为绕过查重而删除已有记录。自动建项不会重复覆盖同一项目，也不负责自动回滚。

## Choosing a deployment

Browser-only tests need no administration tools. Start from a clean personal private repository generated from the default branch of ResearchFerry. Keep `main` clean and enable **Settings → General → Template repository**. Use your own accounts on a trusted administration machine.

- **Offline preview.** Run `python3 -B admin/create_project.py StudyA` to inspect the paper name and folders. It reads no account settings and makes no API calls.
- **Hosted preview.** In the private repository open **Actions → Plan a private paper → Run workflow**. Enter a synthetic title. This creates an Actions run and may use quota. It provisions no paper.
- **Direct mode.** Follow the steps below to give each paper a dedicated identity.
- **Managed mode.** See [MANAGER.md](MANAGER.md) to register independent papers through a shared private host.

### Direct mode

1. Download the reviewed default branch of your private template and work from the repository root. Install Python 3.12, GitHub CLI and Google Cloud CLI. Create and activate a virtual environment with `python3 -m venv .venv`, then run `python3 -m pip install -r admin/requirements.txt`. Commands assume Bash or WSL.
2. Sign in using `gh auth login` and `gcloud auth login` in an isolated operator environment. Confirm access to private template generation, branch updates, Actions reads, the dedicated Cloud project, APIs, identity pools and service accounts. Check billing and organization restrictions. Keep operator credentials away from untrusted code and public runners.
3. Copy `admin/owner.example.json` outside the checkout to `~/.config/researchferry/owner.json`. Keep fields as strings. Substitute your private template for OWNER/TEMPLATE. Read the login, repository name, `owner.id` and `id` with `gh api repos/OWNER/TEMPLATE`. Review and pin the full commit with `gh api repos/OWNER/TEMPLATE/branches/main --jq .commit.sha`. Enter your Google email, Cloud project ID and numeric project number. Keep this file private, preferably mode 0600.
4. Use an approved dedicated Cloud project labeled `research-ferry=template-N`, replacing N with the numeric template ID. For a new project only, verify permissions and quota, use a fresh project ID, set `project_number` to `NEW` and explicitly run `bash admin/setup-template.sh --create-cloud --apply`. This creates the labeled project without linking billing. Handle billing separately and replace `NEW` with the assigned number. Skip creation for existing projects.
5. Run `bash admin/setup-template.sh` to preview the scope. Adding `--apply` checks identity and template pins, enables APIs and provisions or verifies the template’s keyless identity. Conflicting permissions, keys and settings halt the operation. No Drive setup, commits or transfers occur here. For direct mode alone, an administrator can instead enable the [five APIs](../DEPLOYMENT.md) in advance and skip the template identity. Each child receives a dedicated identity.
6. Create a desktop OAuth client for Drive and configure your own test user if needed. Keep its client file outside the repository. In an isolated user environment run `gcloud auth application-default login --client-id-file=PATH --scopes=https://www.googleapis.com/auth/drive.file` with your file path. Authorize the configured email address. This updates local Application Default Credentials. Avoid changing credentials used by other projects. The app sees only files it creates or can access. Separately check My Drive for invisible name conflicts.
7. Preview a synthetic name, then run `python3 -B admin/create_project.py StudyA --apply`. Non-ASCII titles receive stable repository slugs. Keep the operator machine running to poll and verify results. The tool creates a private repository and a My Drive project with 12 subfolders, two figure subfolders, three panel files, model parameters and a placeholder ZIP. The dedicated account can view the project and edit only the output ZIP. Keep unauthorized data outside the project.
8. `VERIFIED` requires a successful `drive_data` job, verified package and workbook, and local archive. Receipts and the initial archive go to `~/.local/state/researchferry/`. Override with `--config` and `--state` outside the checkout. See the [deployment guide](../DEPLOYMENT.md) for subsequent figure transfers. Archive each result before the next run. Keep receipts private.

**Interrupted setup.** Partial resources are preserved. Review receipts, GitHub work, Cloud resources and Drive files before continuing. Do not delete receipts to bypass duplicate protection. Existing projects are never automatically replaced or rolled back.

## 管理端底层工具 · Relay helpers

以下辅助命令仅准备本地文件。真实建项、身份核对及云端提交按[管理端指南](MANAGER.md)执行。These helpers prepare local files only. Follow the [manager guide](MANAGER.md) for authenticated operations.

| 仓库根目录命令 / Command from repository root | 作用 / Purpose |
|---|---|
| `python3 admin/relay.py plan TITLE` | 校验名称和目录 / Validate title, repository slug and layout |
| `python3 admin/relay.py seed ID ROOT OUT` | ID 为私库数字编号，ROOT 为项目文件夹 ID。生成三份样本和专属占位包 / Use the numeric paper ID and Drive project folder ID to seed a fresh directory |
| `python3 admin/relay.py register INFO SAMPLES OUT` | INFO 含 title、repo_id、project_folder、input_folder、results_folder、latest_file 和 files。files 将三个样本文件名映射到其 Drive ID / Validate metadata and write a registration and request from the original seed |
| `python3 admin/relay.py snapshot SRC ID SHA OUT` | SRC 包含 project.json、project_request.json、project_analysis.py 原件。SHA 为对应提交的完整编号 / Pin the three files and the full source commit in a new job file |

离线测试 / Offline checks — `python3 -B -m unittest discover -s admin -p 'test_*.py'`. Tests use synthetic inputs and mocked services. Successful tests do not verify an owner's live credentials.

[Template API](https://docs.github.com/en/rest/repos/repos#create-a-repository-using-a-template) · [Cloud identity](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) · [Application Default Credentials](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment) · [Drive scope](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
