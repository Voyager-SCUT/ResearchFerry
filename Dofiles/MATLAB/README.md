本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。全部通用源码免费供个人非商业科研使用，禁止收费及任何商业化行为。

ResearchFerry was designed and deployed by Voyager, a doctoral student at South China University of Technology. Copyright © 2027 Voyager. All general-purpose source code is free for personal, noncommercial research only. Charging fees and commercial use are prohibited.

# MATLAB 和 GNU Octave 面板验算

在仓库根目录执行 `addpath('Dofiles/MATLAB'); panel_check('Results/MATLAB-001','MATLAB')`。每次使用新目录，结果写入其中的 results.csv。使用 Octave 时将第二个参数改为 `'Octave'`。函数会核对实际解释器、系数和写盘结果。仅使用基础矩阵运算，无需额外工具箱。

模拟 30 户、每户 4 期。混合 OLS 含截距，固定效应回归使用 30 个家庭虚拟变量且不另加截距。两者均不含时期效应。斜率参考值分别为 9775/30688 和 −1081/2880。对应 Stata 的 regress 和 xtreg, fe。样本仅用于验证程序。

## 云端执行

- 日常选择 **Actions → Research**，在 simulation 中用 Octave 验算本文件，后续继续原有数值模拟、制图与验收。
- **Native MATLAB** 仅限私库所有者手动运行。在具备 MATLAB 批处理授权时，将授权令牌安全存入该仓库的 `MLM_LICENSE_TOKEN` Actions secret，再选择 hosted。另一种方式是在已授权专用主机安装 MATLAB、给运行器添加 matlab 标签，设置仓库变量 `MATLAB_ENABLED=true`，选择 self-hosted。
- 原生工作流独立保存核验后的表格，不访问云盘。未配置授权时不会自动执行。复刻代码不会复制许可证或运行器。禁止将令牌、许可证和真实数据写入代码或日志。
