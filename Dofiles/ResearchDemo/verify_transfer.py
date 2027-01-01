"""Verify one GitHub release against the requested parameters, commit, and model."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path, PurePosixPath
from io import BytesIO
import argparse
import csv
import json
import math
import re
import zipfile

def check(condition, message):
    if not condition:
        raise ValueError(message)

def verify(path, commit, input_digest, expected_zip):
    path = Path(path)
    check(re.fullmatch('[0-9a-f]{40}',commit), "Commit SHA required")
    actual = sha256(path.read_bytes()).hexdigest()
    check(actual == expected_zip.removeprefix("sha256:"), "Artifact digest mismatch")
    with zipfile.ZipFile(path) as z:
        paths = [entry.filename for entry in z.infolist() if not entry.is_dir()]
        check(len(paths)==len(set(paths)), "Duplicate path")
        check(sum(f.file_size for f in z.infolist())<100_000_000, "Unexpected release size")
        check(all(not PurePosixPath(s).is_absolute() and ".." not in PurePosixPath(s).parts and "\\" not in s for s in paths), "Unsafe path")
        manifest="Tables/SHA256SUMS"
        verified=set()
        for rec in z.read(manifest).decode().splitlines():
            digest, name = rec.split("  ",1)
            check(name not in verified and sha256(z.read(name)).hexdigest()==digest, "Manifest mismatch")
            verified.add(name)
        check(verified == set(paths)-{manifest},"Unexpected file list")
        check(z.read("Temp_files/version.txt").decode().splitlines()[0].strip()==commit,"Wrong commit")
        raw=z.read("Raw_data/parameters.json")
        check(sha256(raw).hexdigest()==input_digest,"Wrong input")
        cfg=json.loads(raw)
        means=[]
        for key, sub in (("baseline","baseline/"),("beta","")):
            rows=list(csv.reader(z.read(f"Working_data/{sub}octave_rows.csv").decode().splitlines()))
            check(len(rows)==120,"Panel length")
            cases=set()
            total=0.0
            for row in rows:
                i,t,y,p,s,c,o=map(float,row)
                cases.add((i,t))
                r,b=cfg["gross_return"],cfg[key]
                optimum=(b*y-p/r)/(1+b)
                check(y==80+2*i and p==5*t+(i*t)%7,"Scenario")
                check(0<s<y and abs(optimum-s)<1e-5 and abs(y-s-c)<1e-8 and abs(r*s+p-o)<1e-8,"Model residual")
                total+=s
            check(cases=={(i,t) for i in range(1,21) for t in range(1,7)},"Panel keys")
            means.append(total/len(rows))
        deltas=list(csv.DictReader(z.read("Working_data/matched.csv").decode().splitlines()))
        check(len(deltas)==120 and abs(math.fsum(float(i["delta_saving"]) for i in deltas)/120-(means[1]-means[0]))<1e-8,"Paired difference")
        check(sum(p.endswith(".pdf") for p in paths)==4 and sum(p.endswith(".png") for p in paths)==4,"Figure count")
        with zipfile.ZipFile(BytesIO(z.read("Tables/results.xlsx"))) as workbook:
            check(workbook.testzip() is None and "xl/workbook.xml" in workbook.namelist(),"Excel archive")
        return {"sha256":actual,"verified_files":len(verified),"parameters":cfg,"commit":commit,"input_sha256":input_digest,"matched":len(deltas),"mean_saving":means,"change":means[1]-means[0]}

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for arg in ("archive","commit","input_digest","zip_digest"):
        p.add_argument(arg)
    a=p.parse_args()
    print(json.dumps(verify(a.archive,a.commit,a.input_digest,a.zip_digest),indent=2))
