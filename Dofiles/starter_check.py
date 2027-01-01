"""Run the three exact synthetic starter tables offline. Export aggregate results only."""
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from drive_bridge import load_json
from drive_direct import require
from project_io import analyze, digest, fit_check, validate_request
from project_report import pack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/dispatch-research/scripts"))
import replay

# Pin the training data independently of the kit. Repacking the outer ZIP is safe.
PINS = {
    "Raw_data/demo.xlsx": "752f3a28bb02b69d7b5899d6a1c45a1f5ccb6a3e042a48a74a8a4fa7b25c5958",
    "Raw_data/demo.dta": "8501d0d249b2672ac4615cdb2b63aff256cbe38617a7d7af61ea485276cc0ef5",
    "Raw_data/demo.mat": "01a7c08d3b7066faf43d90018eba42a40b487e3fc1c37f3491ebbed5de989a54",
}
REQUEST = "Config/project_request.json"


def starter(kit, output, commit, run_id):
    files = replay.members(replay.bounded(kit, 4 * replay.MIB), 8 * replay.MIB)
    manifest = files["SHA256SUMS"].decode().splitlines()
    for name in (*PINS, REQUEST, "Results/Latest.zip"):
        require(manifest.count(f"{digest(files[name])}  {name}") == 1, "Starter manifest mismatch")
    req = load_json(files[REQUEST])
    selection = validate_request(req)
    require(req["mode"] == "compare" and req["request_id"] == "demo-direct-001" and
            req["previous_zip"] == digest(files["Results/Latest.zip"]) and
            req["regression"] == dict(entity="household", time="period", x="pension", y="saving"),
            "Use the original starter specification")
    require({f["path"]: f["sha256"] for f in req["files"]} == PINS and
            all("id" not in f for f in req["files"]), "Only the shipped synthetic tables are allowed")
    with TemporaryDirectory(dir=output.parent) as td:
        work = Path(td).resolve()
        src = work / "input"
        src.mkdir()
        for spec, source in zip(selection["files"], req["files"]):
            raw = files[source["path"]]
            require(digest(raw) == source["sha256"], "Changed starter input")
            (src / spec["local"]).write_bytes(raw)
        metrics = analyze(src, work / "output", selection)
        require(metrics["match"] is True and metrics["tables"] == [
            dict(rows=120, columns=4, numeric=4, missing=0)] * 3, "Mismatched starter panels")
        fit_check(metrics)
        result = pack(req, metrics, commit, run_id)
        checksum = digest(result)
        source_request = work / "request.json"
        source_request.write_bytes(files[REQUEST])
        bundle = work / "result.zip"
        bundle.write_bytes(result)
        checked = replay.inspect(bundle, checksum, source_request)
        require(checked["kind"] == "panel" and checked["commit"] == commit and
                checked["run_id"] == run_id and checked["estimates"] == metrics["fit"],
                "Starter receipt mismatch")
        with output.open("xb") as stream:
            stream.write(result)
        require(digest(output.read_bytes()) == checksum, "Final starter digest mismatch")
    print("STARTER_PANEL_VERIFIED", checksum, flush=True)


if __name__ == "__main__":
    require(not any(os.getenv(k) for k in ("ACTIONS_ID_TOKEN_REQUEST_URL",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN", "GOOGLE_APPLICATION_CREDENTIALS")),
            "The starter self-test must have no cloud identity")
    number, attempt = os.environ["GITHUB_RUN_NUMBER"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", x) for x in (number, attempt)),
            "Invalid GitHub run number or attempt")
    target = Path(os.environ["RUNNER_TEMP"]).resolve() / f"StarterPanel-{number}-{attempt}.zip"
    starter(ROOT / "docs/ResearchFerry-Starter.zip", target,
            os.environ["GITHUB_SHA"], os.environ["GITHUB_RUN_ID"])

