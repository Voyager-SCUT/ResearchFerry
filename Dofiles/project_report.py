"""Validate the isolated worker's numeric results before publishing a fixed file set."""
import csv
import hashlib
import io
import json
import math
import re
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def require(ok):
    if not ok:
        raise ValueError("Invalid aggregate report")


def keys(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()))


def checked(req, metrics, commit, run_id):
    rid, mode, items = req["request_id"], req["mode"], req["files"]
    require(type(rid) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", rid))
    require(type(commit) is str and re.fullmatch("[0-9a-f]{40}", commit))
    require(type(run_id) in (int, str) and re.fullmatch("[1-9][0-9]{0,19}", str(run_id)))
    require(mode in ("describe", "regress", "compare"))
    require(type(items) is list and 1 <= len(items) <= 3)
    files = []
    for item in items:
        fmt, digest = item["format"], item["sha256"]
        require(fmt in ("xlsx", "dta", "mat"))
        require(type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest))
        files.append({"format": fmt, "sha256": digest})

    keys(metrics, "tables fit match")
    tables, fit = metrics["tables"], metrics["fit"]
    require(type(tables) is list and len(tables) == len(files))
    for t in tables:
        keys(t, "rows columns missing numeric")
        require(all(type(x) is int and 0 <= x <= 2**53 - 1 for x in t.values()))
        require(t["rows"] and t["columns"] and t["numeric"] <= t["columns"])
        require(t["missing"] <= t["rows"] * t["columns"])
    require(metrics["match"] is (True if mode == "compare" else None))
    first = tables[0]
    if mode == "compare":
        require({f["format"] for f in files} == {"xlsx", "dta", "mat"})
        require(all(t == first for t in tables) and first["missing"] == 0)
        require(first["numeric"] == first["columns"])
    elif mode == "regress":
        require(len(files) == 1)
    if mode == "describe":
        require(fit is None)
    else:
        keys(fit, "n groups ols fe intercept")
        require(first["columns"] >= 4 and first["numeric"] >= 2)
        require(type(fit["n"]) is int and type(fit["groups"]) is int)
        require(fit["n"] == first["rows"] and 2 <= fit["groups"] < fit["n"] - 1)
        require(all(type(fit[k]) is float and math.isfinite(fit[k])
                    for k in ("ols", "fe", "intercept")))
    return dict(request_id=rid, mode=mode, files=files, commit=commit, run_id=str(run_id),
                tables=tables, fit=fit, match=metrics["match"])


def rows_for(d):
    rows = [("scope", "metric", "label_zh", "value")]
    if d["fit"] is not None:
        for k, label in (("n", "观测数"), ("groups", "个体数"), ("ols", "混合 OLS 斜率"),
                         ("intercept", "混合 OLS 截距"), ("fe", "个体固定效应斜率")):
            rows.append(("model", k, label, d["fit"][k]))
    if d["match"]:
        rows.append(("check", "match", "三种格式数值核对", "PASS"))
    for i, (source, table) in enumerate(zip(d["files"], d["tables"]), 1):
        scope = "input_" + str(i)
        rows.append((scope, "format", "格式", source["format"]))
        for k, label in (("rows", "行数"), ("columns", "列数"), ("numeric", "数值列数"),
                         ("missing", "缺失单元格数")):
            rows.append((scope, k, label, table[k]))
        rows.append((scope, "sha256", "文件摘要", source["sha256"]))
    for k, label in (("mode", "分析模式"), ("request_id", "请求编号"),
                     ("run_id", "运行编号"), ("commit", "代码版本")):
        rows.append(("run", k, label, d[k]))
    return rows


def archive(entries):
    out = io.BytesIO()
    with ZipFile(out, "w") as z:
        for name, content in entries.items():
            z.writestr(ZipInfo(name, (2020, 1, 1, 0, 0, 0)), content, compress_type=ZIP_DEFLATED)
    return out.getvalue()


def workbook(rows):
    # Only fixed labels, whitelist-validated identifiers, numbers and inline strings.
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    data = []
    for n, row in enumerate(rows, 1):
        cells = []
        for col, val in zip("ABCD", row):
            ref = f'{col}{n}'
            if type(val) in (float, int):
                style = 2 if type(val) is float else 0
                cells.append(f'<c r="{ref}" s="{style}"><v>{val}</v></c>')
            else:
                cells.append(f'<c r="{ref}" s="{int(n == 1)}" t="inlineStr"><is><t>{escape(val)}</t></is></c>')
        data.append(f'<row r="{n}">{"".join(cells)}</row>')
    widths = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                     for i, w in enumerate((14, 18, 27, 76), 1))
    return archive({
        "[Content_Types].xml": f'''<Types xmlns="{pkg}/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="{mime}sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{mime}worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="{mime}styles+xml"/></Types>''',
        "_rels/.rels": f'''<Relationships xmlns="{pkg}/relationships">
<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>''',
        "xl/workbook.xml": f'''<workbook xmlns="{ns}" xmlns:r="{rel}">
<sheets><sheet name="结果汇总" sheetId="1" r:id="rId1"/></sheets></workbook>''',
        "xl/_rels/workbook.xml.rels": f'''<Relationships xmlns="{pkg}/relationships">
<Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="{rel}/styles" Target="styles.xml"/></Relationships>''',
        "xl/styles.xml": f'''<styleSheet xmlns="{ns}">
<numFmts count="1"><numFmt numFmtId="164" formatCode="0.0000000000"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF175C54"/></patternFill></fill></fills>
<borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''',
        "xl/worksheets/sheet1.xml": f'''<worksheet xmlns="{ns}"><dimension ref="A1:D{len(rows)}"/>
<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
<sheetFormatPr defaultRowHeight="18"/><cols>{widths}</cols><sheetData>{"".join(data)}</sheetData>
<autoFilter ref="A1:D{len(rows)}"/></worksheet>''',
    })


def pack(req, metrics, commit, run_id):
    public = checked(req, metrics, commit, run_id)
    rows = rows_for(public)
    buf = io.StringIO(newline="")
    csv.writer(buf).writerows(rows)
    contents = {
        "Tables/metrics.json": (json.dumps(public, indent=2, allow_nan=False) + "\n").encode(),
        "Tables/results.csv": buf.getvalue().encode("utf-8-sig"),
        "Tables/results.xlsx": workbook(rows),
    }
    contents["Tables/SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {path}\n" for path, data in contents.items()).encode()
    return archive(contents)
