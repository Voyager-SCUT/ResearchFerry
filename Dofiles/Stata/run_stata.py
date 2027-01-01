"""Run a licensed installation in a fresh directory. Keep the raw batch log private."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).resolve().with_name("panel.do")
EXPECTED = {"n": 120, "groups": 30, "ols": 0.3185284150156413,
            "intercept": 13.084284845324992, "fe": -0.3753472222222222}
TOL = 1e-10


def executable():
    configured = os.environ.get("STATA_BIN")
    if configured:
        path = Path(configured)
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
        raise RuntimeError("STATA_BIN must be an absolute path to the licensed executable")
    for name in ("stata-mp", "stata-se", "stata", "StataMP", "StataSE", "StataBE"):
        path = shutil.which(name)
        if path and Path(path).is_absolute():
            return path
    raise RuntimeError("No Stata executable found. Configure STATA_BIN on the runner")


def invocation(binary, platform):
    flag = "/e" if platform == "win32" else "-e" if platform == "darwin" else "-b"
    return [binary, flag, "do", "panel.do"]


def checked(path):
    # Batch exit codes alone do not prove that the do-file reached its final assertion.
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 1024:
        raise ValueError("Missing or invalid Stata results")
    rows = path.read_text(encoding="ascii").splitlines()
    fields = ["version", *EXPECTED]
    if (len(rows) != len(fields) + 2 or rows[0] != "metric,value"
            or rows[-1] != "status,STATA_COMPLETE"):
        raise ValueError("Stata did not produce the required completion record")
    values = {}
    for field, row in zip(fields, rows[1:-1]):
        name, separator, value = row.partition(",")
        value = value.strip()
        if name != field or not separator or not re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", value):
            raise ValueError("Unexpected Stata result structure")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Non-finite estimate")
        if field == "version":
            if not 14 <= number < 100:
                raise ValueError("Require Stata version 14 or newer")
        elif field in ("n", "groups"):
            if number != EXPECTED[field]:
                raise ValueError("Unexpected panel dimensions")
            number = int(number)
        elif abs(number - EXPECTED[field]) >= TOL:
            raise ValueError("Coefficient differs from the reference")
        values[field] = number
    return values


def target():
    if len(sys.argv) == 2:
        return Path(sys.argv[1]).absolute()
    if len(sys.argv) == 1 and os.environ.get("GITHUB_ACTIONS") == "true":
        run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
        if run.isdecimal() and attempt.isdecimal():
            return Path(os.environ["RUNNER_TEMP"]) / f"stata-{run}-{attempt}"
    raise SystemExit("Usage: python Dofiles/Stata/run_stata.py NEW_OUTPUT_DIRECTORY")


def run(out):
    if out.is_symlink() or out.exists():
        raise ValueError("Choose a new output directory to preserve earlier results")
    binary = executable()
    code = SCRIPT.read_bytes()
    with TemporaryDirectory(prefix="native-stata-") as scratch:
        work = Path(scratch)
        (work / SCRIPT.name).write_bytes(code)
        proc = subprocess.run(invocation(binary, sys.platform), cwd=work, timeout=180,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
        if proc.returncode:
            raise RuntimeError("Stata batch process returned a failure")
        values = checked(work / "native.csv")
    version = values.pop("version")
    commit = os.environ.get("GITHUB_SHA", "local")
    if commit != "local" and not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("Unexpected commit")
    now = datetime.now(timezone.utc).isoformat()
    summary = {"engine": "Stata", "version": version, "scenario": "synthetic-30x4",
               "fit": values, "verified_at_utc": now, "commit": commit,
               "do_sha256": sha256(code).hexdigest(), "tolerance": TOL}
    out.mkdir(parents=True)
    (out / "Tables").mkdir()
    (out / "Temp_files").mkdir()
    with (out / "Tables/results.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["metric", "value"])
        writer.writerows(values.items())
    (out / "Tables/metrics.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n",
                                              encoding="utf-8")
    log = [f"{now} Stata {version:g} | synthetic 30 x 4 | commit={commit}",
           f"regress saving pension | N={values['n']} | slope={values['ols']} | intercept={values['intercept']}",
           f"xtreg saving pension, fe | groups={values['groups']} | slope={values['fe']}",
           f"STATA_NATIVE_VERIFIED | tolerance={TOL:g} | do_sha256={summary['do_sha256']}"]
    (out / "Temp_files/stata.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    try:
        run(target())
    except subprocess.TimeoutExpired:
        raise SystemExit("Stata timed out. Check runner and license availability") from None
    except (OSError, UnicodeError):
        raise SystemExit("Could not run Stata or read its aggregate output") from None
    except (ValueError, RuntimeError) as problem:
        raise SystemExit(str(problem)) from None
