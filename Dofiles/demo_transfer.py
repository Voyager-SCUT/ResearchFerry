"""Move only a pinned three-number simulation and its verified result package."""
import base64
import math
import os
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from drive_bridge import load_json
from drive_direct import API, DRIVE_ID, ID_FIELDS, request, require, token_for, validate_config
from managed import retired_ids
from project_io import MAX_OUTPUT, SHA256, check_root, describe, digest, resolve_path
from ResearchDemo.bundle import SOURCES
from ResearchDemo.verify_transfer import verify

HERE = Path(__file__).resolve().parent
PARAM_TYPES = {"application/json", "text/plain", "application/octet-stream"}
MAX_INPUT = 4096


def read(path):
    require(path.resolve(strict=True) == path and path.is_file() and
            0 < path.stat().st_size <= 16384, "Invalid configuration file")
    return load_json(path.read_bytes())


def job(here):
    base = read(here / "drive.json")
    validate_config(base)
    run = read(here / "demo_run.json")
    require(isinstance(run, dict) and
            set(run) == {"request_id", "repo_id", "parameter_file", "input_sha256", "previous_zip"}
            and all(type(v) is str for v in run.values()), "Unexpected demo request")
    rid = run["repo_id"]
    retired_repos, retired_drive = retired_ids(here)
    require(rid not in retired_repos and base["repo_id"] not in retired_repos
            and run["parameter_file"] not in retired_drive
            and retired_drive.isdisjoint(base[k] for k in ID_FIELDS), "Retired demo target")
    require(re.fullmatch(r"[1-9][0-9]{0,19}", rid)
            and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", run["request_id"])
            and re.fullmatch(DRIVE_ID, run["parameter_file"])
            and all(re.fullmatch(SHA256, run[k]) for k in ("input_sha256", "previous_zip")),
            "Invalid request pins")

    # Distinguish host, registered papers and explicitly opted-in two-file transfers.
    # All three use the host's own short-lived identity, never an identity in a paper.
    selected = base
    limited = False
    used = retired_drive | {base[k] for k in ID_FIELDS}
    repos = retired_repos | {base["repo_id"]}
    for group in ("independent", "papers"):
        root = here / group
        if not root.exists() and not root.is_symlink():
            continue
        require(root.is_dir() and root.resolve() == root, "Invalid registration directory")
        for path in root.iterdir():
            require(re.fullmatch(r"[1-9][0-9]{0,19}", path.name) and path.name not in repos,
                    "Unexpected registry path")
            repos.add(path.name)
            item = read(path / "project.json")
            require(item["repo_id"] == path.name, "Mismatched paper registration")
            keys = ID_FIELDS + (("parameter_file",) if group == "independent" else ())
            for key in keys:
                value = item[key]
                require(re.fullmatch(DRIVE_ID, value) and value not in used,
                        "Duplicate or invalid registered Drive ID")
                used.add(value)
            if path.name != rid:
                continue
            require(selected is base, "Ambiguous demo registration")
            limited = group == "independent"
            if limited:
                require(item.get("mode") == "independent" and item.get("demo_relay") is True
                        and item["owner"] == base["owner"] and item["branch"] == "research-cloud"
                        and item["parameter_file"] == run["parameter_file"],
                        "Independent project has no authorization for this pair of files")
            else:
                require(set(item) == {"title", "repo", "repo_id", *ID_FIELDS},
                        "Unexpected paper registry entry")
            selected = item
    require(selected["repo_id"] == rid and (limited or run["parameter_file"] not in used),
            "Unregistered or conflicting project")
    return base, selected, run, limited


def parameters(raw, expected):
    require(0 < len(raw) <= MAX_INPUT and digest(raw) == expected, "Parameter digest mismatch")
    values = load_json(raw.decode("utf-8"))
    require(type(values) is dict and set(values) == {"baseline", "beta", "gross_return"} and
            all(type(n) in (int, float) and math.isfinite(n) and n > 0 for n in values.values()),
            "Expected three finite positive scalars")
    require(min(values["baseline"], values["beta"]) * values["gross_return"] * 82 > 36,
            "Outside the interior-solution range")


def parent_ok(item, expected, limited):
    # Drive may hide the parent from a principal authorized on a file alone.
    parents = item.get("parents")
    return parents == [expected] or (limited and parents in (None, []))


def source(cfg, run, limited, token):
    if limited:
        meta = describe(cfg["parameter_file"], token)
    else:
        check_root(cfg, token)
        meta = resolve_path(cfg, "Raw_data/parameters.json", token)
    caps = meta["capabilities"]
    require(meta["id"] == run["parameter_file"] and meta["name"] == "parameters.json"
            and parent_ok(meta, cfg["input_folder"], limited) and meta["mimeType"] in PARAM_TYPES
            and caps["canDownload"] is True and caps["canEdit"] is False
            and 0 < int(meta["size"]) <= MAX_INPUT and str(meta["version"]).isdigit()
            and meta["sha256Checksum"] == run["input_sha256"], "Wrong or changed demo input")
    return meta


def destination(cfg, limited, token, writing):
    meta = describe(cfg["latest_file"], token)
    caps = meta["capabilities"]
    require(parent_ok(meta, cfg["results_folder"], limited) and meta["name"] == "Latest.zip"
            and meta["mimeType"] == "application/zip" and caps["canDownload"] is True
            and (not writing or caps["canEdit"] is True)
            and re.fullmatch(SHA256, meta["sha256Checksum"]) and str(meta["version"]).isdigit(),
            "Unexpected or inaccessible demo output")
    return meta


def pull(base, cfg, run, limited):
    token = token_for(base, False)
    info = source(cfg, run, limited, token)
    raw = request(API + info["id"] + "?alt=media", token, limit=MAX_INPUT)
    parameters(raw, run["input_sha256"])
    require(len(raw) == int(info["size"]), "Unexpected input size")
    prior = destination(cfg, limited, token, False)
    require(prior["sha256Checksum"] == run["previous_zip"], "Review and archive Latest.zip first")
    return {"snapshot": base64.b64encode(raw).decode("ascii"), "digest": digest(raw),
            "version": str(prior["version"]), "input_version": str(info["version"])}


def stage(env):
    require(not any(env.get(key) for key in ("ACTIONS_ID_TOKEN_REQUEST_URL",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "GOOGLE_APPLICATION_CREDENTIALS")),
            "Do not issue a Google identity to the simulation job")
    raw = base64.b64decode(env["DIRECT_SNAPSHOT"], validate=True)
    parameters(raw, env["DIRECT_DIGEST"])
    with (Path(env["RUNNER_TEMP"]) / "parameters.json").open("xb") as fp:
        fp.write(raw)
    print("DEMO_SNAPSHOT_VERIFIED", digest(raw))


def release_files():
    """Only the fixed six-directory demonstration is eligible for Drive delivery."""
    names = {"Raw_data/parameters.json", "Tables/SHA256SUMS", "Working_data/matched.csv"}
    names.update("Dofiles/" + p for p in (*SOURCES, "verify_stata_baseline.do",
                                         "verify_stata_adjusted.do"))
    for case in ("baseline/", ""):
        names.update("Tables/" + case + p for p in ("estimates.csv", "solvers.csv"))
        names.update("Working_data/" + case + p for p in ("octave_rows.csv", "panel.csv", "panel.dta"))
    names.update("Tables/" + p for p in
                 ("results.xlsx", "comparison.csv", "environment.csv", "figure_audit.json"))
    names.update("Temp_files/" + p for p in
                 ("run.log", "version.txt", "packages.txt", "octave-version.txt", "octave-packages.txt"))
    policy = read(HERE / "ResearchDemo" / "figure_policy.json")
    names.update(f"Figures/{edition}/{name}.{ext}" for name in policy["figures"]
                 for edition in policy["editions"] for ext in ("pdf", "png"))
    return names


def push(base, cfg, run, limited, env):
    archive = Path(env["RUNNER_TEMP"]) / "release.zip"
    require(archive.is_file() and not archive.is_symlink() and
            0 < archive.stat().st_size <= MAX_OUTPUT, "Invalid result file")
    require(env["INPUT_SHA"] == run["input_sha256"], "Inconsistent input digest")
    with ZipFile(archive) as package:
        require({f.filename for f in package.infolist() if not f.is_dir()} == release_files(),
                "Unexpected demo release contents")
    result = verify(archive, env["GITHUB_SHA"], env["INPUT_SHA"], env["RELEASE_SHA"])
    raw = archive.read_bytes()
    expected = result["sha256"]
    require(digest(raw) == expected, "Release changed")
    token = token_for(base, True)
    info = source(cfg, run, limited, token)
    require(str(info["version"]) == env["INPUT_VERSION"], "Parameters changed during the run")
    prior = destination(cfg, limited, token, True)
    require(str(prior["version"]) == env["PREVIOUS_VERSION"]
            and prior["sha256Checksum"] == run["previous_zip"], "Latest.zip changed during the run")
    target = cfg["latest_file"]
    url = ("https://www.googleapis.com/upload/drive/v3/files/" + target
           + "?uploadType=media&fields=id,sha256Checksum")
    receipt = load_json(request(url, token, raw, "application/zip", "PATCH"))
    require(receipt["id"] == target and receipt["sha256Checksum"] == expected,
            "Upload receipt mismatch")
    require(destination(cfg, limited, token, True)["sha256Checksum"] == expected
            and request(API + target + "?alt=media", token, limit=MAX_OUTPUT) == raw,
            "Drive readback mismatch")
    print("DEMO_DRIVE_READBACK_VERIFIED", run["request_id"], expected)


def main():
    require(sys.argv[1:] in (["pull"], ["stage"], ["push"]), "Use pull, stage or push")
    if sys.argv[1] == "stage":
        stage(os.environ)
        return
    args = job(HERE)
    if sys.argv[1] == "pull":
        values = pull(*args)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fp:
            for key, value in values.items():
                print(key + "=" + value, file=fp)
        print("DEMO_DRIVE_INPUT_VERIFIED", args[2]["request_id"], values["digest"])
    else:
        push(*args, os.environ)


if __name__ == "__main__":
    os.umask(0o077)
    main()
