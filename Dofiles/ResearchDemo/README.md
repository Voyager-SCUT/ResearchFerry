本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。全部通用源码免费供个人非商业科研使用，禁止收费及任何商业化行为。

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited.

# ResearchDemo 家庭储蓄模拟

本例用 20 户家庭、每户 6 个养老金情景演示两期模型。默认贴现因子从 0.96 调至 0.98，总回报因子为 1.03。两次求解使用相同的 120 个家庭与情景组合。所有输入均为模拟值，不代表真实家庭的政策反应。

## 运行

在 Ubuntu 24.04 安装 Python 3.12、GNU Octave、octave-optim、octave-statistics、fonts-arphic-uming、fonts-liberation 和 poppler-utils。建议使用独立虚拟环境。

1. 在模板仓库根目录执行 `python -m pip install -r Dofiles/ResearchDemo/requirements.txt`。
2. 执行 `bash Dofiles/ResearchDemo/run.sh "$PWD/demo-output"`。目标须为绝对路径，目录须为空或尚未创建。程序在临时目录运算，全部核验通过后才交付结果。
3. 如需改变模拟参数，在命令末尾追加参数文件绝对路径。只接受不超过 4 KiB 的 UTF-8 JSON，且仅含正数 `baseline`、`beta` 和 `gross_return`。为保证内点解，要求较小的贴现因子乘以总回报因子再乘 82 大于 36。示例目录中的 `parameters.json` 可作参考，原文件会随结果包交付，请勿夹带私密信息。

在解压后的六目录结果包根目录，依赖路径为 `Dofiles/requirements.txt`。执行 `python Dofiles/validate_download.py .` 核验原包，或执行 `bash Dofiles/run.sh "$PWD/new-output"` 从包内参数重新求解。复算请选择新的输出路径。

## 核验与边界

- 对效用 log(Y − s) + β log(Rs + P)，内点储蓄为 (βY − P/R)/(1 + β)。Octave 求解并与 SciPy、SymPy 交叉验证，同时检查两期预算约束、OLS 和家庭固定效应斜率。这里的回归用于核验解析解。
- `Tables/results.xlsx` 含两组模拟、逐行配对和中英文表。两幅图各有中文黑白、英文彩色、矢量 PDF 与 600 DPI PNG。Matplotlib 预览尚未按《Matlab图表规范V1.md》原文验收，未运行原生 MATLAB 或 Stata。DTA 仅通过 pandas 往返核对，包内另附可选 Stata 脚本。
- 可在结果包副本中执行 `python Dofiles/redraw.py` 仅重绘图。更改产物会使原清单失效。完整运行会在单独目录重建表图、比对数值和 PNG，按允许清单整理六个目录，复核 `Tables/SHA256SUMS`、Excel、PDF 与 PNG。
- 本模块不访问云盘或其他仓库，不读取论文目录和真实数据。云端工作流可将输出目录打包为 Actions 工件，并用 `verify_transfer.py` 对照提交、输入和工件的 SHA-256 摘要核验 ZIP。
