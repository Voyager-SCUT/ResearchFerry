"""Bind a Research workflow receipt to a specific run, repository, attempt and output."""
import argparse
from pathlib import Path
import json
import re
import sys
import zipfile
from xml.etree import ElementTree
import csv

from dispatch import JOBS, SOURCES, digest, hexid, load, read, require
import replay


def verify(folder, route, repo, commit, branch, run_id, attempt, archive=None):
    require(route in JOBS and route not in ("chat","stata","matlab"),"unsupported workflow")
    meta = load(folder/"run.json")
    expected = dict(id=run_id, run_attempt=attempt, head_sha=commit, head_branch=branch,
                    path=".github/workflows/reproduce.yml", status="completed", conclusion="success")
    live = route != "selftest"
    require(all(meta[k]==v for k,v in expected.items()) and hexid(commit,40) and
            meta["repository"]["id"]==repo and min(repo,run_id,attempt)>0 and
            (meta["event"]=="push" if live else meta["event"] in ("push","workflow_dispatch"))
            and (not live or branch=="research-cloud"), "wrong run, ref, status or attempt")
    jobs = load(folder/"jobs.json")["jobs"]
    logs = {}
    for name in JOBS[route]:
        rows = [j for j in jobs if j["name"]==name]
        require(len(rows)==1, "missing or ambiguous job")
        j=rows[0]
        require(j["run_id"]==run_id and j["run_attempt"]==attempt and
                j["head_sha"]==commit and j["status"]=="completed" and
                j["conclusion"]=="success" and type(j["id"]) is int, "unconfirmed job")
        logs[name] = read(folder/(str(j["id"])+".log"),16*1024**2).decode("utf-8-sig").splitlines()
    def lines(job, label):
        matches=[]
        for line in logs[job]:
            line=re.sub(r"^\d{4}-\d\d-\d\dT[0-9:.]+Z +","",line)
            parts=line.split()
            if parts[:1]==[label]:
                matches.append(parts[1:])
        return matches
    def marker(job, label):
        found=lines(job,label)
        require(len(found)==1,"missing or ambiguous log marker")
        return found[0]
    receipt = dict(route=route, repo_id=repo, commit=commit, run_id=run_id, attempt=attempt,
                   jobs=JOBS[route], drive_readback=False, archive_verified=False, rerun_performed=False)
    if route=="selftest":
        require(marker("selftest","PROJECT_OFFLINE_TEST_OK")==[], "missing self-test")
        if lines("selftest","DISPATCH_TESTS_OK"):
            count,=marker("selftest","DISPATCH_TESTS_OK")
            require(re.fullmatch(r"count=[1-9][0-9]*", count), "invalid dispatch check marker")
            receipt.update(dispatch_checks=int(count.split("=")[1]))
    if "simulation" in logs:
        require(marker("simulation","CLEAN_REBUILD_OK")==[] and
                ["rows=120","outcomes=3"] in lines("simulation","PAIRED_RESULTS_VERIFIED"),
                "missing rebuild or pair check")
        pin,=marker("simulation","RESEARCH_DEMO_INPUT_VERIFIED")
        require(hexid(pin), "bad simulation input")
        receipt.update(input_sha256=pin,clean_rebuild=True)
        if not live:
            require(archive is None, "selftest does not imply Drive writeback")
            return receipt
        job = load(folder/"demo_run.json")
        require((str(repo)==job["repo_id"]) == (route=="direct-demo") and
                pin==job["input_sha256"] and
                marker("demo_input","DEMO_DRIVE_INPUT_VERIFIED")==[job["request_id"],pin],
                "wrong simulation or deployment")
        rid, output=marker("demo_output","DEMO_DRIVE_READBACK_VERIFIED")
        require(rid==job["request_id"] and hexid(output), "wrong simulation return")
        if archive:
            result=replay.inspect(archive, output)
            require(result["commit"]==commit and result["inputs"]==pin,"unexpected simulation archive")
    else:
        name=JOBS[route][0]
        path=folder/"project_request.json"
        req=load(path)
        n=len(req["files"])
        require(1<=n<=3 and lines(name,"PROJECT_FILE_VERIFIED")==[[str(i)] for i in range(1,n+1)],
                "wrong file count")
        if route=="managed-panel":
            job=load(folder/"manager_run.json")
            require(job["request_id"]==req["request_id"] and job["request_sha256"]==digest(read(path))
                    and marker(name,"MANAGED_SOURCE_VERIFIED")==
                    [job["repo_id"],job["repo_commit"],*(job[k] for k in SOURCES)], "wrong paper snapshot")
            receipt.update(source_commit=job["repo_commit"])
        output,=marker(name,"PROJECT_AGGREGATES_VERIFIED")
        require(hexid(output) and marker(name,"PROJECT_DRIVE_READBACK_VERIFIED")==[output],
                "Drive digest mismatch")
        if archive:
            result=replay.inspect(archive, output, path)
            require(result["commit"]==commit and result["run_id"]==str(run_id), "wrong panel archive")
    return dict(receipt,drive_readback=True,output_sha256=output,archive_verified=bool(archive))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("route")
    p.add_argument("repo",type=int)
    p.add_argument("commit")
    p.add_argument("branch")
    p.add_argument("run_id",type=int)
    p.add_argument("attempt",type=int)
    p.add_argument("--archive",type=Path)
    try:
        print(json.dumps(verify(**vars(p.parse_args()))))
    except (ValueError,KeyError,IndexError,OSError,TypeError,AttributeError,OverflowError,RecursionError,
            zipfile.BadZipFile,NotImplementedError,ElementTree.ParseError,csv.Error,ZeroDivisionError):
        sys.exit("Unverified receipt. Check run identity, jobs, original logs, request and archive.")

