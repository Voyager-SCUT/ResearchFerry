import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import replay


def zipped(files):
    blob = io.BytesIO()
    with zipfile.ZipFile(blob, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return blob.getvalue()


def bundle(files):
    lines = [f"{replay.sha(raw)}  {name}" for name, raw in files.items()]
    return zipped({**files, replay.MANIFEST: "\n".join(lines)})


def fixture(run="1", slope=0.25, source="d"):
    fit = dict(n=30, groups=5, ols=slope, intercept=4.3, fe=-0.42)
    spec = dict(format="xlsx", sha256=source*64)
    table = dict(rows=30, columns=4, numeric=4, missing=0)
    info = dict(request_id="private-request", commit="a"*40, run_id=run, mode="regress")
    m = dict(**info, files=[spec], tables=[table], fit=fit, match=None)
    rows = [["scope", "metric", "label_zh", "value"]]
    for scope, items in [("model",fit), ("input_1",{**spec,**table}), ("run",info)]:
        rows.extend([scope,k,"test",str(v)] for k,v in items.items())
    xml = "".join("<row>"+"".join("<c><v>"+v+"</v></c>" for v in row)+"</row>" for row in rows)
    files = {"Tables/metrics.json": json.dumps(m).encode(),
             "Tables/results.csv": "\n".join(",".join(row) for row in rows).encode(),
             "Tables/results.xlsx": zipped({"xl/workbook.xml": "<workbook/>",
                                            "xl/worksheets/sheet1.xml": f"<worksheet><sheetData>{xml}</sheetData></worksheet>"})}
    request = dict(mode="regress", request_id=info["request_id"], previous_zip="a"*64,
                   files=[dict(spec, path="Raw_data/fixture.xlsx")],
                   regression=dict(entity="i",time="t",x="pension",y="saving"))
    return files, request


class ReplayTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.a = self.write("private-a.zip", bundle(fixture()[0]))
        self.b = self.write("private-b.zip", bundle(fixture("2")[0]))

    def write(self, name, raw):
        path = self.root / name
        path.write_bytes(raw)
        return str(path)

    def cli(self, *args, status=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(replay.main(args),status)
        self.assertNotIn("private-",out.getvalue())
        return json.loads(out.getvalue())

    def test_analytic(self):
        estimates = self.cli("demo")["estimates"]
        self.assertAlmostEqual(estimates["saving_change"],0.62383294)
        self.assertLess(self.cli("demo","--beta","0.97")["estimates"]["saving_after"],estimates["saving_after"])
        self.cli("demo","--gross-return","nan",status=1)
        self.cli("demo","--beta","0.1",status=1)

    def test_new_run_not_proof_of_reexecution(self):
        r = self.cli("compare",self.a,self.b)
        self.assertTrue(r["numerical_match"] and r["different_run_ids"])
        self.assertFalse(r["rerun_performed"] or r["spec_checked"] or r["same_archive"])
        self.assertTrue(self.cli("compare",self.a,self.a)["same_archive"])
        self.cli("inspect",self.a,"--sha256","0"*64,status=1)
        digest = replay.sha(Path(self.a).read_bytes())
        self.assertTrue(self.cli("inspect",self.a,"--sha256",digest)["digest_pinned"])

    def test_same_values_different_requests(self):
        req = fixture()[1]
        one = self.write("first.json",json.dumps(req).encode())
        req["regression"]["x"] = "income"
        two = self.write("second.json",json.dumps(req).encode())
        flags = ["compare",self.a,self.b,"--before-request",one,"--after-request"]
        self.assertTrue(self.cli(*flags,one)["spec_checked"])
        self.cli(*flags,two,status=1)
        req["files"][0].pop("sha256")
        self.cli("inspect",self.b,"--request",self.write("missing.json",json.dumps(req).encode()),status=1)

    def test_tolerance_and_inputs(self):
        for trial, status in [(fixture(slope=.25+1e-11),0),(fixture(slope=.251),1),(fixture(source="f"),1)]:
            self.cli("compare",self.a,self.write("other.zip",bundle(trial[0])),status=status)

    def test_invalid_reports(self):
        files = fixture()[0]
        for bad in [b"not an archive",zipped({"STATUS.txt":"placeholder"}),zipped(files),
                    bundle(dict(files,extra=b"bad")),bundle(dict(files,**{"../x":b"bad"})),
                    bundle(dict(files,**{"Tables/results.csv":b"altered"})),
                    bundle(dict(files,**{"Tables/results.xlsx":fixture(slope=3.0)[0]["Tables/results.xlsx"]})),
                    bundle(dict(files,**{"Tables/metrics.json":b'{"mode":0,"mode":1}'}))]:
            self.cli("inspect",self.write("invalid.zip",bad),status=1)


if __name__ == "__main__":
    unittest.main()
