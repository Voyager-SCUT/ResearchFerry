本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。全部通用源码免费供个人非商业科研使用，禁止收费及任何商业化行为。愿以知识共享维护科研共同体，造福人类，推动科学进步。学校名称仅说明作者身份。详见[个人科研许可](LICENSE)，第三方服务费用另计。

# ResearchFerry｜新手部署指南

[中文首页](README.zh-CN.md) · [English guide](DEPLOYMENT.md)

**第一步只用 GitHub。** 想看表图，完成第一步即可。需要结果自动回到自己的 Google Drive，再做第二至五步。第六步接入对话助手和电脑同步，按需选择。

第一次请用个人账号、空白私库和模拟数据。登录、授权和费用决定由本人完成。不要把密码、验证码、令牌或私钥发给助手。先检查 [Actions 额度](https://docs.github.com/en/billing/concepts/product-billing/github-actions)和[使用范围](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)。云端运行和存储可能产生费用。

**也可以请助手协助部署。** “请按照本指南用模拟数据带我完成部署。先检查权限和同名项目，登录和付费由我确认。不要覆盖已有工作。每完成一步，给我相应的运行链接和验收依据。”

## 开始前选一条路径

| 目标 | 准备项 | 完成标准 |
|---|---|---|
| 只想复算并取回表图 | 注册 GitHub 个人账号并启用 Actions。无需 Google 账号或付费统计软件 | 完成第 1 步，下载两份 ZIP |
| 想让结果自动回到 Drive | 另备本人 Google 账号、Drive 空间及具备权限的独立 Google Cloud 项目 | 完成第 2 至 5 步并核对读回。出现结算或付费要求时，先暂停并确认预算 |
| 希望用手机提出需求 | 选能访问本人私库、触发工作流和读取工件的助手。核对每项授权范围 | 第 6 步先预演，再用合成数据核验。云端作业已排队后，电脑可关机 |
| 经常新建不同论文 | 另备本人控制的可信管理环境，按第 7 步选用单篇或多论文管理 | 自动建项需独立配置，发布方的权限不会转给你 |

完整示例会产生少量 Actions 用量。可先看[实测与未验证项](docs/ACCEPTANCE.md)。GitHub 的自动初始检查可能早于手动任务运行，请用带有 simulation 作业的手动运行下载两份 ZIP。

## 1. 在浏览器中跑通示例

1. [登录 GitHub](https://github.com/login)，在完整模板页点 **Use this template → Create a new repository**。Owner 选个人账号，名称填 `PensionDemo`，选 **Private**，关闭 **Include all branches**。
2. 检查仓库内有 `.github/workflows/reproduce.yml` 和 `Dofiles/ResearchDemo/`。若只有说明书和入门包，还需取得模板源码。
3. 选择 **Actions → Research → Run workflow → main → Run workflow**。进入刚创建的运行，点作业名查看日志。

| 位置 | 通过标志 |
|---|---|
| selftest | `DISPATCH_TESTS_OK count=17` 和 `PROJECT_OFFLINE_TEST_OK`。另有 STARTER_PANEL_VERIFIED 和 StarterPanel-…zip 面板结果包 |
| simulation | `CLEAN_REBUILD_OK` 和 `PAIRED_RESULTS_VERIFIED rows=120 outcomes=3`。前者核验从已有计算结果重建的表图 |
| Summary 与 Artifacts | 平均储蓄增加约 0.623833。完整包包含两幅双语图、表格和程序。工件保留期设为 14 天，请及时另存 |

手动自测不会访问 Drive。此时 `drive_data`、`demo_input`、`demo_output` 跳过是正常的。想在云端改参试算，可在自己的测试私库修改 `Dofiles/ResearchDemo/parameters.json`，再对同一分支手动运行。云盘参数是另一份文件。

## 2. 准备云盘和配置助手

下载[入门包](docs/ResearchFerry-Starter.zip)，只解压外层。在[我的云端硬盘](https://drive.google.com/)新建空白文件夹 `PensionDemo`，在里面建两个子目录。

| 位置 | 操作 |
|---|---|
| `Raw_data/` | 上传入门包中的 `demo.xlsx`、`demo.dta`、`demo.mat` 和 `parameters.json` |
| `Results/` | 本人上传原始 `Latest.zip`。这是供程序更新的占位包，保留原文件 ID |
| 本机 | 保留 `Config/` 和离线助手 `Setup.html`，无需上传 |

请勿转换为 Google 表格、重存 Excel、重新压缩占位包或使用快捷方式。首次请求绑定了原文件的 SHA-256 校验值。文件内容变化会导致校验失败。

用桌面浏览器打开 `Setup.html`，先填前三组，点“生成配置”。该页面只在本机生成文本，不创建资源，也不验证账号权限。

| 需要填写 | 到哪里找 |
|---|---|
| GitHub 用户名、仓库短名 | 仓库网址末尾两段，保留大小写 |
| 所有者数字 ID、仓库数字 ID | 在私库 `main` 点 **Add file → Create new file**，把 `Config/show-ids.yml` 原文保存到 `.github/workflows/show-ids.yml`。提交后运行 **Actions → Show project IDs → Run workflow**，从摘要抄录两个编号 |
| Google Cloud 项目 ID、项目数字编号 | 在[控制台](https://console.cloud.google.com/)选择能管理的项目，查看项目信息。两者不同 |
| 三个文件夹和 ZIP 的 ID | 打开项目、`Raw_data`、`Results`，分别复制网址中 `folders/` 后的编号。ZIP 链接取 `/d/` 后至下一条斜杠之间的编号 |

## 3. 让指定工作流临时访问 Drive

1. 按[Google 配置指南](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)核对项目结算状态和权限。在“API 和服务”启用 Google Drive、IAM、Cloud Resource Manager、IAM Service Account Credentials、Security Token Service 五项 API。无权配置时请管理员协助。
2. 以下 `N` 代表仓库数字 ID。在“IAM 和管理”下创建服务账号 `paper-N`，再创建同名的全局工作负载身份池。在池中添加 OIDC 提供方 `github-N`，颁发者为 `https://token.actions.githubusercontent.com`，使用默认受众。无需下载 JSON 私钥。
3. 打开 `Config/oidc-mapping.csv`，按两列逐行添加全部 10 条映射，跳过表头。第一条是 `google.subject` 对应 `assertion.repository_id`。将助手生成的完整属性条件填入提供方，保留对所有者、仓库、触发人、事件、分支和工作流的检查。
4. 在身份池选择 **Grant access → Service account impersonation**，选该服务账号，限定 `subject` 为 `N`。核对授权主体与助手输出一致，角色为 **Workload Identity User**。不要授权整个池。
5. 在 Drive 保持常规访问“受限”。将 `PensionDemo` 共享给助手显示的服务账号邮箱，设为**查看者**。只将单个 `Results/Latest.zip` 提升为**编辑者**。输入须可下载。目录查看权限会向下继承，未获授权资料请放在共享范围外。

## 4. 回传第一张面板结果表

在 GitHub 的 **Code** 页从 `main` 创建 `research-cloud`。以下操作均由个人仓库所有者在该分支直接提交。每次等前一轮结束。

1. 用助手生成的配置替换 `Dofiles/drive.json`，普通提交，标题不加运行标记。
2. 用入门包的 `Config/project_request.json` 原文替换 `Dofiles/project_request.json`。提交标题填 `[drive-data] Run synthetic panel 001`。保留 `demo.json` 原样。
3. 打开本次 **Actions → Research → drive_data**。核对 3 条 `PROJECT_FILE_VERIFIED`。确认 `PROJECT_AGGREGATES_VERIFIED` 和 `PROJECT_DRIVE_READBACK_VERIFIED` 后的 64 位摘要相同。
4. 下载原 ID 的 `Latest.zip`。在 `Tables/metrics.json` 核对 `request_id` 为 `demo-direct-001`，`commit` 对应本次提交，`run_id` 对应运行网址末尾的编号。再打开 `Tables/results.xlsx`。

**标准答案**　30 户 × 4 期，每张表 120 行、4 列、缺失 0，`match=true`。以 `household` 和 `period` 为键，用 `pension` 解释 `saving`。混合 OLS 斜率约为 **0.3185284150**，家庭固定效应斜率约为 **−0.3753472222**。三份文件是同一面板的不同格式。两种估计使用的变异来源不同，符号差异不能证明因果关系。

## 5. 保存上一版，再复算或回传图表

**每轮先归档。** 将已核验的 `Latest.zip` 复制到自己的归档目录，按论文名和运行 ID 命名，确认副本可打开。保留原件。两类任务共用同一个目标，必须串行。

- **复算面板**　只改 `Dofiles/project_request.json`。将 `request_id` 改为 `demo-direct-002`，将 `previous_zip` 换成当前 ZIP 的读回摘要。提交标题填 `[drive-data] Run synthetic panel 002`。核实新运行 ID、相同输入和两项系数，再次归档。
- **回传模拟图表**　在配置助手第 4 组填写云盘中原版 `parameters.json` 的文件 ID 和最新 ZIP 读回摘要，重新生成。只新建或修改 `Dofiles/demo_run.json` 一个文件，提交标题填 `[demo-run] Run synthetic simulation 001`。确认 `demo_input`、`simulation`、`demo_output` 全通过，检查 `DEMO_DRIVE_READBACK_VERIFIED` 并下载表图。改过参数须重取输入摘要，后续运行使用新请求号。

摘要匹配证明文件一致。真正复现还需固定程序、输入、样本、参数及环境，独立重算并比较结果。运行信息变化可能导致 ZIP 摘要不同。

## 6. 可选的对话调度与电脑同步

在支持自定义技能和脚本执行的助手中加载 `.agents/skills/dispatch-research/` 整个目录。按需连接 GitHub 和 Google Drive。分别验证读取、提交、触发、日志、下载和归档权限。仅有读取权限时，由本人审核后在网页提交。调度器准备面板请求时还需逐份确认 Drive 文件 ID。复制模板不会自动安装技能或继承云盘授权。

**先发这句话**　“摆渡科研，只预演。检查 PensionDemo 的计算环境、输入、目标分支和回传位置，说明还缺哪些权限。不要修改任何文件或启动计算。”

如需在 Mac 或 Windows 访问结果，安装 [Google Drive 桌面版](https://support.google.com/drive/answer/13401938?hl=zh-Hans)，选择在线访问或镜像。在本地打开同一项目的 `Results` 核对运行号。同步删除也可能传播，请另存备份。

## 遇到问题先查这里

| 现象 | 先检查 |
|---|---|
| 没有运行按钮 | 默认分支是否包含工作流、Actions 是否启用、本人是否有写权限 |
| 运行成功但云盘没变 | 查实际作业、分支、所有者身份、标题和变更文件。手动自测不写盘 |
| 403 或摘要冲突 | 核对身份映射、授权主体、文件共享和最新版本。保留现状，查明原因后再提交新请求 |
| 真实数据超限或方法不支持 | 面板入口最多 3 份、合计 128 MiB，汇总包最多 16 MiB。XLSX 用无公式值表，MAT 指定二维实数矩阵，DTA 按编码值读取。正式研究先核准数据用途和计算环境 |

[GitHub 建仓](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template) · [运行工作流](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) · [Drive 共享](https://developers.google.com/workspace/drive/api/guides/manage-sharing) · [ChatGPT 连接 GitHub](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt)


## 7. 只输入论文名即可建项吗？

在个人私库点 **Actions → Plan a private paper → Run workflow**，标题输入 SamplePaper。日志中出现 PAPER_PLAN_READY 只表示预演通过，不会创建资源。以后需要多篇论文时，请另用干净私有副本作为管理端，保留 main 默认参数，真实配置只放在各自的 research-cloud 分支和仓库外。不要把已经改过的论文仓库作为空白模板。

1. 只想独立建立一篇论文，按[单篇管理指南](admin/README.md)运行离线预演。多篇共用本人管理端，按[多论文指南](admin/MANAGER.md)完成一次授权，先用 `python3 -I -B admin/manager.py plan SamplePaper` 预览。
2. 让能在可信管理环境执行脚本的助手加载[建项入口](.agents/skills/start-paper-project/SKILL.md)。先发“论文项目名称：SamplePaper。仅预演”。确认私库、云盘、授予范围和费用后，再明确授权建项与首次合成测试。自动化管理端需要额外工具，纯网页复现无需在电脑安装。
3. 暂不能配置 Google Cloud 时，可在步骤 1 后按[授权助手转存](.agents/skills/dispatch-research/references/assistant-transfer.md)保存合成结果。要求返回原运行号、转存前后摘要和独立归档。不要把助手转存标为原生直连。
4. 按[验收清单](docs/ACCEPTANCE.md)核对。保留独立回滚副本。若有付费或额外共享提示，先停下核对范围。
