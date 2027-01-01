"""离线测试。运行 python -B -m unittest discover -s admin -p test_create_project.py。"""
from contextlib import redirect_stdout
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ADMIN = Path(__file__).resolve().parent
IMPORT_PATH = [str(ADMIN), str(ADMIN.parent / "Dofiles"), *sys.path]
with patch.object(sys, "path", IMPORT_PATH):
    import create_project as project
    import project_report as report


class ProjectTests(unittest.TestCase):
    def test_chinese_title(self):
        title = "家庭养老与储蓄"
        expected = "paper-" + sha256(title.encode()).hexdigest()[:12]
        self.assertEqual(project.project_name("　" + title + " "), (title, expected))
        self.assertNotEqual(project.project_name(title + "续篇")[1], expected)
        self.assertEqual(project.project_name("Ｐａｎｅｌ２０２７"), ("Panel2027", "Panel2027"))

    def test_invalid_or_reserved_name(self):
        for title in ("", "　 ", ".", "..", "a/b", "a\\b", "论文／资料", "a\nb", "a\x00b",
                      "文" * 127, "ResearchFerry", "ADMIN", "ｓｅｔｔｉｎｇｓ",
                      "ResearchDemo", "ｒｅｓｅａｒｃｈｄｅｍｏ"):
            with self.subTest(title=title), self.assertRaises(RuntimeError):
                project.project_name(title)

    def test_default_cli_only_previews(self):
        # 执行真正的命令行参数解析，验证未指定 --apply 时不读凭据、不建目录、不联网。
        script = str(ADMIN / "create_project.py")
        output = StringIO()
        with (patch.object(sys, "path", IMPORT_PATH),
              patch.object(sys, "argv", [script, "养老改革"]),
              patch.object(os, "umask"),
              patch.object(Path, "read_text", side_effect=AssertionError("read config")) as read,
              patch.object(Path, "mkdir", side_effect=AssertionError("mkdir")) as mkdir,
              patch.object(subprocess, "run", side_effect=AssertionError("subprocess")) as cli,
              patch.object(socket.socket, "connect", side_effect=AssertionError("network")) as connect,
              redirect_stdout(output)):
            runpy.run_path(script, run_name="__main__")
        for action in (read, mkdir, cli, connect):
            action.assert_not_called()
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["changes"], 0)
        self.assertEqual(plan["title"], "养老改革")
        self.assertEqual(plan["private_repo"], project.project_name("养老改革")[1])
        self.assertEqual(plan["branch"], "research-cloud")
        self.assertEqual(plan["inputs"], "synthetic only")
        self.assertEqual(plan["folders"], ['Literature', 'Manuscript', 'Appendix', 'Raw_data', 'Working_data', 'Dofiles', 'Figures', 'Tables', 'Results', 'Submission', 'Revision', 'Temp_files'])

    def test_repository_guards(self):
        repo = dict(full_name="owner/Study", private=True, owner={"id": 1234},
                    fork=False, archived=False)
        project.check_repo(repo, "owner", "1234", "Study")
        for wrong in (dict(private=False), dict(full_name="other/Study"), dict(owner={"id": 4321}),
                      dict(fork=True), dict(archived=True)):
            with self.subTest(wrong=wrong), self.assertRaises(RuntimeError):
                project.check_repo({**repo, **wrong}, "owner", "1234", "Study")


class OutputTests(unittest.TestCase):
    commit = "a" * 40
    run_id = 987654
    metric = "Tables/metrics.json"
    manifest = "Tables/SHA256SUMS"
    csv_file = "Tables/results.csv"
    xlsx_file = "Tables/results.xlsx"

    def setUp(self):
        self.enterContext(patch.object(sys, "path", IMPORT_PATH.copy()))
        self.inputs = {"demo." + ext: ("synthetic " + ext).encode() for ext in ("xlsx", "dta", "mat")}
        self.ids = {name: "input_id_" + str(i + 10) for i, name in enumerate(self.inputs)}
        self.req = project.request_for("12345", self.ids, self.inputs)
        metrics = dict(tables=[dict(rows=120, columns=4, numeric=4, missing=0) for _ in range(3)],
                       fit=dict(n=120, groups=30, ols=0.3185284150156413, fe=-0.3753472222222222,
                                intercept=13.084284845324992), match=True)
        self.raw = report.pack(self.req, metrics, self.commit, self.run_id)
        with ZipFile(BytesIO(self.raw)) as archive:
            self.files = {name: archive.read(name) for name in archive.namelist()}

    def validate(self, payload):
        project.check_output(payload, self.commit, self.run_id, self.req)

    def rebuild(self, changes):
        # 重新生成清单，确保拒绝原因是内容有误，而非篡改造成的旧摘要。
        files = {**self.files, **changes}
        files[self.manifest] = "".join(
            f"{sha256(raw).hexdigest()}  {path}\n" for path, raw in files.items()
            if path != self.manifest).encode()
        return report.archive(files)

    def modified_report(self, change):
        # 三份输出保持内部一致，单独检验版本、输入和已知基准值。
        public = json.loads(self.files[self.metric])
        change(public)
        rows = report.rows_for(public)
        buf = StringIO(newline="")
        csv.writer(buf).writerows(rows)
        return {self.metric: (json.dumps(public, indent=2) + "\n").encode(),
                self.csv_file: buf.getvalue().encode("utf-8-sig"),
                self.xlsx_file: report.workbook(rows)}

    def test_request_pins_and_valid_report(self):
        self.assertEqual(self.req["previous_zip"], sha256(project.placeholder()).hexdigest())
        self.assertEqual(self.req["request_id"], "init-12345")
        self.assertEqual(self.req["mode"], "compare")
        self.assertEqual({f["path"] for f in self.req["files"]}, {"Raw_data/" + k for k in self.inputs})
        for f in self.req["files"]:
            name = Path(f["path"]).name
            self.assertEqual(f["id"], self.ids[name])
            self.assertEqual(f["sha256"], sha256(self.inputs[name]).hexdigest())
        self.validate(self.raw)
        self.validate(self.rebuild(self.modified_report(lambda d: None)))

    def test_wrong_run_or_selection(self):
        for case, change in {
            "commit": lambda d: d.update(commit="b" * 40),
            "run": lambda d: d.update(run_id=str(self.run_id + 1)),
            "request": lambda d: d.update(request_id="other"),
            "format": lambda d: d["files"][0].update(format="mat"),
            "input": lambda d: d["files"][1].update(sha256="0" * 64),
            "order": lambda d: d["files"].reverse(),
            "match": lambda d: d.update(match=False),
            "mode": lambda d: d.update(mode="regress"),
            "rows": lambda d: d["tables"][2].update(rows=121),
            "missing": lambda d: d["tables"][0].update(missing=1),
        }.items():
            raw = self.rebuild(self.modified_report(change))
            with self.subTest(case=case), self.assertRaises(RuntimeError):
                self.validate(raw)

    def test_wrong_reference_estimates(self):
        for key, value in dict(n=119, groups=31, ols=0.31, fe=0.375, intercept=13.1).items():
            files = self.modified_report(lambda d: d["fit"].update({key: value}))
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.validate(self.rebuild(files))

    def test_stale_or_incomplete_manifest(self):
        lines = self.files[self.manifest].splitlines(keepends=True)
        for changes in ({self.csv_file: self.files[self.csv_file] + b"changed"},
                        {self.manifest: b"".join(lines[:-1])},
                        {self.manifest: b"".join(lines + lines[:1])}):
            with self.subTest(file=next(iter(changes))), self.assertRaises(RuntimeError):
                self.validate(report.archive({**self.files, **changes}))

    def test_unexpected_payload(self):
        with self.assertRaises(RuntimeError):
            self.validate(self.rebuild({"Raw_data/unexpected.txt": b"synthetic"}))
        with self.assertRaises(RuntimeError):
            self.validate(project.placeholder())

    def test_identical_workbook_with_different_compression(self):
        # XLSX 压缩率可能随 zlib 版本变化，解压后内容一致时应通过。
        buf = BytesIO()
        with ZipFile(BytesIO(self.files[self.xlsx_file])) as src, ZipFile(buf, "w") as dst:
            for name in sorted(src.namelist()):
                dst.writestr(name, src.read(name))
        self.assertNotEqual(buf.getvalue(), self.files[self.xlsx_file])
        self.validate(self.rebuild({self.xlsx_file: buf.getvalue()}))

    def test_stale_csv_or_excel_even_with_updated_digest(self):
        other = self.modified_report(lambda d: d["fit"].update(ols=0.25))
        for name in (self.csv_file, self.xlsx_file):
            with self.subTest(file=name), self.assertRaises(RuntimeError):
                self.validate(self.rebuild({name: other[name]}))


if __name__ == "__main__":
    unittest.main()
