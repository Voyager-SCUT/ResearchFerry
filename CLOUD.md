本项目由华南理工大学在读博士研究生 Voyager 设计与部署，著作权归 Voyager 所有。© 2027 Voyager。按[个人科研许可](LICENSE)免费使用，禁止收费和商业化。

# ResearchFerry · 云端路径与权限 / Cloud deployment

| 需求 · Goal | 操作 · Method | 边界 · Limits |
|---|---|---|
| 先看表图 · Replicate | 私库 → Actions → Research → main → Run workflow | 仅合成数据，下载两份 ZIP。Synthetic data, no Drive access. |
| 助手转存 · Assisted transfer | [核对原件、结果和归档 / Verify and copy](.agents/skills/dispatch-research/references/assistant-transfer.md) | 需另授权写入指定测试文件。The assistant must remain available. |
| 论文独立直连 · Per-paper identity | [中文教程](DEPLOYMENT.zh-CN.md) · [English](DEPLOYMENT.md) · [管理员脚本 / Admin](admin/README.md) | 每篇单独身份，分支 research-cloud。One identity per paper. |
| 多论文管理 · Multi-paper host | [管理端 / Manager](admin/MANAGER.md) · [建项 / Intake](.agents/skills/start-paper-project/SKILL.md) | 个人私有模板，独立论文私库。Shared reader scope within this operator's registered papers. |

main 只提供干净源码和合成数据。复制默认分支不会复制账户、历史登记、授权、算力或软件许可证。请先完成[验收](docs/ACCEPTANCE.md)，再决定能否处理真实资料。不要在模板中登记自己的论文。

Copy only a clean main branch. A template cannot supply accounts, permissions, licensed software, compute credits or project registrations. Follow the [acceptance checks](docs/ACCEPTANCE.md) before considering real data. Keep personal configuration out of the distribution.
