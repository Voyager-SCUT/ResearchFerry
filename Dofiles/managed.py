"""Check the host registry and stage one pinned worker without importing it."""
import hashlib
from pathlib import Path
import re
import stat
import sys
import unicodedata

from drive_bridge import load_json
from drive_direct import DRIVE_ID, ID_FIELDS, require, validate_config

REPO_ID = r"[1-9][0-9]{0,19}"
FILES = {"project_sha256": "project.json", "request_sha256": "project_request.json",
         "worker_sha256": "project_analysis.py"}


def directory(path):
    path = Path(path).absolute()
    require(path.resolve(strict=True) == path and path.is_dir(), "Expected a real directory")
    return path


def read(path):
    st = path.lstat()
    limit = 1024 * 1024 if path.suffix == ".py" else 16384
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 < st.st_size <= limit,
            "Invalid registry file")
    raw = path.read_bytes()
    raw.decode("utf-8")
    require(len(raw) == st.st_size and b"\0" not in raw, "Invalid source bytes")
    return raw


def fields(obj, expected):
    require(isinstance(obj, dict) and set(obj) == expected and all(
        isinstance(v, str) and v and v == v.strip() and v.isprintable() for v in obj.values()),
        "Unexpected registration fields")


def reserve(seen, values):
    for value in values:
        require(value not in seen, "Duplicate or reserved registration")
        seen.add(value)


def retired_ids(here):
    """Optional operator-specific denylist, confined to the private management branch."""
    path = directory(here) / "manager_retired.json"
    if not path.exists() and not path.is_symlink():
        return set(), set()
    spec = load_json(read(path))
    require(isinstance(spec, dict) and set(spec) == {"repo_ids", "drive_ids"}, "Invalid denylist")
    for key, pattern in (("repo_ids", REPO_ID), ("drive_ids", DRIVE_ID)):
        values = spec[key]
        require(type(values) is list and all(type(value) is str and re.fullmatch(pattern, value)
                for value in values) and len(set(values)) == len(values), "Invalid denied identifier")
    return set(spec["repo_ids"]), set(spec["drive_ids"])


def check_changes(here, changed):
    """Only a single project's snapshot and a fresh manager request can travel together."""
    job = load_json(read(directory(here) / "manager_run.json"))
    rid = job["repo_id"]
    require(re.fullmatch(REPO_ID, rid), "Invalid job target")
    request = "Dofiles/manager_run.json"
    allowed = {request} | {f"Dofiles/papers/{rid}/{name}" for name in FILES.values()}
    require(request in changed and set(changed) <= allowed, "Unrelated changes in paper run")


def load_job(here):
    from project_io import validate_request

    here = directory(here)
    base = load_json(read(here / "drive.json"))
    validate_config(base)
    run = load_json(read(here / "manager_run.json"))
    fields(run, {"repo_id", "repo_commit", "request_id", *FILES})
    require(re.fullmatch(REPO_ID, run["repo_id"]) and re.fullmatch(r"[0-9a-f]{40}", run["repo_commit"])
            and all(re.fullmatch(r"[0-9a-f]{64}", run[k]) for k in FILES), "Invalid job pins")

    repos = {"researchferry", "researchdemo", "admin", "settings", base["repo"].casefold()}
    titles = repos.copy()
    repo_ids, drive_ids = retired_ids(here)
    reserve(repo_ids, [base["repo_id"]])
    reserve(drive_ids, (base[k] for k in ID_FIELDS))

    # A two-file-only registration cannot be promoted to managed input via ID reuse.
    external = here / "independent"
    if external.exists() or external.is_symlink():
        for entry in directory(external).iterdir():
            item = load_json(read(directory(entry) / "project.json"))
            require(re.fullmatch(REPO_ID, entry.name) and item["repo_id"] == entry.name,
                    "Invalid external registration")
            reserve(repo_ids, [entry.name])
            for key in (*ID_FIELDS, "parameter_file"):
                require(re.fullmatch(DRIVE_ID, item[key]), "Invalid external file ID")
                reserve(drive_ids, [item[key]])
    original = here / "project_request.json"
    if original.exists() or original.is_symlink():
        template_req = load_json(read(original))
        validate_request(template_req)
        reserve(drive_ids, (s["id"] for s in template_req["files"] if "id" in s))

    selected = None
    for entry in directory(here / "papers").iterdir():
        paper = directory(entry)
        require(re.fullmatch(REPO_ID, paper.name) and {p.name for p in paper.iterdir()} == set(FILES.values()),
                "Unexpected paper directory")
        raw = {key: read(paper / name) for key, name in FILES.items()}
        project = load_json(raw["project_sha256"])
        fields(project, {"title", "repo", "repo_id", *ID_FIELDS})
        title = unicodedata.normalize("NFKC", project["title"]).casefold()
        repo = project["repo"]
        require(project["repo_id"] == paper.name and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", repo)
                and repo not in (".", "..") and title not in (".", "..") and "/" not in title
                and "\\" not in title, "Invalid paper identity")
        reserve(repo_ids, [paper.name])
        reserve(repos, [repo.casefold()])
        reserve(titles, [title])
        cfg = {**base, **{k: project[k] for k in ID_FIELDS}}
        validate_config(cfg)
        reserve(drive_ids, (cfg[k] for k in ID_FIELDS))
        req = load_json(raw["request_sha256"])
        validate_request(req)
        require(all("id" in s and "sha256" in s for s in req["files"]), "Unpinned paper input")
        reserve(drive_ids, (s["id"] for s in req["files"]))
        require(re.fullmatch(r"(?:init-" + paper.name + r"(?:-[a-zA-Z0-9_-]+)?|run-" +
                             paper.name + r"-[a-zA-Z0-9_-]+)", req["request_id"]),
                "Request belongs to another paper")
        if paper.name == run["repo_id"]:
            require(req["request_id"] == run["request_id"] and all(
                hashlib.sha256(raw[k]).hexdigest() == run[k] for k in FILES), "Paper snapshot mismatch")
            selected = cfg, req, paper / FILES["worker_sha256"], run
    require(selected is not None, "No registered paper selected")
    return selected


def select(here, dest):
    dest = directory(dest)
    require(not any(dest.iterdir()), "Build context must be empty")
    _, _, worker, run = load_job(here)
    raw = read(worker)
    require(hashlib.sha256(raw).hexdigest() == run["worker_sha256"], "Worker changed before staging")
    with (dest / "project_analysis.py").open("xb") as target:
        target.write(raw)
    print("MANAGED_SOURCE_VERIFIED", run["repo_id"], run["repo_commit"], *(run[k] for k in FILES))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "select":
        raise SystemExit("Usage: python3 managed.py select DEST")
    try:
        select(Path(__file__).parent, sys.argv[2])
    except Exception:
        raise SystemExit("Managed registry or staging check failed") from None
