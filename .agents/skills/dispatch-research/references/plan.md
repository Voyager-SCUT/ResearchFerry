# 任务约定

JSON 只允许下列键。根据当次指令与可验证事实组装，不用关键词直接授权。scripts/dispatch.py 只做离线判断和生成待提交文件，网络读写由助手按当前权限执行。

| 键 | 值与约束 |
|---|---|
| task | 必填。analysis 为自定义研究，panel 为现有 describe、regress 或 compare，demo 是模板两期储蓄模拟，selftest 为完整合成自测，matlab 或 stata 是指定的原生合成自测 |
| goal | explore 默认试算，formal 正式计算，reproduce 复现 |
| data | none 无文件，synthetic 内置合成，session 当前会话已获准的输入，drive 已许可且校验过的面板，restricted 禁止或许可不明。只在会话内分析获准材料用 session。demo、selftest 和原生示例用 synthetic |
| target | auto 默认，chat 禁止云端提交，actions 要求指定云端运行。明确不写远端时不要将此解释为允许提交 |
| preview | 只读预演为 true，默认 false。无论输出 route 为何，预演到此结束 |
| writeback | 仅在用户授权更新指定项目 Latest.zip 时 true。默认 false。要求投送其他位置请单独核实交付路径，不改投到默认 ZIP |
| deployment | none 默认，direct 论文私库自有身份，managed 经单独授权的管理端。核对登记后填写 |
| count / size | 面板回传时填原始文件总数与实际总字节。超出 3 份或 128 MiB 另设计流程 |
| session_ready / native_ready | 会话资源是否足够，默认 true，原生许可和运行器均检查通过才置 true，默认 false |

例：用户只试算内置模型，使用 {"task":"demo","data":"synthetic"}。用户要正式云端验证而不写盘，使用 {"task":"selftest","goal":"formal","data":"synthetic","target":"actions"}。只预演时再加 "preview":true。

- 不能将任意 DID、IV、多变量、用户自己的 OLG 或动态模拟标记成内置 panel 或 demo。云端暂不匹配时，说明能在会话里验证的部分与缺少的接口。原生真实任务先核对其专用工作流，不能运行内置原生示例冒充。
- 目标同时要求直接会话和另一个环境复核时拆成两次规划，给同一组输入和同一口径单独出证据。没有独立云端入口时记录“仅会话”。
- 真实 Drive 面板入口一定写回。仅授权读取时，若获准将副本用于会话，可将该副本作为 session 处理。不能为复算擅自扩大权限。
- 不让用户填写字段。缺少足以改变结果、权限或影响现有资料的关键信息且从已获准来源无法确定时，再提出最少的问题。
