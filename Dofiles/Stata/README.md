本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。全部通用源码免费供个人非商业科研使用，禁止收费及任何商业化行为。

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited.

# 原生 Stata 面板示例

本例由 Stata 生成与 `Dofiles/build_demo.py` 相同的 30 户、4 期平衡面板。使用 `regress saving pension` 估计带常数项的混合 OLS，使用 `xtreg saving pension, fe` 吸收家庭固定效应。两种回归均未加入时期固定效应。这里仅核对模拟数据的点估计，不作因果推断。

## 本地运行

安装并激活 Stata 14 或更高版本，准备 Python 3.9 或更高版本。Python 入口只用标准库，负责启动原生软件与核验输出。若系统无法从 PATH 找到 Stata，请在运行主机的环境变量 `STATA_BIN` 中填写可执行文件的绝对路径。macOS 图形版可使用 `/Applications/Stata/StataMP.app/Contents/MacOS/StataMP`，按已安装的版本替换应用和程序名。

在仓库根目录执行 `python -B Dofiles/Stata/run_stata.py Results/Stata-001`，每次选用新的输出目录。也可在空目录的全新 Stata 会话中运行 `do "/绝对路径/Dofiles/Stata/panel.do"`，仅生成原生汇总表 `native.csv`。

## 私有仓库手动调度

1. 为受信任的私有仓库注册专用自托管运行器，保留 `self-hosted` 标签并添加 `stata`。在运行器服务账户下验证 `python` 命令和 Stata 批处理可用。Linux 使用 `-b`，macOS 图形版使用 `-e`，Windows 使用 `/e`。
2. 确认授权涵盖该主机、用户及使用方式。在仓库 Settings → Secrets and variables → Actions → Variables 设置 `STATA_ENABLED=true`。默认只允许个人仓库所有者触发。组织仓库需用 `STATA_OPERATOR` 指定获授权的 GitHub 用户名。许可证、序列号及授权文件留在受控主机上。
3. 从 Actions → Native Stata → Run workflow 选择默认分支或已审核的 `research-cloud`。该工作流只接受手动触发。开关未启用时作业跳过，运行器离线时手动作业可能排队，日常研究工作流不依赖它。

## 验收

期望得到 120 个观测、30 户，OLS 斜率 0.3185284150、截距 13.0842848453，家庭固定效应斜率 −0.3753472222。Stata 与 Python 分别按未舍入参考值核验，系数绝对误差须小于 1e−10。

成功时交付 `Tables/results.csv`、`Tables/metrics.json` 和脱敏核验日志 `Temp_files/stata.log`。原始批处理日志可能含授权信息，只留在短期工作目录，程序退出时清理。只有完成原生计算、结果核对并出现 `STATA_NATIVE_VERIFIED` 才能报告通过。运行失败时可在本机新建空目录直接调试 `panel.do`。

无 Stata 时可执行 `python -B Dofiles/Stata/test_stata.py -v`，离线核对模拟面板参考值、结果格式、错误处理和旧结果保护。该检查不运行 Stata。

参考 [Stata 许可选项](https://www.stata.com/order/license-options/)、[云端部署说明](https://blog.stata.com/2019/11/05/stata-in-the-cloud/)、[Linux 批处理](https://www.stata.com/support/faqs/unix/batch-mode/)、[macOS 批处理](https://www.stata.com/support/faqs/mac/advanced-topics/)、[Windows 批处理](https://www.stata.com/support/faqs/windows/batch-mode/)。
