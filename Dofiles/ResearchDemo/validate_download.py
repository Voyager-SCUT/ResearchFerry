"""Read the newly downloaded artifact, not the source checkout."""
import json
from hashlib import sha256
from pathlib import Path
import sys
import subprocess
from openpyxl import load_workbook

from PIL import Image, ImageFilter, ImageChops, ImageStat
from io import BytesIO
import numpy as np
import pandas as pd


def poppler(*args):
    result = subprocess.run(args, capture_output=True, check=True)
    if result.stderr.strip():
        raise ValueError(result.stderr.decode(errors="replace"))
    return result.stdout


def check_pdf(pdf, png, edition, kind):
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert len(poppler("pdfimages","-list",pdf).splitlines())==2
    fonts = poppler("pdffonts",pdf).decode().splitlines()[2:]
    assert fonts and all(row.split()[-5]=="yes" for row in fonts), fonts
    words = "".join(poppler("pdftotext",pdf,"-").decode().split())
    if edition=="CN_BW":
        expected = "退休期养老金" if kind.startswith("Fig01") else "情景均值"
    else:
        expected = "Retirementpension" if kind.startswith("Fig01") else "Scenariomean"
    assert expected in words, (expected,words)
    page = poppler("pdftoppm","-singlefile","-r","180","-png",pdf)
    with Image.open(BytesIO(page)) as rendered, Image.open(png) as source:
        assert all(abs(a-b*180/600)<2 for a,b in zip(rendered.size,source.size))
        target = source.resize(rendered.size,Image.Resampling.LANCZOS).convert("RGB")
        blur = ImageFilter.GaussianBlur(1.5)
        diff = ImageChops.difference(target.filter(blur), rendered.convert("RGB").filter(blur))
        error = max(ImageStat.Stat(diff).mean)
        assert error < 5, (pdf,error)
        print(f"PDF rendered / text extracted: {pdf.name} {edition}, mean pixel error {error:.3f}/255")


def check_pairs(panels, matched):
    """Reconstruct each paired difference from the two downloaded panels."""
    keys = ["id", "scenario"]
    expected = pd.MultiIndex.from_product([range(1, 21), range(1, 7)], names=keys)

    def aligned(table):
        indexed = table.set_index(keys, verify_integrity=True).sort_index()
        if not indexed.index.equals(expected):
            raise ValueError("Unexpected household or scenario keys")
        return indexed

    pairs = aligned(matched)
    for j, panel in enumerate(panels):
        source = aligned(panel)
        for name in ("income", "pension", "saving", "young", "old"):
            field = name if name in ("income", "pension") else f"{name}_{j}"
            np.testing.assert_allclose(pairs[field], source[name], rtol=0, atol=1e-10,
                                       equal_nan=False, err_msg=field)
    for name in ("saving", "young", "old"):
        delta = pairs[f"{name}_1"] - pairs[f"{name}_0"]
        np.testing.assert_allclose(pairs[f"delta_{name}"], delta, rtol=0, atol=1e-10,
                                   equal_nan=False, err_msg=f"delta_{name}")
    print(f"PAIRED_RESULTS_VERIFIED rows={len(pairs)} outcomes=3")


def check(root):
    manifest = root / "Tables/SHA256SUMS"
    files = {p.relative_to(root).as_posix(): p for p in root.rglob("*")
             if p.is_file() and p != manifest}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        entry = files.pop(name)
        if entry.is_symlink() or sha256(entry.read_bytes()).hexdigest() != digest:
            raise ValueError(f"File checksum mismatch: {name}")
    if files:
        raise ValueError("Unlisted files in release")
    expected={"Dofiles","Figures","Raw_data","Tables","Temp_files","Working_data"}
    assert {p.name for p in root.iterdir()} == expected
    code, tables, data = root/"Dofiles",root/"Tables",root/"Working_data"
    tmp, figures = root/"Temp_files", root/"Figures"
    report = pd.read_csv(tables/"environment.csv")
    assert (report.status=="PASS").sum()==10
    assert report.loc[report.software=="Stata","status"].tolist()==["NOT RUN"]
    cfg = json.loads((root/"Raw_data/parameters.json").read_text())
    book=tables/"results.xlsx"
    panels = []
    for key,suffix,sheet in [("baseline","baseline","Baseline"),("beta","","Synthetic")]:
        slopes=pd.read_csv(tables/suffix/"estimates.csv")
        np.testing.assert_allclose(slopes.slope,-1/(cfg["gross_return"]*(1+cfg[key])),atol=1e-6,rtol=0)
        panel=pd.read_csv(data/suffix/"panel.csv")
        assert panel.shape==(120,7)
        panels.append(panel)
        np.testing.assert_allclose(pd.read_excel(book,sheet_name=sheet),panel,rtol=0,atol=1e-10)
        dta=data/suffix/"panel.dta"
        pd.testing.assert_frame_equal(pd.read_stata(dta),panel,check_dtype=False,check_exact=True)
        script=code/("verify_stata_baseline.do" if suffix else "verify_stata_adjusted.do")
        program=script.read_text()
        assert f'use "{dta.relative_to(root).as_posix()}", clear' in program and "@" not in program
        assert (tables/suffix/"stata_estimates.csv").relative_to(root).as_posix() in program
    matched=pd.read_csv(data/"matched.csv")
    check_pairs(panels, matched)
    np.testing.assert_allclose(pd.read_excel(book,sheet_name="Matched"),matched,rtol=0,atol=1e-10)
    results=pd.read_csv(tables/"comparison.csv")
    np.testing.assert_allclose(results.change.iloc[0],matched.delta_saving.mean(),rtol=0,atol=1e-10)
    for file in root.rglob("*"):
        if file.suffix.lower() in {".py",".m",".do",".ado",".r",".jl",".sh",".ipynb"}:
            assert code in file.parents, file
    policy = json.loads((code/"figure_policy.json").read_text())
    info = json.loads((tables/"figure_audit.json").read_text())
    assert info["matched_plot_geometry"] and info["preferred"]==policy["default"]
    assert info["document"]==policy["documents"][policy["default"]]
    workbook = load_workbook(book)
    for lang in ("CN","EN"):
        sheet = workbook[lang]
        for i,j in [(6,10),(13,16)]:
            assert sheet.cell(i,2).border.top.style=="medium"
            assert sheet.cell(i,2).border.bottom.style=="thin"
            assert sheet.cell(j,2).border.bottom.style=="medium"
    workbook.close()
    assert (tmp/"run.log").stat().st_size
    for kind in policy["figures"]:
        sizes = []
        for edition in policy["editions"]:
            path = figures/edition/kind
            with Image.open(path.with_suffix(".png")) as pic:
                assert np.asarray(pic.convert("L")).std()>2.55
                assert all(abs(v - 600)<1 for v in pic.info["dpi"])
                rgb = np.asarray(pic.convert("RGB"))
                assert (rgb[:,:,0] != rgb[:,:,2]).any() == (edition=="EN_CR")
                sizes.append(pic.size)
            pdf = path.with_suffix(".pdf")
            check_pdf(pdf,path.with_suffix(".png"),edition,kind)
            print("Verified vector PDF, embedded fonts and 600 dpi:",edition,kind,sizes[-1])
        assert sizes[0]==sizes[1]
    print(results.to_string(index=False,float_format=lambda x: f"{x:.10f}"))
    print("Six directories, two cases, 120 matched rows and all exports verified.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Do not disable assertions")
    check(Path(sys.argv[1]))
