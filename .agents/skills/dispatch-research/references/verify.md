# 验证与留档

## 会话内

将命令、种子、参数、解释器、依赖与运行时的程序、输入和输出对应起来。使用一次性新目录，保留物理文件和命令记录。下列命令均在技能根目录调用，路径替换为本次文件名。

- `python3 -B scripts/record.py save manifest.json --code model.py --input params.json --output table.csv --package numpy --seed 42`。各文件或包选项可重复。无输入文件、外部包或种子时省略相应项。命令行参数另存为输入文件。清单不含原始文件内容，保管输入和程序仍是必要的。
- 用相同输入和环境在新位置重新执行程序后，改用 verify 和实际新输出，保持同一选项顺序。逐字节一致才通过。PDF、ZIP 等带时间戳的格式可能改变，另用下述数值比较。仅执行 verify 不代表发生了重算。

## Actions 运行凭据

1. 用获授权的 GitHub 接口按确切仓库、工作流、提交和分支查找本次运行。若同一提交有多次执行，核实触发记录，使用 run ID 和 run_attempt，勿使用界面中的显示序号代替。未结束就等待，排队、取消、跳过或缺少日志均不报成功。
2. 在可信临时目录 DIR 保存该运行的 REST 元数据 run.json，指定尝试的作业列表 jobs.json（含 jobs 数组）和所需作业的原始纯文本日志文件，文件名为数字作业 ID 加 .log。可按原始行只保留工作流验证标记。不要将日志或凭据上传到仓库。核对工作流内容及实际触发身份，禁止采用来历不明的成功标记。
3. 对回传任务从**本次执行提交**取文件。模拟保存 demo_run.json。面板保存项目 project_request.json 原始字节，管理端取 Dofiles/papers/论文编号 下的请求，并另存 Dofiles/manager_run.json。管理端还需再查论文源提交及三文件摘要与登记。核实发布前、后的实际 Drive 文件 ID、父目录、版本和授权。下载本次实际 ZIP 到非共享临时目录。
4. 执行 `python3 -B scripts/receipt.py DIR ROUTE REPO_ID HEAD_SHA BRANCH RUN_ID ATTEMPT --archive RESULT.zip`。REPO_ID 为执行工作流的仓库数字编号，管理端时与论文编号不同。ROUTE 取计划中的 direct-panel、managed-panel、direct-demo 或 managed-demo。selftest 不带 --archive。原生入口按各自工作流实际日志和工件核验，不能套用此命令。
5. drive_readback 表示工作流日志中出现了匹配的读回摘要。archive_verified 要求还取到了匹配的原包并通过内部检查。归档是否持久留存另验。使用所有者授权按项目和运行编号另存不可覆盖的副本，附带脱敏运行记录，再下载复核。没有权限时明确记录未归档。计算身份不得自行扩大云盘共享。下载链接仅提供给授权对象。

## 论文复算

- 先确定原数据摘要、样本范围、程序提交、参数、引擎和依赖版本，以及目标表图、估计量、允许误差。保存旧包。旧提交只读，重算生成新的运行记录。禁止对浮动的当前参数直接声称复现旧表。回传会改变 Latest.zip，复算也须有明确许可。若有代码变化，应检查差异与重算范围。
- `python3 -B scripts/replay.py inspect RUN.zip --sha256 HEX` 检查支持的结果包。面板另带 --request 请求原件。未取得受信任摘要时，只能表示内部一致。
- `python3 -B scripts/replay.py compare OLD.zip NEW.zip --before-sha256 HEX1 --after-sha256 HEX2` 比较两份已取得的结果。面板须加 --before-request 和 --after-request 对应两次请求。该工具只支持模板规定的 ZIP 结构。面板摘要估计值的绝对容差为 1e-10，两期模拟为 2e-5。程序退出失败时报告差异或缺少证据，不能据此直接归因。图的底层数值与渲染质量分别核验。
- compare 只比较已有输出，rerun_performed 固定为 false。必须另有本次独立执行及基准记录才能报告已复算，提供两次运行号、输入和程序版本、逐项误差及不一致项。只核对归档时报告“历史包已核验”。没有验证的论文表图、识别假设和结论均不在复现范围。
