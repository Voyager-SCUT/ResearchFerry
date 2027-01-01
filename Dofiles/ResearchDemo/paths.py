"""The only project directories used by the simulation and delivery scripts."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "Dofiles"
RAW = ROOT / "Raw_data"
TEMP = ROOT / "Temp_files"
DATA = ROOT / "Working_data"
TABLES = ROOT / "Tables"
FIGURES = ROOT / "Figures"
POLICY = json.loads((CODE / "figure_policy.json").read_text(encoding="utf-8"))
# The adjusted case uses the directory itself. The reference uses baseline/.
CASES = (("baseline", "baseline"), ("beta", ""))


def prepare():
    for language in POLICY["editions"]:
        (FIGURES / language).mkdir(exist_ok=True, parents=True)
    for folder in (TEMP, DATA, TABLES):
        for _, suffix in CASES:
            (folder / suffix).mkdir(parents=True, exist_ok=True)
