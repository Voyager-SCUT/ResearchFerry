"""Offline transfer checks. No Drive credentials, network calls or research data."""
import base64
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import demo_transfer as d


def ids(prefix):
    return {k: prefix + "_" + k for k in d.ID_FIELDS}


def write(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.here = Path(tmp.name).resolve()
        self.base = dict(owner="Example", owner_id="7", repo="Host", repo_id="11",
                         provider="projects/12/locations/global/workloadIdentityPools/paper-11/providers/github-11",
                         service_account="paper-11@example-project.iam.gserviceaccount.com", **ids("host"))
        self.raw = b'{"baseline":0.96,"beta":0.98,"gross_return":1.03}\n'
        self.reg = dict(owner="Example", repo="Demo", title="Demo", repo_id="22",
                        mode="independent", branch="research-cloud", demo_relay=True,
                        parameter_file="parameter_file_22", **ids("demo"))
        self.run = dict(request_id="demo-check", repo_id="22", parameter_file=self.reg["parameter_file"],
                        input_sha256=d.digest(self.raw), previous_zip="a" * 64)
        self.input = dict(id=self.reg["parameter_file"], name="parameters.json", version="2",
                          mimeType="application/json", size=str(len(self.raw)),
                          sha256Checksum=d.digest(self.raw), capabilities=dict(canEdit=False, canDownload=True))
        self.latest = dict(id=self.reg["latest_file"], name="Latest.zip", version="4", parents=[],
                           mimeType="application/zip", sha256Checksum=self.run["previous_zip"],
                           capabilities=dict(canEdit=True, canDownload=True))
        self.registry = self.here / "independent/22/project.json"
        write(self.here / "drive.json", self.base)
        write(self.registry, self.reg)
        write(self.here / "demo_run.json", self.run)
        self.env = dict(RUNNER_TEMP=str(self.here), GITHUB_SHA="a" * 40,
                        INPUT_SHA=d.digest(self.raw), INPUT_VERSION="2", PREVIOUS_VERSION="4")
        self.uploads = []
        # Offline checks must never emit live Drive success markers in CI logs.
        log = patch.object(d, "print", create=True)
        log.start()
        self.addCleanup(log.stop)
        for name, fn in (("token_for", self.token), ("describe", self.describe), ("request", self.api)):
            mock = patch.object(d, name, side_effect=fn)
            mock.start()
            self.addCleanup(mock.stop)

    def token(self, base, write):
        self.assertEqual(base, self.base)
        return "rw" if write else "ro"

    def describe(self, fid, token):
        return {self.input["id"]: self.input, self.latest["id"]: self.latest}[fid]

    def api(self, url, token, body=None, mime=None, method=None, limit=None):
        if body is not None:
            self.assertEqual((method, mime, token), ("PATCH", "application/zip", "rw"))
            self.assertIn("/files/" + self.latest["id"] + "?uploadType=media", url)
            self.uploads.append(body)
            self.latest.update(sha256Checksum=d.digest(body), version="5")
            return json.dumps(self.latest).encode()
        if url == d.API + self.input["id"] + "?alt=media":
            return self.raw
        self.assertEqual(url, d.API + self.latest["id"] + "?alt=media")
        return self.uploads[-1]

    def archive(self, extra=False):
        # Analytic data exercise the real ZIP verifier, independently of the Octave job.
        files = {name: b"fixture" for name in d.release_files() if name != "Tables/SHA256SUMS"}
        if extra:
            files["Raw_data/unrelated.txt"] = b"not permitted"
        files["Temp_files/version.txt"] = self.env["GITHUB_SHA"].encode()
        files["Raw_data/parameters.json"] = self.raw
        book = io.BytesIO()
        with ZipFile(book, "w") as z:
            z.writestr("xl/workbook.xml", "<workbook/>")
        files["Tables/results.xlsx"] = book.getvalue()
        samples = []
        for beta, sub in ((0.96, "baseline/"), (0.98, "")):
            rows, saving = [], []
            for i in range(1, 21):
                for t in range(1, 7):
                    y, p = 80 + 2 * i, 5 * t + (i * t) % 7
                    s = (beta * y - p / 1.03) / (1 + beta)
                    rows.append(f"{i},{t},{y},{p},{s},{y-s},{1.03*s+p}\n")
                    saving.append(s)
            samples.append(saving)
            files[f"Working_data/{sub}octave_rows.csv"] = "".join(rows).encode()
        files["Working_data/matched.csv"] = ("delta_saving\n" + "".join(
            f"{b-a}\n" for a, b in zip(*samples))).encode()
        files["Tables/SHA256SUMS"] = "".join(f"{d.digest(v)}  {k}\n" for k, v in files.items()).encode()
        archive = self.here / "release.zip"
        with ZipFile(archive, "w") as z:
            for name, raw in files.items():
                z.writestr(name, raw)
        self.env["RELEASE_SHA"] = "sha256:" + d.digest(archive.read_bytes())

    def test_two_file_transfer(self):
        args = d.job(self.here)
        out = d.pull(*args)
        self.assertEqual((out["version"], out["input_version"]), ("4", "2"))
        d.stage(dict(self.env, DIRECT_SNAPSHOT=out["snapshot"], DIRECT_DIGEST=out["digest"]))
        self.assertEqual((self.here / "parameters.json").read_bytes(), self.raw)
        self.archive()
        d.push(*args, self.env)
        self.assertEqual(self.uploads, [(self.here / "release.zip").read_bytes()])

    def test_registration_required(self):
        for bad in ({"demo_relay": False}, {"demo_relay": "true"}, {"parameter_file": "another_1234"},
                    {"owner": "Other"}, {"latest_file": self.base["latest_file"]}):
            write(self.registry, {**self.reg, **bad})
            with self.assertRaises(ValueError):
                d.job(self.here)
        write(self.registry, {k: v for k, v in self.reg.items() if k != "demo_relay"})
        with self.assertRaises(ValueError):
            d.job(self.here)

    def test_private_denylist_applies_to_host_and_all_transfer_routes(self):
        record = self.here / "manager_retired.json"
        for repos, items in [(["11"], []), (["22"], []), ([], [self.input["id"]]),
                             ([], [self.base["results_folder"]]), ([], [self.reg["latest_file"]])]:
            write(record, dict(repo_ids=repos, drive_ids=items))
            with self.assertRaisesRegex(ValueError, "Retired|reserved|invalid"):
                d.job(self.here)
        paper = dict(title="Paper", repo="Paper", repo_id="33", **ids("paper"))
        write(self.here / "papers/33/project.json", paper)
        write(record, dict(repo_ids=["33"], drive_ids=[]))
        with self.assertRaises(ValueError):
            d.job(self.here)
        write(record, dict(repo_ids=[], drive_ids=[]))
        self.assertTrue(d.job(self.here)[-1])

    def test_same_id_cannot_be_managed_and_independent(self):
        paper = dict(title="Paper", repo="Paper", repo_id="22", **ids("paper"))
        write(self.here / "papers/22/project.json", paper)
        write(self.here / "demo_run.json", dict(self.run, repo_id=self.base["repo_id"],
                                               parameter_file="host_parameter_11"))
        with self.assertRaises(ValueError):
            d.job(self.here)

    def test_host_and_managed_paper_require_real_parent(self):
        paper = dict(title="Paper", repo="Paper", repo_id="33", **ids("paper"))
        write(self.here / "papers/33/project.json", paper)
        for expected in (self.base, paper):
            write(self.here / "demo_run.json", dict(self.run, repo_id=expected["repo_id"],
                                                   parameter_file="paper_param_33"))
            _, cfg, run, limited = d.job(self.here)
            self.assertFalse(limited)
            self.assertEqual(cfg, expected)
            meta = dict(self.input, id=run["parameter_file"], parents=[cfg["input_folder"]])
            with patch.object(d, "check_root") as check, patch.object(d, "resolve_path", return_value=meta) as path:
                d.source(cfg, run, limited, "ro")
                check.assert_called_once_with(cfg, "ro")
                path.assert_called_once_with(cfg, "Raw_data/parameters.json", "ro")
                meta.pop("parents")
                with self.assertRaises(ValueError):
                    d.source(cfg, run, limited, "ro")

    def test_reject_changed_versions_permissions_and_parent(self):
        self.archive()
        args = d.job(self.here)
        for obj, key, bad in ((self.input, "version", "3"), (self.latest, "version", "5"),
                              (self.input, "sha256Checksum", "b" * 64), (self.latest, "parents", ["wrong"]),
                              (self.latest["capabilities"], "canEdit", False),
                              (self.input["capabilities"], "canEdit", True),
                              (self.env, "RELEASE_SHA", "0" * 64)):
            with patch.dict(obj, {key: bad}), self.assertRaises(ValueError):
                d.push(*args, self.env)
        self.assertEqual(self.uploads, [])

    def test_reject_other_files_even_when_manifest_passes(self):
        self.archive(extra=True)
        with self.assertRaises(ValueError):
            d.push(*d.job(self.here), self.env)
        self.assertEqual(self.uploads, [])

    def test_reject_invalid_parameters_and_credentials(self):
        for raw in (b'{"baseline":1,"beta":true,"gross_return":1}', self.raw.replace(b"0.96", b"0.001"),
                    self.raw.replace(b"0.96", b'1,"baseline":1'), self.raw.replace(b"0.96", b"NaN")):
            with self.assertRaises(ValueError):
                d.parameters(raw, d.digest(raw))
        with self.assertRaises(ValueError):
            d.stage(dict(self.env, ACTIONS_ID_TOKEN_REQUEST_TOKEN="unexpected",
                         DIRECT_SNAPSHOT=base64.b64encode(self.raw), DIRECT_DIGEST=d.digest(self.raw)))

    def test_reject_mismatched_readback(self):
        self.archive()
        def corrupt(url, token, *args, **kwargs):
            if url == d.API + self.latest["id"] + "?alt=media":
                return b"incorrect"
            return self.api(url, token, *args, **kwargs)
        with patch.object(d, "request", side_effect=corrupt), self.assertRaisesRegex(ValueError, "readback"):
            d.push(*d.job(self.here), self.env)
        self.assertEqual(len(self.uploads), 1)


if __name__ == "__main__":
    unittest.main()
