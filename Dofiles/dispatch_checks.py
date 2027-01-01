"""Exercise the portable skill with synthetic fixtures and no credentials."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def check():
    skill = ROOT / ".agents" / "skills" / "dispatch-research"
    for name in ("SKILL.md", "agents/openai.yaml", "references/plan.md",
                 "references/actions.md", "references/verify.md", "scripts/dispatch.py",
                 "scripts/receipt.py", "scripts/replay.py", "scripts/record.py"):
        p = skill / name
        if not p.is_file() or p.resolve() != p or not p.stat().st_size:
            raise SystemExit("Missing dispatch component: " + name)
    sys.path.insert(0, str(skill / "scripts"))
    suite = unittest.defaultTestLoader.discover(str(ROOT/"Dofiles"/"dispatch_tests"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun < 17:
        raise SystemExit("Dispatch tests failed or incomplete")
    print("DISPATCH_TESTS_OK count=" + str(result.testsRun))


if __name__ == "__main__":
    check()
