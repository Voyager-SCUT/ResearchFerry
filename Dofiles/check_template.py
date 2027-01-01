"""Run on a pristine default branch before creating a private paper."""
import json
from hashlib import sha256
from zipfile import ZipFile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check_template(root=ROOT):
    code = root / "Dofiles"
    directories = ("Appendix", "Dofiles", "Figures", "Literature", "Manuscript",
                   "Raw_data", "Results", "Revision", "Submission", "Tables",
                   "Temp_files", "Working_data")
    for name in (*directories, "Figures/CN_BW", "Figures/EN_CR"):
        if not (root / name).is_dir() or (root / name).is_symlink():
            raise ValueError("Missing or linked directory: " + name)
    for name in directories:
        if name != "Dofiles" and any(p.is_symlink() or (p.is_file() and
            (p.name != ".gitkeep" or p.stat().st_size > 0))
            for p in (root / name).rglob("*")):
            raise ValueError("Unexpected project content: " + name)
    if json.loads((code / "drive.json").read_bytes()) != {}:
        raise ValueError("Default branch contains a Drive configuration")
    if json.loads((code / "project_request.json").read_bytes()) != json.loads(
            (code / "demo.json").read_bytes()):
        raise ValueError("Only the synthetic request is allowed on a clean template")
    for name in ("papers", "independent", "project.json", "manager_run.json",
                 "manager_audit.json", "manager_retired.json", "demo_run.json"):
        if (code / name).exists() or (code / name).is_symlink():
            raise ValueError("Unexpected management file: " + name)
    if (code / "project_request.json").read_bytes() != (code / "demo.json").read_bytes():
        raise ValueError("Template request must be byte-identical")
    admin = root / "admin"
    if any((admin / n).exists() or (admin / n).is_symlink() for n in
           ("owner.json", "manager.json", "operator.json", "state")) or any(admin.rglob("*.jsonl")):
        raise ValueError("Keep operator state outside the checkout")
    for relative in ("admin/manager.py", "admin/relay.py", "admin/create_project.py",
                     "admin/start.py", "admin/identity.py", "admin/setup-template.sh",
                     ".github/workflows/plan-paper.yml", "docs/ResearchFerry-Starter.zip",
                     ".agents/skills/start-paper-project/SKILL.md", "Dofiles/starter_check.py",
                     ".agents/skills/dispatch-research/SKILL.md", "Dofiles/ResearchDemo/model.m", "Dofiles/ResearchDemo/run.sh",
                     "Dofiles/ResearchDemo/parameters.json", "Dofiles/demo_transfer.py",
                     "Dofiles/managed.py", "Dofiles/audit_managed.py", "Dofiles/test_managed.py",
                     "Dofiles/MATLAB/panel_check.m", "Dofiles/Stata/panel.do",
                     "Dofiles/Stata/run_stata.py", "Dofiles/project_run.sh",
                     ".github/workflows/reproduce.yml", ".github/workflows/matlab.yml",
                     ".github/workflows/stata.yml"):
        p = root / relative
        if not p.is_file() or p.is_symlink() or not p.stat().st_size:
            raise ValueError("Missing template component: " + relative)
    with ZipFile(root / "docs/ResearchFerry-Starter.zip") as kit:
        names = kit.namelist()
        if len(names) != len(set(names)) or sum(e.file_size for e in kit.infolist()) > 8 * 1024 ** 2:
            raise ValueError("Invalid starter size or duplicate entries")
        if any(n.startswith("/") or "\\" in n or ".." in n.split("/") for n in names):
            raise ValueError("Unsafe starter path")
        expected = "".join(sha256(kit.read(n)).hexdigest() + "  " + n + "\n"
                           for n in sorted(names) if n != "SHA256SUMS")
        if kit.read("SHA256SUMS").decode() != expected or kit.read("LICENSE") != (root / "LICENSE").read_bytes():
            raise ValueError("Starter integrity failure")
    print("TEMPLATE_READY directories=12 registry=empty inputs=synthetic")


if __name__ == "__main__":
    check_template()
