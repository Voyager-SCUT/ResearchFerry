# 云端执行

确认用户选择的项目、实际登录身份和授权范围，核实仓库数字 ID、私有性、工作流、分支头和是否有未完成作业。不得将同名、名称相近的仓库互换。只有显式要求试跑模板时可使用空模板的无回传路径。不在模板 main 写入论文请求、私有配置或原始资料。

## 无回传

- selftest 优先通过已授权的 Actions 网页或接口运行 Research（.github/workflows/reproduce.yml）并选择指定分支。未指定时用 main。只有在用户许可修改个人论文私库且缺少手动调度能力时，可在已核准的 research-cloud 分支以一次 [demo-test] 开头的提交更新 run-request.txt，内容仅填不含隐私的新请求号。不得加入其他标记。此入口只对内置合成面板和模拟生效，既不读取也不更新 Drive。
- 如需修改模拟参数，区分仓库内置的 Dofiles/ResearchDemo/parameters.json 与云盘回传使用的 Raw_data/parameters.json。未经授权不改原文件。自测采用实际运行的仓库参数。
- 原生使用 Native MATLAB 或 Native Stata 手动任务。仅在已核对合规许可、授权用户、托管或自托管运行器和合成面板入口后发起。验证实际执行日志及工件。不得混用授权、下载私钥或提交凭据。

## 直连与管理端

1. 识别部署。直连在论文自身私库 research-cloud 上有有效 Dofiles/drive.json。管理端为已配置的私有 ResearchFerry 的 research-cloud，论文另有私库与登记。按既有建项流程查项目归属、源提交及目录映射，检查登记精确一致。若主机无登记或两条路径冲突，停止。普通用户不能继承别人的私有管理端。
2. 核对已授权输入的当前 ID、名称、父目录、只读权限、SHA-256、字节数、版本，以及指定 Results/Latest.zip 的 ID、父目录、摘要、版本和写权限。先检查上次结果并使用所有者权限创建或核实同摘要的独立归档。首个确知为空的配套占位包可以跳过。两类任务串行。重试前查既有请求、运行和云盘实际版本，不盲目重发。回传前有冲突就停止。
3. 面板仅接受已核准的三种任务和固定输入。在临时 SOURCE 目录准备 project_request.json，逐个绑定 path、format、id、sha256 及表格或矩阵选项，填入 request_id 与 previous_zip。用可信版本的 project_io.validate_request 检查，勿导入未经审查的论文代码。管理端模式先在论文研究分支保存已审查的程序和请求，取该提交上 project.json、project_request.json、project_analysis.py 的原始字节，用二进制保存，避免换行变化。demo 则固定唯一的 Raw_data/parameters.json，验证只有三个正数、满足内点条件、4 KiB 以内。不可传微观资料。
4. 核对上一步实际取得的材料后，在本次私有临时目录生成 OBS.json。只允许从本次检查填写布尔值，不能照抄用户上传的声明或虚构结果。用 `python3 -B scripts/dispatch.py prepare OPTIONS.json OBS.json SOURCE NEW_DIR` 生成待提交文件。source 为上步临时目录。输出只表示 staged_only。绝不提交 OBS、OPTIONS、临时资料或整棵目录。
5. 获取 GitHub 最新分支头，与 expected_head 比较，复查文件摘要和请求号。只使用输出中的 title 和 files 内路径。调用 GitHub 的 create_tree 以对应原树为基底，再 create_commit 与 update_ref，指定已核实的父提交、expected_sha 和 force=false。使用获准的等价 Git 操作也可。确认新提交、变更文件和实际触发人，不绕过受保护分支。若触发人非所有者或提交被拒，说明待办，避免重复提交。
6. 等待准确提交的运行完成，按 verify.md 检查。管理端面板使用 [paper-run]，只改变被选项目登记快照与 manager_run.json。独立面板使用 [drive-data]，只改 project_request.json。两种图表使用 [demo-run]，仅改 demo_run.json。不可将标记混用。

## OBS 字段

- owner_verified、private、queue_idle、scope_verified、authorized、request_unused 分别要求拥有者身份、私库、无并发、授权边界、此次写回许可、未使用的新请求号均已验证。
- branch 固定 research-cloud，head 为提交目标当前完整 SHA，deployment 同计划，repo_id 为目标论文数字编号字符串，request_id 为新编号。管理端面板用 run-论文数字编号-唯一短码。
- previous_zip 是当前目标包 SHA-256。archive_sha256 为归档回读摘要。仅配套占位包可将其置 null 并注明 fresh_placeholder=true。其他已验证的初始包应先保存一份。
- files 依请求顺序列出每份输入的 path、id、sha256 和整数字节数 size。managed-panel 另填 source_commit 为论文源提交、registry_sha256 为管理端已登记的 project.json 原始字节摘要。
- 所有编号、SHA 和请求名按字符串传递。配置和摘要只能证明内容及目标对应，权限和新旧版本须通过真实平台核实。
