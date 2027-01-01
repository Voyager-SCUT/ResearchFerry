"""Cross-check the synthetic model and prepare an optional Stata handoff."""
import platform
import subprocess
import json
from importlib.metadata import version
from paths import CODE, DATA, RAW, TABLES, CASES

import numpy as np
import pandas as pd
import sympy as sp
from scipy.optimize import brentq

CFG = json.loads((RAW / "parameters.json").read_text())
TOL = 1e-5  # absolute saving units, for the numerical optimizer only


def verify_model(data, b, R, suffix):
    if data.shape != (120, 7) or not np.isfinite(data.to_numpy()).all():
        raise ValueError("Expected 120 finite synthetic records with 7 columns")
    if not data.set_index(["id", "scenario"]).index.equals(
        pd.MultiIndex.from_product([range(1, 21), range(1, 7)])
    ):
        raise ValueError("Missing, unordered or duplicate household/scenario keys")
    y, p, s = sp.symbols("Y P s", real=True)
    beta, gross = sp.Rational(str(b)), sp.Rational(str(R))
    utility = sp.log(y - s) + beta * sp.log(gross * s + p)
    foc = sp.diff(utility, s)
    solution, = sp.solve(foc, s)
    slope = sp.simplify(sp.diff(solution, p))
    if slope != -1/(gross*(1+beta)):
        raise ArithmeticError("Unexpected interior comparative static")
    print(f"SymPy solution: {solution}; exact slope: {slope}")
    sy_save = sp.lambdify((y, p), solution, "numpy")
    income = data.income.to_numpy()
    pension = data.pension.to_numpy()
    analytic = sy_save(income, pension)
    if not ((analytic > 0) & (analytic < income)).all():
        raise ValueError("The interior formula does not apply to this sample")

    def solve_one(wage, benefit):
        def residual(x):
            return b * R / (R*x + benefit) - 1/(wage - x)
        return brentq(residual, 0, 0.999999*wage, xtol=1e-12)

    roots = np.array([solve_one(w, b) for w, b in zip(income, pension)])
    np.testing.assert_allclose(roots, analytic, atol=1e-9, rtol=0)
    np.testing.assert_allclose(data.saving, roots, atol=TOL, rtol=0)
    np.testing.assert_allclose(data.young + data.saving, income, atol=1e-10, rtol=0)
    np.testing.assert_allclose(data.old, R*data.saving + pension, atol=1e-10, rtol=0)
    X = np.column_stack([np.ones(len(data)), income, pension])
    coefs, _, rank, _ = np.linalg.lstsq(X, data.saving, rcond=None)
    if rank != 3:
        raise ValueError("Singular design")
    np.testing.assert_allclose(coefs[2], float(slope), atol=1e-6, rtol=0)
    results = pd.read_csv(TABLES / suffix / "estimates.csv")
    if list(results.method) != ["Analytical", "OLS", "Household FE"]:
        raise ValueError("Missing regression output")
    np.testing.assert_allclose(results.slope, float(slope), atol=1e-6, rtol=0)
    audit = data[["id", "scenario"]].copy()
    audit["octave"] = data.saving
    audit["scipy"] = roots
    audit["sympy"] = analytic
    audit["abs_diff"] = (audit.octave - audit.scipy).abs()
    audit.to_csv(TABLES / suffix / "solvers.csv", index=False)
    print(f"SciPy vs Octave max absolute saving error: {audit.abs_diff.max():.8g}")
    print(f"NumPy OLS slope: {coefs[2]:.10f}")


def prepare_stata(data, b, R, suffix):
    # Stata stores long IDs as int32. Monetary fields use double even when
    # the CSV reader infers integer-valued income or pension for this sample.
    types = {col: "float64" for col in data.columns}
    types.update(id="int32", scenario="int32")
    copy = data.astype(types)
    pd.testing.assert_frame_equal(copy, data, check_dtype=False, check_exact=True)
    dest = DATA / suffix / "panel.dta"
    copy.to_stata(dest, write_index=False, version=118, data_label="Synthetic pension demo")
    pd.testing.assert_frame_equal(copy, pd.read_stata(dest), check_exact=True)
    template = (CODE / "verify_stata.do.in").read_text()
    script = "verify_stata_baseline.do" if suffix else "verify_stata_adjusted.do"
    relative = "/".join(filter(None, ["Working_data", suffix, "panel.dta"]))
    (CODE / script).write_text(template.replace("@BETA@", str(b)).replace("@R@", str(R))
                              .replace("@PANEL@", relative)
                              .replace("@OUTPUT@", "/".join(filter(None, ["Tables", suffix, "stata_estimates.csv"]))))
    print("Stata DTA round trip via pandas: PASS. Stata executable: NOT RUN.")


def record_versions():
    items = [
        ("Python", platform.python_version(), "3.12 interpreter"),
        ("GNU Octave", subprocess.check_output(["octave-cli", "-q", "--eval", "disp(version)"], text=True).strip(), "fminbnd"),
    ]
    if not items[0][1].startswith("3.12."):
        raise RuntimeError("Expected Python 3.12")
    checks = {
        "numpy": "least squares",
        "scipy": "brentq",
        "pandas": "CSV and DTA round trip",
        "sympy": "symbolic FOC",
        "matplotlib": "CN and EN plots",
        "statsmodels": "OLS",
        "linearmodels": "household fixed effects",
        "openpyxl": "Excel round trip",
    }
    for line in (CODE / "requirements.txt").read_text().splitlines():
        name, expected = line.split("==")
        if version(name) != expected:
            raise RuntimeError(f"Version mismatch for {name}")
    items.extend((name, version(name), test) for name, test in checks.items())
    report = pd.DataFrame(items, columns=["software", "version", "test"])
    report["status"] = "PASS"
    report.loc[len(report)] = ["Stata", "-", "Optional .do file only", "NOT RUN"]
    report.to_csv(TABLES / "environment.csv", index=False)
    print(report.to_string(index=False))


if __name__ == "__main__":
    for name, suffix in CASES:
        panel = pd.read_csv(DATA/suffix/"panel.csv")
        print("Validating", name, CFG[name])
        verify_model(panel, CFG[name], CFG["gross_return"], suffix)
        prepare_stata(panel, CFG[name], CFG["gross_return"], suffix)
    record_versions()
