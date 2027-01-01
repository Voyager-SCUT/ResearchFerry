"""Offline benchmark and output comparisons. No archive code is run or extracted."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import stat
import zipfile
import zlib
from xml.etree import ElementTree as ET

MANIFEST = "Tables/SHA256SUMS"
PANEL = {"Tables/" + s for s in ("metrics.json", "results.xlsx", "results.csv")}
DEMO = {"Raw_data/parameters.json", "Working_data/matched.csv"}
DEMO.update("Dofiles/" + s for s in (
    "README.md figure_policy.json redraw.py summary.py check.py comparison.py paths.py model.m "
    "verify_environment.py verify_stata.do.in verify_stata.do requirements.txt run.sh run_all.sh "
    "bundle.py validate_download.py verify_transfer.py verify_stata_baseline.do verify_stata_adjusted.do"
).split())
for case in ("baseline/", ""):
    DEMO.update("Tables/" + case + s for s in ("estimates.csv", "solvers.csv"))
    DEMO.update("Working_data/" + case + s for s in ("octave_rows.csv", "panel.csv", "panel.dta"))
DEMO.update("Tables/" + s for s in ("results.xlsx", "comparison.csv", "environment.csv", "figure_audit.json"))
DEMO.update("Temp_files/" + s for s in ("run.log", "version.txt", "packages.txt", "octave-version.txt", "octave-packages.txt"))
DEMO.update(f"Figures/{ed}/{name}.{ext}" for ed in ("CN_BW", "EN_CR") for ext in ("png", "pdf")
            for name in ("Fig01_Pension_and_Saving", "Fig02_Discount_Factor_Comparison"))
OUTCOMES = ("saving", "young", "old")
CASES = {(i, t) for i in range(1, 21) for t in range(1, 7)}
MIB = 1024**2


class Invalid(ValueError):
    """Only literal errors, never the contents or location of a user's data."""


def check(condition, code="invalid_schema"):
    if not condition:
        raise Invalid(code)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def parse(raw):
    def unique(items):
        check(len(items) == len(dict(items)), "duplicate_key")
        return dict(items)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def near(a, b, tol):
    check(math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tol, "numerical_mismatch")


def bounded(path, limit):
    p = Path(path)
    check(not p.is_symlink() and not any(s.is_symlink() for s in p.parents) and p.is_file() and 0 < p.stat().st_size <= limit, "invalid_file")
    with p.open("rb") as f:
        raw = f.read(limit + 1)
    check(len(raw) <= limit, "size_limit")
    return raw


def members(raw, limit):
    check(raw.startswith(b"PK\x03\x04"), "invalid_zip")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        check(0 < len(info) <= 96 and sum(i.file_size for i in info) <= limit, "size_limit")
        out = {}
        for i in info:
            n = i.filename
            check(n == i.orig_filename and not n.startswith("/") and "\\" not in n
                  and not ({"", ".", ".."} & set(n.split("/"))) and n not in out
                  and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG)
                  and i.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                  and 0 < i.file_size <= 16 * MIB and not i.flag_bits & 1, "invalid_member")
            out[n] = z.read(i)
        return out


def panel(d, book, req):
    m = parse(d["Tables/metrics.json"])
    check(isinstance(m, dict) and set(m) == set("files tables fit mode match commit request_id run_id".split()))
    mode, tables, files, fit = (m[k] for k in ("mode", "tables", "files", "fit"))
    check(re.fullmatch(r"[1-9][0-9]{0,19}", m["run_id"]) and
          re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", m["request_id"]))
    check(mode in ("compare", "regress", "describe") and m["match"] is (True if mode == "compare" else None))
    check(isinstance(files, list) and isinstance(tables, list) and 1 <= len(files) == len(tables) <= 3)
    for f, t in zip(files, tables):
        check(set(f) == {"format", "sha256"} and f["format"] in ("mat", "xlsx", "dta")
              and re.fullmatch("[a-f0-9]{64}", f["sha256"]))
        check(set(t) == set("rows columns missing numeric".split()) and
              all(type(v) is int and 0 <= v <= 2**53 - 1 for v in t.values()) and
              t["rows"] and t["columns"] and t["numeric"] <= t["columns"] and t["missing"] <= t["rows"] * t["columns"])
    if mode == "compare":
        check({f["format"] for f in files} == {"mat", "xlsx", "dta"} and
              all(t == tables[0] and not t["missing"] and t["numeric"] == t["columns"] for t in tables))
    check(mode != "regress" or len(files) == 1)
    check((mode == "describe") == (fit is None))
    rows = {}
    if fit is not None:
        check(set(fit) == set("n groups ols fe intercept".split()) and
              type(fit["groups"]) is type(fit["n"]) is int and
              2 <= fit["groups"] < fit["n"] - 1 and fit["n"] == tables[0]["rows"] and
              tables[0]["columns"] >= 4 and tables[0]["numeric"] >= 2 and
              all(type(v) in (int, float) and math.isfinite(v) for v in fit.values()))
        rows["model"] = fit
    if m["match"]:
        rows["check"] = {"match": "PASS"}
    for j, (f, t) in enumerate(zip(files, tables), 1):
        rows[f"input_{j}"] = {**f, **t}
    rows["run"] = {k: m[k] for k in ("mode", "request_id", "run_id", "commit")}
    expected = {(s, k): str(v) for s, fields in rows.items() for k, v in fields.items()}
    data = list(csv.reader(io.StringIO(d["Tables/results.csv"].decode("utf-8-sig"))))
    check(data[0] == ["scope", "metric", "label_zh", "value"] and
          len(data) == len(expected) + 1 and {(s, k): v for s, k, _, v in data[1:]} == expected, "csv_mismatch")
    xml = book["xl/worksheets/sheet1.xml"].decode("utf-8")
    check("<!" not in xml and len(xml) < MIB)
    xmlroot = ET.fromstring(xml)
    check(xmlroot.find(".//{*}f") is None, "unexpected_formula")
    cells = [[c.findtext("{*}v") or c.findtext("{*}is/{*}t") for c in row]
             for row in xmlroot.find("{*}sheetData")]
    check(cells == data, "xlsx_mismatch")
    spec = None
    if req is not None:
        check(isinstance(req, dict) and set(req) == ({"request_id", "files", "mode", "previous_zip"} |
              (set() if mode == "describe" else {"regression"})), "request_schema")
        check(req["mode"] == mode and req["request_id"] == m["request_id"] and len(req["files"]) == len(files), "request_mismatch")
        for f, sel in zip(files, req["files"]):
            check(isinstance(sel, dict) and all(sel.get(k) == f[k] for k in f), "request_input_unpinned_or_changed")
            check(sel["path"].startswith("Raw_data/") and sel["path"].lower().endswith("."+f["format"]), "request_path")
        if mode != "describe":
            reg = req["regression"]
            check(set(reg) == {"entity", "time", "x", "y"} and len(set(reg.values())) == 4 and
                  all(isinstance(v, str) and v.strip() for v in reg.values()))
        spec = sha(json.dumps({"files": req["files"], "regression": req.get("regression")}, sort_keys=True).encode())
    return dict(kind="panel", commit=m["commit"], run_id=m["run_id"], mode=mode,
                inputs=files, tables=tables, spec_sha256=spec, estimates=fit or {})


def scenario(i, t, b, r):
    y, p = 80 + 2*i, 5*t + i*t % 7
    s = (b*y - p/r)/(1+b)
    check(0 < s < y and math.isfinite(r*s+p), "outside_interior")
    return y, p, s, y-s, r*s+p


def demo(baseline=.96, beta=.98, gross_return=1.03):
    cfg = dict(baseline=baseline, beta=beta, gross_return=gross_return)
    check(all(type(v) in (float, int) and math.isfinite(v) and v > 0 for v in cfg.values())
          and min(baseline, beta)*gross_return*82 > 36, "bad_parameters")
    values = {}
    for key, b in (("before", baseline), ("after", beta)):
        rows = [scenario(i, t, b, gross_return) for i, t in CASES]
        for col, name in enumerate(OUTCOMES, 2):
            values[name + "_" + key] = math.fsum(v[col] for v in rows)/len(CASES)
        values["slope_" + key] = -1/(gross_return*(1+b))
    for name in (*OUTCOMES, "slope"):
        values[name + "_change"] = values[name + "_after"] - values[name + "_before"]
    return dict(kind="demo", parameters=cfg, cases=len(CASES), estimates=values, engine="python_analytic")


def simulation(d):
    raw = d["Raw_data/parameters.json"]
    cfg = parse(raw)
    check(len(raw) <= 4096 and set(cfg) == {"baseline", "beta", "gross_return"})
    ref = demo(**cfg)
    r = cfg["gross_return"]
    def lines(path):
        return io.StringIO(d[path].decode("utf-8-sig"))
    pairs = list(csv.DictReader(lines("Working_data/matched.csv")))
    pairmap = {(int(v["id"]), int(v["scenario"])): v for v in pairs}
    check(len(pairs) == 120 and set(pairmap) == CASES, "paired_sample")
    for j, (key, sub) in enumerate((("baseline", "baseline/"), ("beta", ""))):
        prefix = "Working_data/" + sub
        a = list(csv.reader(lines(prefix+"octave_rows.csv")))
        b = list(csv.reader(lines(prefix+"panel.csv")))
        check(len(a) == 120 and b.pop(0) == "id scenario income pension saving young old".split() and len(b) == 120)
        seen = set()
        for row, saved in zip(a, b):
            i, t, y, p, s, c, o = map(float, row)
            check((i, t) in CASES and (i,t) not in seen and len(saved) == 7, "simulation_sample")
            seen.add((i,t))
            for v, w in zip(row, saved):
                near(float(v), float(w), 1e-9)
            matched = pairmap[i,t]
            for name, val in zip(("income", "pension", *(f"{n}_{j}" for n in OUTCOMES)), (y,p,s,c,o)):
                near(float(matched[name]), val, 1e-9)
            yy, pp, optimal, _, _ = scenario(i,t,cfg[key],r)
            check(y == yy and p == pp and 0 < s < y, "scenario")
            near(s, optimal, 1e-5)
            near(y-s,c,1e-8)
            near(r*s+p,o,1e-8)
        slopes = list(csv.DictReader(lines("Tables/" + sub + "estimates.csv")))
        check(len(slopes) == 3 and {s["method"] for s in slopes} == {"Analytical","OLS","Household FE"})
        for v in slopes:
            near(float(v["slope"]), -1/(r*(1+cfg[key])), 1e-6)
    summary = list(csv.DictReader(lines("Tables/comparison.csv")))
    check(len(summary) == 4 and {v["metric"] for v in summary} == {*OUTCOMES,"slope"})
    values = {}
    for row in summary:
        name = row["metric"]
        a,b,c = [float(row[k]) for k in ("before","after","change")]
        near(b-a,c,1e-9)
        near(float(row["pct_magnitude"]), abs(b/a)-1, 1e-9)
        if name != "slope":
            for v in pairs:
                near(float(v[name+"_1"])-float(v[name+"_0"]),float(v["delta_"+name]),1e-9)
            for j, value in enumerate((a,b)):
                near(math.fsum(float(v[f"{name}_{j}"]) for v in pairs)/120,value,1e-9)
        for col, value in zip(("before","after","change"),(a,b,c)):
            k = name+"_"+col
            near(value,ref["estimates"][k],2e-5 * (max(1,r) if name=="old" else 1))
            values[k] = value
    return dict(kind="demo", commit=d["Temp_files/version.txt"].decode().splitlines()[0],
                inputs=sha(raw), parameters=cfg, cases=120, estimates=values)


def inspect(path, expected=None, request=None):
    raw = bounded(path,16*MIB)
    digest = sha(raw)
    check(expected is None or expected == digest, "archive_sha256")
    d = members(raw,64*MIB)
    manifest = d.pop(MANIFEST).decode().splitlines()
    check(set(d) in (PANEL, DEMO), "unsupported_package")
    check(sorted(manifest) == sorted(f"{sha(v)}  {k}" for k,v in d.items()), "manifest_mismatch")
    book = members(d["Tables/results.xlsx"], 8*MIB)
    check("xl/workbook.xml" in book)
    if set(d) == PANEL:
        result = panel(d,book,parse(bounded(request,16384)) if request is not None else None)
    else:
        check(request is None, "use_panel_request_only")
        for path in DEMO:
            if path.endswith((".pdf", ".png")):
                check(d[path].startswith(b"%PDF-" if path.endswith(".pdf") else b"\x89PNG\r\n\x1a\n"), "figure_type")
        result = simulation(d)
    check(re.fullmatch(r"[a-f0-9]{40}", result["commit"]), "invalid_commit")
    return dict(**result, sha256=digest, digest_pinned=expected is not None, manifest_files=len(manifest))


def compare(a,b):
    for k in ("kind","mode","inputs","tables","parameters","spec_sha256"):
        check(a.get(k) == b.get(k), "different_"+k)
    tol = 1e-10 if a["kind"] == "panel" else 2e-5
    deltas = {k: abs(v-b["estimates"][k]) for k,v in a["estimates"].items()}
    check(all(v == 0 if k in ("n","groups") else v <= tol for k,v in deltas.items()),"result_difference")
    return dict(operation="compare_existing_outputs", rerun_performed=False,
                kind=a["kind"], same_archive=a["sha256"] == b["sha256"],
                different_run_ids=a["run_id"] != b["run_id"] if a["kind"] == "panel" else None,
                same_commit=a["commit"] == b["commit"], spec_checked=a["kind"] == "demo" or bool(a["spec_sha256"]),
                both_digests_pinned=a["digest_pinned"] and b["digest_pinned"],
                numerical_match=True, absolute_tolerance=tol, absolute_differences=deltas)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="op",required=True)
    d=sub.add_parser("demo")
    for k,v in (("baseline",.96),("beta",.98),("gross-return",1.03)):
        d.add_argument("--"+k,type=float,default=v)
    i=sub.add_parser("inspect")
    i.add_argument("archive")
    i.add_argument("--sha256")
    i.add_argument("--request")
    c=sub.add_parser("compare")
    for side in ("before","after"):
        c.add_argument(side)
        c.add_argument("--"+side+"-sha256")
        c.add_argument("--"+side+"-request")
    a=p.parse_args(argv)
    try:
        if a.op == "demo":
            result=demo(a.baseline,a.beta,a.gross_return)
        elif a.op == "inspect":
            result=inspect(a.archive,a.sha256,a.request)
        else:
            result=compare(inspect(a.before,a.before_sha256,a.before_request),
                           inspect(a.after,a.after_sha256,a.after_request))
        print(json.dumps(result,allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, OverflowError, KeyError, IndexError, RuntimeError, AttributeError,
            ZeroDivisionError, zipfile.BadZipFile, zlib.error, csv.Error, ET.ParseError) as exc:
        print(json.dumps({"error":str(exc) if isinstance(exc,Invalid) else "invalid_or_unreadable_archive"}))
        return 1


if __name__=="__main__":
    raise SystemExit(main())
