"""Stage only demo code and three numbers. Publish a verified six-directory release."""
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SOURCES = (
    "README.md", "figure_policy.json", "redraw.py", "summary.py", "check.py",
    "comparison.py", "paths.py", "model.m", "verify_environment.py", "verify_stata.do.in",
    "verify_stata.do", "requirements.txt", "run.sh", "run_all.sh", "bundle.py",
    "validate_download.py", "verify_transfer.py",
)


def unique(items):
    if len(items) != len(dict(items)):
        raise ValueError("Repeated JSON key")
    return dict(items)


def parameters(path):
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError("Expected an absolute path to a regular parameter file")
    with path.open("rb") as stream:
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("Parameter file exceeds 4 KiB")
    cfg = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if type(cfg) is not dict or set(cfg) != {"baseline", "beta", "gross_return"}:
        raise ValueError("Expected baseline, beta and gross_return only")
    if not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in cfg.values()):
        raise ValueError("Each parameter must be a finite positive number")
    if min(cfg["baseline"], cfg["beta"]) * cfg["gross_return"] * 82 <= 36:
        raise ValueError("Parameters outside the demo's conservative interior-solution range")
    return raw  # Preserve the exact input bytes for verification after download.


def rebuild(work, proof):
    """Recreate tables and plots without the original caches or solver outputs in Temp_files."""
    (proof / "Raw_data").mkdir(parents=True)
    shutil.copyfile(work / "Raw_data/parameters.json", proof / "Raw_data/parameters.json")
    for folder in ("Dofiles", "Working_data"):
        shutil.copytree(work / folder, proof / folder)
    for script in ("check.py", "redraw.py"):
        subprocess.run([sys.executable, "-B", "Dofiles/" + script], cwd=proof, check=True)
    tested = ["Tables/comparison.csv", "Tables/estimates.csv", "Tables/baseline/estimates.csv",
              "Working_data/matched.csv"]
    tested.extend(p.relative_to(work) for p in (work / "Figures").glob("*/*.png"))
    for name in tested:
        if (work / name).read_bytes() != (proof / name).read_bytes():
            raise ValueError(f"Independent rebuild failed for {name}")
    print("CLEAN_REBUILD_OK", flush=True)


def package(work, target):
    manifest = []

    def add(name):
        source = work / name
        if source.is_symlink() or not source.is_file() or not source.stat().st_size:
            raise ValueError(f"Missing or invalid output: {name}")
        dest = target / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, dest)
        manifest.append(f"{sha256(dest.read_bytes()).hexdigest()}  {name}")

    add("Raw_data/parameters.json")
    for script in (*SOURCES, "verify_stata_baseline.do", "verify_stata_adjusted.do"):
        add("Dofiles/" + script)
    for case in ("baseline/", ""):
        for name in ("estimates.csv", "solvers.csv"):
            add("Tables/" + case + name)
        for name in ("octave_rows.csv", "panel.csv", "panel.dta"):
            add("Working_data/" + case + name)
    add("Working_data/matched.csv")
    for name in ("results.xlsx", "comparison.csv", "environment.csv", "figure_audit.json"):
        add("Tables/" + name)
    policy = json.loads((work / "Dofiles/figure_policy.json").read_text(encoding="utf-8"))
    for name in policy["figures"]:
        for edition in policy["editions"]:
            for ext in ("pdf", "png"):
                add(f"Figures/{edition}/{name}.{ext}")
    for name in ("run.log", "version.txt", "packages.txt", "octave-version.txt", "octave-packages.txt"):
        add("Temp_files/" + name)
    (target / "Tables/SHA256SUMS").write_text("\n".join(sorted(manifest)) + "\n", encoding="utf-8")
    print("Packaged files:", len(manifest), flush=True)


def run(output, source):
    if not output.is_absolute() or output.is_symlink() or (
        output.exists() and (not output.is_dir() or any(output.iterdir()))
    ):
        raise ValueError("Specify an empty or new output directory using an absolute path")
    raw = parameters(source)
    print("RESEARCH_DEMO_INPUT_VERIFIED", sha256(raw).hexdigest(), flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".research-demo-", dir=output.parent) as scratch:
        base = Path(scratch)
        work, release = base / "work", base / "release"
        (work / "Dofiles").mkdir(parents=True)
        (work / "Raw_data").mkdir()
        (work / "Raw_data/parameters.json").write_bytes(raw)
        for name in SOURCES:
            if (HERE / name).is_symlink():
                raise ValueError(f"Unexpected source link: {name}")
            shutil.copyfile(HERE / name, work / "Dofiles" / name)
        subprocess.run(["bash", "Dofiles/run_all.sh"], cwd=work, check=True)
        rebuild(work, base / "proof")
        package(work, release)
        subprocess.run([sys.executable, "-B", str(HERE / "validate_download.py"), str(release)],
                       cwd=work, check=True)
        # Same filesystem. POSIX refuses to replace a destination populated during the run.
        os.replace(release, output)
    print("RESEARCH_DEMO_VERIFIED", output, flush=True)


if __name__ == "__main__":
    if not __debug__ or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use Python 3.12 with assertions enabled")
    default = HERE / "parameters.json"
    if not default.is_file() and HERE.name == "Dofiles":
        default = HERE.parent / "Raw_data/parameters.json"
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else default)
