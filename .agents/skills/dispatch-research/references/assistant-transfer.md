# 合成结果的授权转存 / Assistant-assisted synthetic transfer

“请运行我的私人副本自测。另将已核验的合成面板和模拟结果依次转存到我指定的测试目录，分别归档并下载复核。禁止接触其他文件。”

1. 限本人已明确授权的合成测试项目。按自测规划，writeback=false。将文件转存作为独立的已授权动作。正式任务、未授权或只预演时禁止执行。不能把原生直连请求悄悄降级。
2. 获取测试输入原件，核对文件 ID、父目录、私有性和入门包 SHA256SUMS。自测只计算仓库中的相同字节，不会直接拉取云盘。校验实际参数与云端提交一致。
3. 验证成功的仓库、提交、运行号、工件 ID 和摘要。用 scripts/replay.py inspect 检查 ZIP，核对内嵌记录。不要执行下载的代码。
4. 单写者串行操作。确认原目标是指定测试目录中的唯一 Latest.zip、本人所有且未共享，重新下载核对原摘要，先归档并复核已有结果。已确认初始占位包可跳过。发现变更或无法保证独占时停止覆盖，另存经授权的新文件。连接器不提供条件写入时无法排除并发修改。
5. 更新指定原 ID，下载原件并比对字节摘要，再复制为含运行号的独立归档并再次下载复核。报告转存渠道、两份摘要、归档和未验证项。原生 drive_readback 保持 false。

Use only an explicitly authorized, private synthetic test directory. Run a no-writeback self-test plus a separate authorized copy. Verify input bytes against the shipped kit, repository, commit, run, artifact digest and ZIP metadata. Confirm one writer, ownership, parent, unique target ID and previous digest. Archive prior results and check the copy first. If exclusive access is uncertain, stop or create a separately authorized file. After updating the same ID, retrieve it and a separate run-specific archive and compare both digests. Report this as assistant transfer. Leave native Drive status unverified.
