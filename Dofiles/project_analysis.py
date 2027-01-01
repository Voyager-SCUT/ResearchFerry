"""Offline analysis. Read only explicitly selected tables, emit aggregate metrics only."""
import json
import math
import os
from pathlib import Path
import re
import warnings
import zipfile

# Do not let an HDF5 input request dynamically loaded filter plugins.
os.environ["HDF5_PLUGIN_PRELOAD"] = "::"

import numpy as np
import pandas as pd

SOURCE = Path("/input")
DEST = Path("/output/metrics.json")


def require(ok):
    if not ok:
        raise ValueError("Invalid selection or unsupported data")


def excel(path, sheet):
    from openpyxl import load_workbook

    with zipfile.ZipFile(path) as z:
        require(not any("vbaproject" in p.lower() or "macrosheets/" in p.lower()
                        for p in z.namelist()))
        require(b"macroenabled" not in z.read("[Content_Types].xml").lower())
    book = load_workbook(path, read_only=True, data_only=False, keep_links=False, keep_vba=False)
    try:
        tab = book[sheet] if sheet is not None else book.worksheets[0]
        rows = []
        for row in tab.iter_rows():
            # Do not use potentially stale cached formula values.
            require(all(c.data_type not in ("f", "e") for c in row))
            rows.append([c.value for c in row])
        while rows and all(v is None for v in rows[-1]):
            rows.pop()
        require(len(rows) > 1)
        return pd.DataFrame(rows[1:], columns=rows[0])
    finally:
        book.close()


def matlab(path, spec):
    name = spec["variable"]
    require(isinstance(name, str) and name.isidentifier())
    with path.open("rb") as f:
        head = f.read(128)
    if head.startswith(b"MATLAB 7.3 MAT-file"):
        import h5py

        with h5py.File(path, "r") as f:
            require(isinstance(f.get(name, getlink=True), h5py.HardLink))
            ds = f[name]
            require(isinstance(ds, h5py.Dataset) and not ds.is_virtual and not ds.external)
            require(ds.ndim == 2 and ds.dtype.kind in "fiu" and "MATLAB_empty" not in ds.attrs)
            # A MATLAB v7.3 dense matrix has reversed HDF5 dimension order.
            array = ds[()].T
    else:
        from scipy.io import loadmat

        array = loadmat(path, variable_names=[name], appendmat=False,
                        verify_compressed_data_integrity=True)[name]
    require(isinstance(array, np.ndarray) and array.ndim == 2 and array.dtype.kind in "fiu")
    names = spec.get("columns", [f"c{i+1}" for i in range(array.shape[1])])
    require(isinstance(names, list) and len(names) == array.shape[1])
    return pd.DataFrame(array, columns=names)


def read_table(spec):
    local = spec["local"]
    require(re.fullmatch(r"f[0-9]+\.(xlsx|dta|mat)", local))
    path = SOURCE / local
    require(not path.is_symlink() and path.is_file())
    if path.suffix == ".xlsx":
        df = excel(path, spec.get("sheet"))
    elif path.suffix == ".dta":
        df = pd.read_stata(path, convert_categoricals=False, convert_dates=False, compression=None)
    else:
        df = matlab(path, spec)
    require(not df.empty and df.columns.is_unique)
    require(all(isinstance(c, str) and c.strip() for c in df.columns))
    return df


def summary(df):
    return {"rows": int(df.shape[0]), "columns": int(df.shape[1]),
            "missing": int(df.isna().sum().sum()),
            "numeric": int(df.select_dtypes(include="number").shape[1])}


def panel(df, reg, compare):
    keys = [reg["entity"], reg["time"]]
    names = [*keys, reg["x"], reg["y"]]
    require(len(set(names)) == 4 and all(c in df for c in names))
    data = df if compare else df[names]
    require(not data.isna().any().any() and not data.duplicated(keys).any())
    measures = data if compare else data[[reg["x"], reg["y"]]]
    require(all(t.kind in "iuf" for t in measures.dtypes))
    require(np.isfinite(measures.to_numpy(dtype=float)).all())
    for key in keys:
        if data[key].dtype.kind in "iuf":
            require(np.isfinite(data[key].to_numpy()).all())
        else:
            require(not data[key].astype(str).str.strip().eq("").any())
    return data.set_index(keys).sort_index()


def estimate(data, reg):
    import statsmodels.api as sm
    from linearmodels.panel import PanelOLS

    y = data[reg["y"]].astype(float)
    x = data[reg["x"]].astype(float)
    n, groups = len(x), x.index.get_level_values(0).nunique()
    require(groups >= 2 and n > groups + 1)
    design = np.column_stack([np.ones(n), x.to_numpy()])
    require(np.linalg.matrix_rank(design) == 2)
    require(x.groupby(level=0).nunique().max() > 1)
    pooled = sm.OLS(y.to_numpy(), design, missing="raise").fit()
    fixed = PanelOLS(y, x.to_frame(), entity_effects=True, check_rank=True).fit()
    require(int(fixed.nobs) == n and int(pooled.nobs) == n)
    fit = {"n": n, "groups": int(groups), "ols": float(pooled.params[1]),
           "fe": float(fixed.params.iloc[0]), "intercept": float(pooled.params[0])}
    require(all(math.isfinite(v) for v in fit.values()))
    return fit


def analyze(request):
    mode, files = request["mode"], request["files"]
    require(mode in {"describe", "regress", "compare"} and 1 <= len(files) <= 3)
    require(len({s["local"] for s in files}) == len(files))
    if mode == "compare":
        require({Path(s["local"]).suffix for s in files} == {".xlsx", ".dta", ".mat"})
    if mode == "regress":
        require(len(files) == 1)
    tables = [read_table(s) for s in files]
    result = {"tables": [summary(df) for df in tables], "fit": None, "match": None}
    if mode == "describe":
        return result
    reg = request["regression"]
    first = panel(tables[0], reg, mode == "compare")
    for table in tables[1:]:
        other = panel(table, reg, True)
        require(first.index.equals(other.index) and set(first.columns) == set(other.columns))
        require(np.allclose(first.to_numpy(dtype=float), other[first.columns].to_numpy(dtype=float),
                            atol=1e-12, rtol=1e-12))
        result["match"] = True
    result["fit"] = estimate(first, reg)
    return result


if __name__ == "__main__":
    # Native parser errors, warnings and tracebacks may contain data or identifiers.
    with open(os.devnull, "w") as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
        warnings.simplefilter("ignore")
        try:
            request = json.loads((SOURCE / "selection.json").read_text(encoding="utf-8"))
            payload = json.dumps(analyze(request), allow_nan=False, separators=(",", ":"))
            with DEST.open("x", encoding="utf-8") as out:
                out.write(payload + "\n")
        except Exception:
            raise SystemExit(1) from None
