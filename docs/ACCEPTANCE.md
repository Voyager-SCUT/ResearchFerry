本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。遵循[个人科研许可](../LICENSE)，禁止收费和商业化。

# 按同一输入独立复算 / Independent acceptance

在 [中文指南](../DEPLOYMENT.zh-CN.md) 或 [English guide](../DEPLOYMENT.md) 完成浏览器部署后验证。验收包为[人工合成样本](ResearchFerry-Starter.zip)。请勿将实际研究数据、凭据、个人标识或私人运行链接提交至上游。

| 验收项 / Test | 合格条件 / Pass criteria |
|---|---|
| 私有复刻 / Private replica | Use this template → Private, main only. 独立仓库编号与提交历史，起始文件树相同。Different repository ID, identical initial tree. |
| 空白状态 / Clean start | Actions → Template checks. No credentials or registry. 管理端预演零写入，测试使用模拟服务。Offline plans and mock services. |
| 建项 / Provision | Actions → Plan a private paper with SamplePaper → PAPER_PLAN_READY. 实际创建需另验私库、12 个一级目录、权限、登记与首次实跑。Verify creation separately after authorization. |
| 面板 / Panel | Research → selftest → StarterPanel ZIP. 三份格式各 120 行，4 列，0 缺失，完全一致。Pooled slope 0.3185284150, household FE −0.3753472222, absolute tolerance 1e−9. |
| 模拟 / Simulation | Research → simulation → ResearchDemo ZIP. 20 × 6 paired observations. β 0.96 → 0.98, gross return 1.03. 平均储蓄增量 0.623833 ± 0.000001。Check results.xlsx, both PDF and PNG languages, environment and clean rebuild. |
| 复现 / Replay | 使用另一私有副本独立运行 Research。核对 12 项汇总与两项回归系数。Compare metrics from separate runs, allowing distinct metadata. ZIP hashes can differ. |
| 回传 / Delivery | 原生直连仅凭 PROJECT_DRIVE_READBACK_VERIFIED 或 DEMO_DRIVE_READBACK_VERIFIED 和实际下载的同摘要文件确认。Assistant transfer, browser downloads and mocked Drive are separate tests. |
| 软件 / Engines | 原生 MATLAB 与 Stata 必须检查各自原生任务的有效授权和实际日志。Reading MAT/DTA or running Octave cannot certify those engines. |

## 2027-01-01 验收记录 / Verification record

**结论**　同一 GitHub 个人账号下，用私有模板与独立私有副本完成了两次云端重算。副本只复制 main，首次提交历史独立，初始 Git 文件树一致，共 108 份文件。测试仅使用合成数据。以下记录不包含项目地址、授权主体和云盘编号，任何部署者都应在自己的环境复验。

**Scope.** Two private repositories under the same personal account ran the same source in separate GitHub Actions runs. The generated copy had its own history and an identical starting tree. The tests used synthetic inputs only. They do not establish fresh-account authorization.

| 实测项目 / Check | 结果 / Observed |
|---|---|
| 已验收的 Git 树 / Tested tree | `4b76714d2d23aa7e6407397a45f1f8d7ced56c7a` · 记录此报告后仅更新说明文档。This record follows the tested tree as a documentation update. |
| 检查 / Distinct cases | 41 管理与隔离 + 17 调度与复现 + 9 模拟传输 + 7 托管任务 + 6 Stata 接口 = **80**。Remote-service tests use simulated services, with the real Docker worker on Actions. No Stata execution. |
| 建项 / Project setup | GitHub 网页实际创建私有副本，Actions 建项预演返回 PAPER_PLAN_READY。Browser replication and a no-write project plan passed. Full provisioning with live Google IAM remains untested. |
| 实证 / Panel | 30 × 4，OLS 0.31852841501564133，FE −0.3753472222222223。两次点估计之差均为 0。Both slopes matched exactly. |
| 数值模拟 / Simulation | Python + GNU Octave 8.4.0，平均储蓄 39.24053917 → 39.86437215。12 项差值全为 0。Maximum absolute deviation from the independent analytic solution across all 12 metrics was 2.85 × 10⁻⁷ or less. |
| 交付 / Files | 两份结果工作簿均可读，模拟工作簿含 7 张表。每次模拟 4 个单页 PDF、4 个 600 dpi PNG。Two workbooks and eight figure files per complete run. |
| 助手转存 / Assisted copy | 对照原版合成输入，依次更新独立测试目录的单一 ZIP。两个结果均下载并分别另存，归档和读回字节与各自的 Actions 工件相同。The assistant verified the same file ID and two archives by download and digest. |

**未通过实地验收的路径**　当次测试环境无法访问 Google Cloud 控制台（HTTP 403），未创建新身份或绑定结算账户。Actions 计算读取仓库自带的合成样本。另行通过授权助手核对 Drive 上的同字节输入和输出。原生 Actions → Drive 直连、多项目真实身份建项与跨账号复测待完成。原生 MATLAB、Stata、手机全程控制与桌面同步也未实测。

**Pending live checks.** Google Cloud console access returned HTTP 403. No Cloud identity or billing link was created. The Actions worker read the bundled inputs. A separate authorized assistant checked matching files on Drive and transferred both outputs. Verify native Drive I/O, live provisioning, cross-account deployment, licensed engines, phone-only control and desktop sync separately.

## 保存可复核证据 / Keep private evidence

记录仓库、分支、提交、运行号、尝试号、程序版本、输入摘要、结果摘要和核对人。上传前用可信来源的摘要核验每个 ZIP。不要解压执行未知程序。保留历史结果，在新目录复算。

From the repository root, replace FILE and HASH with the downloaded ZIP and the expected SHA-256 from its run. Run `python3 -B .agents/skills/dispatch-research/scripts/replay.py inspect FILE --sha256 HASH`. To compare, run `python3 -B .agents/skills/dispatch-research/scripts/replay.py compare BEFORE AFTER --before-sha256 OLD --after-sha256 NEW`. For the starter panel, append `--request PATH` to inspect and `--before-request PATH --after-request PATH` to compare. PATH is the extracted Config/project_request.json. For other panels use each run’s actual request. Keep the original inputs and receipts outside Git. A matching hash checks file integrity only. Independent numerical reproduction is a separate step.

## 不应放行 / Negative controls

变更输入、错用项目标识、旧包冲突、缺失许可、跨论文登记错配时停止对应操作。私有模拟服务中的拒绝测试不会验证 Google 的实际授权策略。每个新账号都应完成独立回传测试并自行核对权限。

Stop on altered inputs, cross-paper bindings, stale results or missing permissions. Simulated refusals cannot establish live IAM behavior. Verify native transfers independently in every new account.
