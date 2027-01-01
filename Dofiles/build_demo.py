"""Create and verify a synthetic 30-household, four-period test panel.

Run with python build_demo.py OUTPUT_DIR. No real household records are used.
The MAT v5 variable panel has columns household, period, pension, saving.
"""
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import numpy as np
from openpyxl import Workbook
import pandas as pd
from scipy.io import loadmat, savemat

COLUMNS = ["household", "period", "pension", "saving"]
STAMP = datetime(2020, 1, 1)


def panel():
    h = np.repeat(np.arange(1, 31), 4)
    t = np.tile(np.arange(1, 5), 30)
    x = 10 + h + 2*t + (h*t % 5)
    y = 24 + h * 3/4 - x * 3/8 + ((7*h + 3*t) % 11 - 5)/8
    return np.column_stack((h, t, x, y))


def reference(a):
    h, t, x, y = a.T
    groups, idx = np.unique(h, return_inverse=True)
    if a.shape != (120, 4) or groups.size != 30 or len(set(zip(h, t))) != 120:
        raise ValueError("Panel keys or dimensions differ")

    def within(v):
        means = np.bincount(idx, weights=v) / np.bincount(idx)
        return v - means[idx]

    xc, yc = x - x.mean(), y - y.mean()
    xw, yw = within(x), within(y)
    ols = float((xc @ yc) / (xc @ xc))
    fe = float((xw @ yw) / (xw @ xw))
    intercept = float(y.mean() - ols * x.mean())
    if (abs(ols - fe) < 1e-3 or np.linalg.norm(yc - ols*xc) < 1e-3
            or np.linalg.norm(yw - fe*xw) < 1e-3):
        raise ValueError("Degenerate regression fixture")
    return dict(n=len(a), groups=len(groups), ols=ols, fe=fe, intercept=intercept)


def encode(a):
    book = Workbook()
    book.properties.created = STAMP
    book.active.title = "Data"
    book.active.append(COLUMNS)
    for row in a.tolist():
        book.active.append(row)
    raw, out = BytesIO(), BytesIO()
    book.save(raw)
    # Freeze both ZIP timestamps and the document's modification timestamp.
    with ZipFile(raw) as src, ZipFile(out, "w", ZIP_STORED) as dest:
        for name in sorted(src.namelist()):
            block = src.read(name)
            if name == "docProps/core.xml":
                block = re.sub(rb'(<dcterms:modified[^>]*>)[^<]*',
                               rb'\g<1>2020-01-01T00:00:00Z', block)
            entry = ZipInfo(name, STAMP.timetuple()[:6])
            entry.create_system = 3
            dest.writestr(entry, block)
    files = {"demo.xlsx": out.getvalue()}
    stata = BytesIO()
    pd.DataFrame(a, columns=COLUMNS).to_stata(
        stata, write_index=False, version=118, byteorder="<", time_stamp=STAMP)
    files["demo.dta"] = stata.getvalue()
    mat = BytesIO()
    savemat(mat, {"panel": a}, format="5", do_compression=False)
    # MAT v5 reserves the first 116 bytes for a human-readable header.
    header = b"MATLAB 5.0 MAT-file, synthetic regression fixture"
    files["demo.mat"] = header.ljust(116) + mat.getvalue()[116:]
    return files


def build(folder):
    a = panel()
    expected = reference(a)
    files = encode(a)
    folder.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        path = folder / name
        if path.exists() and path.read_bytes() != raw:
            raise FileExistsError(f"Will not overwrite a different file: {name}")
    for name, raw in files.items():
        path = folder / name
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(raw)

    xls = pd.read_excel(folder / "demo.xlsx", sheet_name="Data", engine="openpyxl")
    dta = pd.read_stata(folder / "demo.dta", convert_categoricals=False)
    mat = loadmat(folder / "demo.mat", variable_names=["panel"])["panel"]
    for table in (xls, dta):
        if list(table.columns) != COLUMNS:
            raise ValueError("Column name or order differs")
    for values in (xls.to_numpy(dtype=float), dta.to_numpy(dtype=float), mat):
        np.testing.assert_array_equal(values, a)
        if reference(values) != expected:
            raise ValueError("Reference coefficients differ")
    digests = {name: sha256((folder / name).read_bytes()).hexdigest() for name in files}
    return dict(fit=expected, sha256=digests)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python build_demo.py OUTPUT_DIR")
    print(json.dumps(build(Path(sys.argv[1])), indent=2))
