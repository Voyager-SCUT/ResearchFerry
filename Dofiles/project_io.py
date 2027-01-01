"""Resolve project inputs on the host, parse offline and publish aggregates only."""
from pathlib import Path
from urllib.parse import urlencode
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

from drive_direct import API, DRIVE_ID, request, require, token_for
from drive_bridge import load_json
from project_report import pack

HERE = Path(__file__).resolve().parent
FOLDER = "application/vnd.google-apps.folder"
MAX_TOTAL = 128 * 1024**2
MAX_OUTPUT = 16 * 1024**2
SHA256 = r"[0-9a-f]{64}"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def describe(fid, token):
    require(re.fullmatch(DRIVE_ID, fid), "Invalid Drive ID")
    fields = ("id,name,mimeType,parents,trashed,capabilities(canEdit,canDownload,canAddChildren),"
              "size,version,sha256Checksum")
    meta = json.loads(request(API + fid + "?fields=" + fields, token))
    require(meta["id"] == fid and meta["trashed"] is False, "Unexpected or trashed item")
    return meta


def readonly_folder(meta):
    caps = meta["capabilities"]
    require(meta["mimeType"] == FOLDER and caps["canEdit"] is False
            and caps.get("canAddChildren", False) is False, "Expected read-only folder")


def check_root(cfg, token):
    root = describe(cfg["project_folder"], token)
    readonly_folder(root)
    for key, name in (("input_folder", "Raw_data"), ("results_folder", "Results")):
        child = describe(cfg[key], token)
        readonly_folder(child)
        require(child["parents"] == [root["id"]], "Folder moved outside project")
        require(child["name"] == name, "Project folder was renamed")


def path_parts(path):
    require(isinstance(path, str) and "\\" not in path, "Invalid path")
    parts = path.split("/")
    require(2 <= len(parts) <= 32 and parts[0] == "Raw_data" and all(
        p not in ("", ".", "..") and len(p) <= 255 and p.isprintable() for p in parts),
        "Use a relative path below Raw_data")
    return parts[1:]


def resolve_path(cfg, path, token):
    """Walk exactly one project-relative path below the configured input folder."""
    parent = cfg["input_folder"]
    parts = path_parts(path)
    for i, part in enumerate(parts):
        literal = part.replace("\\", "\\\\").replace("'", "\\'")
        query = urlencode({"q": f"'{parent}' in parents and name = '{literal}' and trashed = false",
                           "fields": "incompleteSearch,nextPageToken,files(id,name,parents)",
                           "pageSize": 2, "spaces": "drive"})
        response = json.loads(request(API.rstrip("/") + "?" + query, token))
        require(not response.get("incompleteSearch") and not response.get("nextPageToken")
                and len(response.get("files", [])) == 1, "Path absent or ambiguous")
        item = response["files"][0]
        require(item["name"] == part and item["parents"] == [parent]
                and item["id"] != cfg["latest_file"], "Path mismatch")
        obj = describe(item["id"], token)
        require(obj["parents"] == [parent] and obj["name"] == part, "Path changed")
        if i < len(parts) - 1:
            readonly_folder(obj)
        parent = obj["id"]
    return obj


def sources(cfg, req, token):
    metas = []
    for spec in req["files"]:
        obj = resolve_path(cfg, spec["path"], token)
        caps = obj["capabilities"]
        require(not obj["mimeType"].startswith("application/vnd.google-apps.")
                and caps["canEdit"] is False and caps["canDownload"] is True,
                "Expected a read-only downloadable data file")
        require(spec.get("id", obj["id"]) == obj["id"], "Input ID differs from request")
        checksum = obj["sha256Checksum"]
        require(re.fullmatch(SHA256, checksum) and spec.get("sha256", checksum) == checksum,
                "Input digest differs from request")
        require(0 < int(obj["size"]) <= MAX_TOTAL and str(obj["version"]).isdigit(),
                "Invalid input size or version")
        spec["sha256"] = checksum
        metas.append(obj)
    require(len({m["id"] for m in metas}) == len(metas), "Duplicate input")
    require(sum(int(m["size"]) for m in metas) <= MAX_TOTAL, "Combined input above 128 MiB")
    return metas


def destination(cfg, token, writing=False):
    meta = describe(cfg["latest_file"], token)
    require(meta["parents"] == [cfg["results_folder"]] and meta["name"] == "Latest.zip"
            and meta["mimeType"] == "application/zip" and (not writing or meta["capabilities"]["canEdit"] is True)
            and meta["capabilities"]["canDownload"] is True
            and re.fullmatch(SHA256, meta["sha256Checksum"]) and str(meta["version"]).isdigit(),
            "Unexpected output or missing permission")
    return meta


def column_name(item):
    return isinstance(item, str) and item.strip() and item.isprintable() and len(item) <= 128


def validate_request(req):
    mode, files = req["mode"], req["files"]
    require(mode in ("compare", "regress", "describe") and isinstance(files, list)
            and 1 <= len(files) <= 3, "Mode or file count")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", req["request_id"]), "Request ID")
    require(re.fullmatch(SHA256, req["previous_zip"]), "Pin previous output digest")
    require(set(req) == {"request_id", "mode", "files", "previous_zip"} |
            (set() if mode == "describe" else {"regression"}), "Unknown request fields")
    if mode == "compare":
        require({s["format"] for s in files} == {"xlsx", "mat", "dta"}, "Compare one of each type")
    if mode == "regress":
        require(len(files) == 1, "Choose one regression table")
    selection = {"mode": mode, "files": []}
    if mode != "describe":
        reg = req["regression"]
        require(isinstance(reg, dict) and set(reg) == {"x", "y", "entity", "time"}
                and all(column_name(s) for s in reg.values()) and len(set(reg.values())) == 4,
                "Regression schema")
        selection["regression"] = reg
    for i, spec in enumerate(files, 1):
        fmt = spec["format"]
        parts = path_parts(spec["path"])
        options = {"xlsx": {"sheet"}, "dta": set(), "mat": {"variable", "columns"}}
        require(fmt in options and parts[-1].lower().endswith("." + fmt)
                and set(spec) <= {"path", "format", "id", "sha256"} | options[fmt], "Input specification")
        if "id" in spec:
            require(re.fullmatch(DRIVE_ID, spec["id"]), "Invalid input ID")
        if "sha256" in spec:
            require(re.fullmatch(SHA256, spec["sha256"]), "Invalid input pin")
        if "sheet" in spec:
            require(column_name(spec["sheet"]), "Invalid sheet name")
        if fmt == "mat":
            require(isinstance(spec.get("variable"), str) and spec["variable"].isidentifier(),
                    "Select a MAT matrix")
        if "columns" in spec:
            names = spec["columns"]
            require(isinstance(names, list) and names and all(column_name(k) for k in names)
                    and len(names) == len(set(names)), "Invalid MAT column names")
        selection["files"].append({"local": f"f{i}.{fmt}",
                                   **{k: spec[k] for k in options[fmt] if k in spec}})
    require(len(set(s["path"] for s in files)) == len(files), "Duplicate path")
    return selection


def snapshot(metas):
    return [(m["id"], m["version"], m["sha256Checksum"]) for m in metas]


def download(cfg, req, selection, folder):
    token = token_for(cfg, False)
    check_root(cfg, token)
    dest = destination(cfg, token)
    require(dest["sha256Checksum"] == req["previous_zip"], "Review the current Latest.zip digest first")
    metas = sources(cfg, req, token)
    print("PROJECT_PATHS_VERIFIED", flush=True)
    for i, (info, local) in enumerate(zip(metas, selection["files"]), 1):
        size = int(info["size"])
        raw = request(API + info["id"] + "?alt=media", token, limit=size)
        require(size == len(raw) and digest(raw) == info["sha256Checksum"], "Input integrity error")
        (folder / local["local"]).write_bytes(raw)
        print("PROJECT_FILE_VERIFIED", i, flush=True)
    return dest["version"], snapshot(metas)


def container(src, dst, demo=False):
    image = os.environ["RESEARCH_IMAGE"]
    require(re.fullmatch(r"sha256:" + SHA256, image), "Missing image digest")
    cmd = ["docker", "run", "--rm", "--pull=never", "--network=none", "--cap-drop=ALL",
           "--security-opt=no-new-privileges", "--read-only", "--pids-limit=96", "--memory=3g",
           "--ulimit", "fsize=16777216:16777216", "--user", f"{os.getuid()}:{os.getgid()}",
           "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=256m",
           "--mount", f"type=bind,src={dst},dst=/output"]
    if not demo:
        cmd += ["--mount", f"type=bind,src={src},dst=/input,readonly"]
    cmd += [image, "python", "-B"]
    cmd += ["/app/build_demo.py", "/output"] if demo else ["/app/project_analysis.py"]
    res = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, timeout=540)
    require(res.returncode == 0, "Isolated analysis failed. Check formats, keys and numeric columns")


def fit_check(metrics):
    expected = {"n": 120, "groups": 30, "ols": 0.3185284150156413,
                "fe": -0.3753472222222222, "intercept": 13.084284845324992}
    for key, value in expected.items():
        require(abs(metrics["fit"][key] - value) < 1e-10, "Synthetic regression mismatch")
    print("PROJECT_DEMO_REFERENCE_VERIFIED", flush=True)


def analyze(src, dst, selection):
    (src / "selection.json").write_text(json.dumps(selection), encoding="utf-8")
    dst.mkdir()
    container(src, dst)
    report = dst / "metrics.json"
    st = report.lstat()
    require(list(dst.iterdir()) == [report] and stat.S_ISREG(st.st_mode)
            and st.st_nlink == 1 and 0 < st.st_size <= 4096, "Unexpected output")
    return load_json(report.read_bytes())


def publish(cfg, req, prior, versions, raw):
    ro = token_for(cfg, False)
    check_root(cfg, ro)
    require(snapshot(sources(cfg, req, ro)) == versions, "Inputs changed during this run")
    rw = token_for(cfg, True)
    check_root(cfg, rw)
    dest = destination(cfg, rw, writing=True)
    require(dest["version"] == prior and dest["sha256Checksum"] == req["previous_zip"],
            "Latest.zip changed during this run")
    target = cfg["latest_file"]
    url = "https://www.googleapis.com/upload/drive/v3/files/" + target + "?uploadType=media&fields=id,sha256Checksum"
    receipt = json.loads(request(url, rw, raw, "application/zip", "PATCH"))
    require(receipt["id"] == target and receipt["sha256Checksum"] == digest(raw), "Upload digest mismatch")
    require(destination(cfg, rw, writing=True)["sha256Checksum"] == digest(raw)
            and request(API + target + "?alt=media", rw, limit=MAX_OUTPUT) == raw,
            "Drive readback mismatch")
    print("PROJECT_DRIVE_READBACK_VERIFIED", digest(raw), flush=True)


def prepare_demo(req, selection, work, folder):
    require(req["mode"] == "compare" and all(s["path"] == "Raw_data/demo." + s["format"]
            for s in req["files"]), "Expected the bundled synthetic request")
    container(None, folder, demo=True)
    for f, spec in zip(selection["files"], req["files"]):
        path = folder / f["local"]
        (folder / ("demo." + spec["format"])).rename(path)
        spec["sha256"] = digest(path.read_bytes())
    for i, f in enumerate(selection["files"]):
        for mode in ("describe", "regress"):
            job = {"mode": mode, "files": [f]}
            if mode == "regress":
                job["regression"] = selection["regression"]
            out = analyze(folder, work / (mode + str(i)), job)
            require(out["tables"] == [dict(rows=120, columns=4, numeric=4, missing=0)], "Check table")
            if mode == "regress":
                fit_check(out)


def main():
    require(sys.argv[1:] in (["selftest"], ["live"], ["managed"]), "Invalid operation")
    managed = sys.argv[1] == "managed"
    live = managed or sys.argv[1] == "live"
    if managed:
        from managed import load_job
        cfg, req, _, _ = load_job(HERE)
    else:
        req = load_json((HERE / ("project_request.json" if live else "demo.json")).read_bytes())
        if live:
            cfg = load_json((HERE / "drive.json").read_bytes())
    selection = validate_request(req)
    if live:
        commit, run_id = os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"]
    else:
        commit, run_id = "0" * 40, "1"  # Local fixture only. No upload.
    with tempfile.TemporaryDirectory(dir=os.getenv("RUNNER_TEMP")) as wd:
        work = Path(wd).resolve()
        folder = work / "input"
        folder.mkdir()
        if live:
            prior, versions = download(cfg, req, selection, folder)
        else:
            prepare_demo(req, selection, work, folder)
        metrics = analyze(folder, work / "output", selection)
        if not live or (managed and req["request_id"].startswith("init-")):
            require(req["mode"] == "compare" and metrics["match"] is True
                    and metrics["tables"] == [dict(rows=120,columns=4,numeric=4,missing=0)]*3,
                    "Expected identical synthetic panels")
            fit_check(metrics)
        raw = pack(req, metrics, commit, run_id)
        require(len(raw) <= MAX_OUTPUT, "Result too large")
        print("PROJECT_AGGREGATES_VERIFIED", digest(raw), flush=True)
        if live:
            publish(cfg, req, prior, versions, raw)
        else:
            print("PROJECT_OFFLINE_TEST_OK", flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
