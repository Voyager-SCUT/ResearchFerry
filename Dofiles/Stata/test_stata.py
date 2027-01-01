"""Offline checks. These tests never start Stata or certify native execution."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import run_stata as client


def reference():
    # Derive OLS and within slopes with integer cross-products in eighths.
    groups = []
    for h in range(1, 31):
        points = []
        for t in range(1, 5):
            x = 10 + h + 2*t + (h*t % 5)
            y8 = 192 + 6*h - 3*x + ((7*h + 3*t) % 11 - 5)
            points.append((x, y8))
        groups.append(points)

    def cross(points):
        x, y8 = zip(*points)
        return (len(x)*sum(a*b for a, b in points) - sum(x)*sum(y8),
                len(x)*sum(a*a for a in x) - sum(x)**2)

    pooled = [pair for group in groups for pair in group]
    xy, xx = cross(pooled)
    ols = xy / (8*xx)
    within_xy, within_xx = zip(*(cross(group) for group in groups))
    fe = sum(within_xy) / (8*sum(within_xx))
    intercept = sum(y/8 - ols*x for x, y in pooled) / len(pooled)
    return dict(n=len(pooled), groups=len(groups), ols=ols, intercept=intercept, fe=fe)


def example():
    return "\n".join(["metric,value", "version,   19.00"] +
                     [f"{k},  {v:.15f}" for k, v in reference().items()] +
                     ["status,STATA_COMPLETE", ""])


class OfflineAcceptance(unittest.TestCase):
    def test_reference(self):
        for name, value in reference().items():
            self.assertAlmostEqual(value, client.EXPECTED[name], places=12)
        self.assertGreater(reference()["ols"], 0)
        self.assertLess(reference()["fe"], 0)

    def test_decimals_and_line_endings(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            text = example().replace("  0.", "  .").replace("-0.", "-.").replace("\n","\r\n")
            path.write_bytes(text.encode("ascii"))
            data = client.checked(path)
            for name, value in reference().items():
                self.assertAlmostEqual(data[name], value, places=12)

    def test_missing_or_changed_results(self):
        good = example()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            with self.assertRaises(ValueError):
                client.checked(path)
            for bad in ("", good.replace("STATA_COMPLETE", "INCOMPLETE"), good + "extra,0\n",
                        good.replace("ols,", "fe,"), good.replace("120.", "119."),
                        good.replace("19.00", "13.00"), good.replace("-0.375", "0.375"),
                        good.replace("13.084", "NaN"), good.replace("0.318", "0.319")):
                path.write_text(bad, encoding="ascii")
                with self.assertRaises(ValueError):
                    client.checked(path)

    def test_batch_arguments(self):
        for platform, flag in (("win32", "/e"), ("darwin", "-e"), ("linux", "-b")):
            self.assertEqual(client.invocation("Some path", platform),
                             ["Some path", flag, "do", "panel.do"])

    def test_no_fallback_or_overwrite(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            with patch.dict(os.environ, {"STATA_BIN": str(Path(tmp)/"missing")}):
                with self.assertRaises(RuntimeError):
                    client.run(out)
            self.assertFalse(out.exists())
            out.mkdir()
            with self.assertRaises(ValueError):
                client.run(out)

    def test_process_zero_without_new_results_fails(self):
        with TemporaryDirectory() as tmp, patch.object(client, "executable", return_value="unused"), \
                patch.object(client.subprocess, "run") as batch:
            batch.return_value.returncode = 0
            out = Path(tmp) / "output"
            with self.assertRaises(ValueError):
                client.run(out)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
