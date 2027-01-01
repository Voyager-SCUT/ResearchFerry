"""Two synthetic paper registrations and a simulated Drive. No external I/O.

The selftest workflow selects --docker to compute the real panel fits with the
already-built image. The local standard-library suite uses reference estimates.
"""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zipfile

import audit_managed as audit
import managed
import project_io as io_job


ROOT = Path(__file__).resolve().parent
DOCKER = False
PIN = "d" * 40
VERSION = "c" * 40
PAPERS = ("21", "22")


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False) + "\n", encoding="utf-8")


def ids(prefix):
    return {key: prefix + "_" + key for key in managed.ID_FIELDS}


def reference_worker(src, dst):
    # This fixture simulates only the estimator. Never execute the registered source locally.
    assert json.loads((src / "selection.json").read_bytes())["mode"] == "compare"
    metrics = dict(match=True, tables=[dict(rows=120, columns=4, numeric=4, missing=0)] * 3,
                   fit=dict(n=120, groups=30, ols=9775 / 30688, fe=-1081 / 2880,
                            intercept=3011479 / 230160))
    write(dst / "metrics.json", metrics)


class MemoryDrive:
    """Emulate exactly the metadata, media and update calls used for the two papers."""

    def __init__(self):
        self.meta, self.media, self.updates = {}, {}, []

    def add(self, fid, name, parent=None, raw=None, writable=False):
        self.meta[fid] = dict(id=fid, name=name, parents=[parent] if parent else [], trashed=False,
                              capabilities=dict(canEdit=writable, canAddChildren=False, canDownload=True),
                              mimeType=io_job.FOLDER)
        if raw is not None:
            self.store(fid, raw)

    def store(self, fid, raw):
        self.media[fid] = raw
        m = self.meta[fid]
        m.update(version=str(int(m.get("version", 0)) + 1), size=str(len(raw)),
                 sha256Checksum=io_job.digest(raw),
                 mimeType="application/zip" if m["name"].endswith(".zip") else "application/octet-stream")

    def request(self, url, token, payload=None, mime=None, method=None, limit=65536):
        assert token in ("read", "write")
        loc = urlsplit(url)
        args = parse_qs(loc.query)
        fid = loc.path.split("/")[-1]
        if method == "PATCH":
            assert token == "write" and mime == "application/zip" and payload
            assert self.meta[fid]["capabilities"]["canEdit"]
            self.updates.append(fid)
            self.store(fid, payload)
        if "q" in args:
            parent, name = re.fullmatch(
                "'([^']+)' in parents and name = '([^']+)' and trashed = false", args["q"][0]).groups()
            files = [m for m in self.meta.values() if m["parents"] == [parent] and m["name"] == name]
            return json.dumps({"files": files}).encode()
        if args.get("alt") == ["media"]:
            assert len(self.media[fid]) <= limit
            return self.media[fid]
        return json.dumps(self.meta[fid]).encode()


class ManagedPapers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads((ROOT / "demo.json").read_bytes())
        cls.worker = (ROOT / "project_analysis.py").read_bytes()
        names = [Path(spec["path"]).name for spec in cls.fixture["files"]]
        if DOCKER:
            with tempfile.TemporaryDirectory(dir=os.getenv("RUNNER_TEMP")) as folder:
                path = Path(folder).resolve()
                io_job.container(None, path, demo=True)
                cls.samples = {name: (path / name).read_bytes() for name in names}
        else:
            cls.samples = {name: ("local fixture " + name).encode() for name in names}

    def mock(self, *args, **kwargs):
        p = patch.object(*args, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.here = Path(tmp.name).resolve()
        self.drive = MemoryDrive()
        self.host = dict(owner="Example", owner_id="9", repo="PaperHost", repo_id="10",
                         provider="projects/12/locations/global/workloadIdentityPools/paper-10/providers/github-10",
                         service_account="paper-10@example-project.iam.gserviceaccount.com", **ids("host"))
        write(self.here / "drive.json", self.host)
        write(self.here / "project_request.json", self.fixture)
        for rid in PAPERS:
            self.register(rid)
        self.bind(PAPERS[0])
        self.mock(io_job, "HERE", self.here)
        for mod in (io_job, audit):
            self.mock(mod, "token_for", side_effect=self.token)
            self.mock(mod, "request", side_effect=self.drive.request)
        if not DOCKER:
            self.mock(io_job, "container", side_effect=reference_worker)
        # Never emit markers in test logs that could be mistaken for evidence of a live write.
        capture = redirect_stdout(io.StringIO())
        self.addCleanup(capture.__exit__, None, None, None)
        self.log = capture.__enter__()

    def token(self, cfg, write):
        self.assertEqual(cfg["repo_id"], self.host["repo_id"])
        self.assertEqual(cfg["service_account"], self.host["service_account"])
        self.assertEqual(cfg["project_folder"], self.selected["project_folder"])
        return "write" if write else "read"

    def register(self, rid):
        d = self.here / "papers" / rid
        rec = dict(title="Paper " + rid, repo="Paper" + rid, repo_id=rid, **ids("paper" + rid))
        write(d / "project.json", rec)
        self.drive.add(rec["project_folder"], rec["title"])
        self.drive.add(rec["results_folder"], "Results", rec["project_folder"])
        self.drive.add(rec["input_folder"], "Raw_data", rec["project_folder"])
        placeholder = ("Initial " + rid).encode()
        self.drive.add(rec["latest_file"], "Latest.zip", rec["results_folder"], placeholder, True)
        req = json.loads((ROOT / "demo.json").read_bytes())
        req.update(request_id="init-" + rid, previous_zip=io_job.digest(placeholder))
        for spec in req["files"]:
            name = Path(spec["path"]).name
            raw = self.samples[name]
            spec.update(id="sample_" + rid + "_" + spec["format"], sha256=io_job.digest(raw))
            self.drive.add(spec["id"], name, rec["input_folder"], raw)
        write(d / "project_request.json", req)
        (d / "project_analysis.py").write_bytes(self.worker)

    def bind(self, rid):
        d = self.here / "papers" / rid
        self.selected = json.loads((d / "project.json").read_bytes())
        self.req = json.loads((d / "project_request.json").read_bytes())
        job = dict(repo_id=rid, repo_commit=PIN, request_id=self.req["request_id"])
        for key, name in managed.FILES.items():
            job[key] = io_job.digest((d / name).read_bytes())
        write(self.here / "manager_run.json", job)

    def submit(self, rid):
        self.bind(rid)
        path = self.here / ("staged_" + rid)
        path.mkdir()
        managed.select(self.here, path)
        self.assertEqual((path / "project_analysis.py").read_bytes(), self.worker)
        with patch.dict(os.environ, GITHUB_SHA=VERSION, GITHUB_RUN_ID=rid), \
                patch.object(sys, "argv", ["project_io.py", "managed"]):
            io_job.main()

    def archive(self, rid):
        raw = self.drive.media[self.selected["latest_file"]]
        archive_id = "archive_" + rid
        self.drive.add(archive_id, self.selected["repo"] + "-Run-" + rid + ".zip",
                       self.selected["results_folder"], raw)
        proof = dict(request_id=self.req["request_id"], commit=VERSION, run_id=rid,
                     archive_id=archive_id, sha256=io_job.digest(raw))
        write(self.here / "manager_audit.json", proof)
        return proof

    def test_two_papers_publish_and_read_only_audit(self):
        for rid in PAPERS:
            self.submit(rid)
            self.archive(rid)
            with zipfile.ZipFile(io.BytesIO(self.drive.media[self.selected["latest_file"]])) as z:
                self.assertEqual(len(z.namelist()), 4)
                m = json.loads(z.read("Tables/metrics.json"))
                self.assertEqual((m["run_id"], m["request_id"], m["commit"]), (rid, "init-" + rid, VERSION))
                self.assertEqual((m["fit"]["groups"], m["fit"]["n"]), (30, 120))
            audit.main(self.here)
        self.assertEqual(self.drive.updates, [ids("paper" + rid)["latest_file"] for rid in PAPERS])
        self.assertEqual(self.log.getvalue().count("SYNTHETIC_ESTIMATES_VERIFIED"), 2)

    def test_audit_rejects_altered_or_misbound_archive(self):
        self.submit("21")
        proof = self.archive("21")
        p = self.here / "manager_audit.json"
        for field, value in [("request_id", "init-22"), ("commit", "a" * 40), ("run_id", "22"),
                             ("archive_id", self.selected["latest_file"])]:
            write(p, {**proof, field: value})
            with self.assertRaises(ValueError):
                audit.main(self.here)
        write(p, proof)
        self.drive.store(proof["archive_id"], b"replaced")
        with self.assertRaises(ValueError):
            audit.main(self.here)
        self.assertEqual(len(self.drive.updates), 1)

    def test_reserves_host_paper_independent_and_retired_ids(self):
        rec = json.loads((self.here / "papers/22/project.json").read_bytes())
        for field, value in [("repo", self.host["repo"]), ("title", self.selected["title"]),
                             ("project_folder", self.host["project_folder"]),
                             ("latest_file", self.selected["latest_file"])]:
            write(self.here / "papers/22/project.json", {**rec, field: value})
            with self.assertRaises(ValueError):
                managed.load_job(self.here)
        write(self.here / "papers/22/project.json", rec)
        ext = self.here / "independent/42/project.json"
        write(ext, dict(repo_id="42", parameter_file=rec["latest_file"], **ids("external")))
        with self.assertRaises(ValueError):
            managed.load_job(self.here)
        write(ext, dict(repo_id="42", parameter_file="independent_parameters", **ids("external")))
        managed.load_job(self.here)
        for repos, fids in [(["21"], []), ([], [self.req["files"][0]["id"]]), (["bad"], [])]:
            write(self.here / "manager_retired.json", dict(repo_ids=repos, drive_ids=fids))
            with self.assertRaises(ValueError):
                managed.load_job(self.here)

    def test_misbound_id_and_tampered_worker(self):
        write(self.here / "papers/21/project_request.json", dict(self.req, request_id="init-22"))
        self.bind("21")
        with self.assertRaises(ValueError):
            managed.load_job(self.here)
        self.register("21")
        self.bind("21")
        worker = self.here / "papers/21/project_analysis.py"
        worker.write_bytes(worker.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            managed.load_job(self.here)

    def test_initial_registration_and_request_only_update(self):
        manager = "Dofiles/manager_run.json"
        folder = "Dofiles/papers/21/"
        managed.check_changes(self.here, [manager] + [folder + name for name in managed.FILES.values()])
        _, req, _, _ = managed.load_job(self.here)
        self.assertEqual(req["request_id"], "init-21")
        write(self.here / "papers/21/project_request.json", dict(req, request_id="run-21-second"))
        self.bind("21")
        managed.check_changes(self.here, [manager, folder + "project_request.json"])
        _, req, _, _ = managed.load_job(self.here)
        self.assertEqual(req["request_id"], "run-21-second")

    def test_refuses_unrelated_changes(self):
        expected = ["Dofiles/manager_run.json", "Dofiles/papers/21/project_request.json"]
        managed.check_changes(self.here, expected)
        for paths in [expected[1:], expected + ["Dofiles/papers/22/project_analysis.py"],
                      expected + ["Dofiles/drive.json"], expected + ["unrelated"]]:
            with self.assertRaises(ValueError):
                managed.check_changes(self.here, paths)

    def test_changed_inputs_and_old_output_prevent_upload(self):
        cfg, req, _, _ = managed.load_job(self.here)
        folder = self.here / "input"
        folder.mkdir()
        previous, versions = io_job.download(cfg, req, io_job.validate_request(req), folder)
        a = self.drive.meta[req["files"][0]["id"]]
        a["version"] = "2"
        with self.assertRaises(ValueError):
            io_job.publish(cfg, req, previous, versions, b"test")
        a["version"] = "1"
        self.drive.store(self.selected["latest_file"], b"other result")
        with self.assertRaises(ValueError):
            io_job.publish(cfg, req, previous, versions, b"test")
        self.assertEqual(self.drive.updates, [])


if __name__ == "__main__":
    if "--docker" in sys.argv:
        sys.argv.remove("--docker")
        DOCKER = True
    result = unittest.main(exit=False).result
    if not result.wasSuccessful():
        sys.exit(1)
    print("MANAGED_OFFLINE_TEST_OK", "papers=2", "drive=simulated",
          "worker=docker" if DOCKER else "worker=reference", "count=" + str(result.testsRun))

