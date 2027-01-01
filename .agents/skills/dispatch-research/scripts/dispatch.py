"""Offline planning and staging. The authorized assistant handles remote I/O."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

LIMIT = 128 * 1024**2
JOBS = {
    "chat": [], "selftest": ["selftest", "simulation"],
    "direct-panel": ["drive_data"], "managed-panel": ["managed_paper"],
    "direct-demo": ["demo_input", "simulation", "demo_output"],
    "managed-demo": ["demo_input", "simulation", "demo_output"],
    "matlab": ["native_matlab"], "stata": ["native_stata"],
}
SOURCES = {"project_sha256": "project.json", "request_sha256": "project_request.json",
           "worker_sha256": "project_analysis.py"}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate JSON field")
    return dict(pairs)


def read(path, limit=1048576):
    path = Path(path)
    require(path.is_file() and path.resolve() == path.absolute() and
            0 < path.stat().st_size <= limit, "expected regular file within size limit")
    return path.read_bytes()


def load(path):
    return json.loads(read(path), object_pairs_hook=unique, parse_constant=reject)


def reject(_):
    raise ValueError("nonfinite value")


def dump(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def hexid(s, n=64):
    return isinstance(s, str) and re.fullmatch("[a-f0-9]{%d}" % n, s) and s != "0"*n


def identifier(value):
    return isinstance(value, str) and re.fullmatch("[A-Za-z0-9_-]{10,128}", value)


def plan(task, goal="explore", data="none", target="auto", deployment="none",
         writeback=False, preview=False, native_ready=False, session_ready=True,
         size=0, count=0):
    require(task in {"analysis", "panel", "demo", "selftest", "matlab", "stata"}, "unknown task")
    require(data in {"none", "session", "synthetic", "drive", "restricted"}, "unknown data scope")
    require(goal in {"explore", "formal", "reproduce"} and target in {"auto", "chat", "actions"}
            and deployment in {"none", "direct", "managed"}, "unknown route option")
    require(all(type(x) is bool for x in (preview, writeback, session_ready, native_ready)),
            "flags must be booleans")
    require(type(size) is int and type(count) is int and size >= 0 and count >= 0, "bad size or count")
    def result(route, why):
        return dict(schema=1, task=task, goal=goal, data=data, route=route,
                    status="blocked" if route=="blocked" else ("preview" if preview else "planned"),
                    reason=why, jobs=JOBS.get(route, []), writeback=bool(writeback and route!="blocked"),
                    side_effects=False)
    def stop(reason):
        return result("blocked", reason)
    if data == "restricted":
        return stop("数据处理边界不明或禁止外发，先核实可用环境")
    if task in {"demo", "selftest", "matlab", "stata"} and data != "synthetic":
        return stop("该入口只接受合成样本，不代替真实论文")
    if task == "panel" and data == "none":
        return stop("缺少面板输入")
    if task in {"matlab", "stata"}:
        if target == "chat" or writeback or not native_ready:
            return stop("原生入口仅支持已获许可的合成自测，不支持本次条件")
        return result(task, "按指定的原生引擎手动运行")
    if target == "chat" and (writeback or task == "selftest" or data == "drive"):
        return stop("仅会话与请求的外部操作冲突")
    if target == "chat" or (target == "auto" and goal == "explore" and not writeback
                            and data != "drive" and task != "selftest" and session_ready):
        if not session_ready:
            return stop("会话依赖或计算资源不足")
        return result("chat", "使用会话内获准输入和实际可用引擎，保留计算依据")
    if not writeback:
        if task in {"selftest", "demo"}:
            return result("selftest", "运行内置自测和模拟，结果仅在 Actions")
        if target == "auto" and session_ready and data != "drive":
            return result("chat", "没有对应的无回传云端入口，使用会话独立复算并标注环境范围")
        return stop("缺少匹配的无回传工作流，不能用示例代跑")
    if task not in {"demo", "panel"} or deployment == "none":
        return stop("缺少已验证的回传入口或项目登记")
    if task == "panel" and (data != "drive" or not 0 < size <= LIMIT or not 1 <= count <= 3):
        return stop("需已授权 Drive 面板，1 至 3 份，总计不超过 128 MiB")
    return result(deployment + "-" + task, "仅在核验版本、身份、输入与归档后发布")


def check_panel(req, rid, old, files):
    mode = req["mode"]
    require(mode in {"describe", "regress", "compare"} and
            req["request_id"] == rid and req["previous_zip"] == old, "mismatched panel request")
    require(set(req) == {"mode","request_id","previous_zip","files"} |
            ({"regression"} if mode != "describe" else set()), "unexpected request field")
    specs = req["files"]
    require(isinstance(specs, list) and 1 <= len(specs) <= 3 and len(specs) == len(files),
            "unmatched file count")
    if mode != "describe":
        reg = req["regression"]
        require(set(reg) == {"x","y","entity","time"} and len(set(reg.values())) == 4
                and all(isinstance(v,str) and v.strip() and v.isprintable() and len(v)<=128
                        for v in reg.values()), "invalid regression")
    formats = {"xlsx": {"sheet"}, "mat": {"variable", "columns"}, "dta": set()}
    for x, live in zip(specs, files):
        parts = x["path"].split("/")
        require(2 <= len(parts) <= 32 and parts[0]=="Raw_data" and
                all(p not in {"",".",".."} and len(p)<=255 and p.isprintable() and chr(92) not in p for p in parts),
                "unsafe input path")
        require(parts[-1].lower().endswith("." + x["format"]) and
                set(x) <= {"path","format","id","sha256"} | formats[x["format"]] and
                (x["format"] != "mat" or x["variable"].isidentifier()), "invalid input fields")
        names = x.get("columns", []) if "columns" in x else [x.get("sheet","ok")]
        require(isinstance(names,list) and names and all(isinstance(v,str) and v.strip() and
                v.isprintable() and len(v)<=128 for v in names) and len(set(names))==len(names),
                "invalid column or sheet names")
        require(all(x[k] == live[k] for k in ("path","id","sha256")), "stale input")
    require(len({x["path"] for x in specs}) == len(specs), "duplicate path")
    if mode == "compare":
        require({s["format"] for s in specs} == set(formats), "compare requires all three formats")
    if mode == "regress":
        require(len(specs)==1, "regress requires one table")


def stage(options, observed, src):
    """Return a fixed allowlist of files only. Never execute project code."""
    p = plan(**options)
    r = p["route"]
    require(p["status"]=="planned" and p["writeback"], "not a publishable plan")
    o = observed
    require(o["owner_verified"] is True and o["private"] is True and o["queue_idle"] is True
            and o["scope_verified"] is True and o["authorized"] is True
            and o["request_unused"] is True, "missing owner, authorization, scope or idle queue")
    require(hexid(o["head"],40) and o["branch"]=="research-cloud" and
            o["deployment"]==options["deployment"], "unverified branch")
    repo = o["repo_id"]
    require(re.fullmatch("[1-9][0-9]{0,19}",repo), "invalid project")
    rid, old = o["request_id"],o["previous_zip"]
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",rid) and hexid(old), "invalid request or digest")
    require(o["archive_sha256"] == old or (o.get("fresh_placeholder") is True
            and old=="b90ed4823fdbda9bb0cff5b9db4f0c2d2b173a2e77081ffb3decb8d430a2ba83"),
            "archive current ZIP first")
    files=o["files"]
    require(isinstance(files,list) and all(identifier(f["id"]) and hexid(f["sha256"])
            and type(f["size"]) is int and f["size"]>0 for f in files)
            and len({f["id"] for f in files})==len(files),"invalid file pins")
    if r.endswith("-demo"):
        require(len(files)==1 and files[0]["size"] <= 4096 and
                files[0]["path"]=="Raw_data/parameters.json", "invalid demo input")
        job=dict(repo_id=repo,request_id=rid,parameter_file=files[0]["id"],
                 input_sha256=files[0]["sha256"],previous_zip=old)
        return "[demo-run] "+rid, {"Dofiles/demo_run.json":dump(job)}
    require(len(files)==options["count"] and sum(f["size"] for f in files)==options["size"],
            "input count or size changed")
    req=load(src/"project_request.json")
    check_panel(req,rid,old,files)
    if r=="direct-panel":
        return "[drive-data] "+rid, {"Dofiles/project_request.json":dump(req)}
    require(hexid(o["source_commit"],40) and rid.startswith("run-"+repo+"-"),
            "unknown paper revision or request")
    job=dict(repo_id=repo,repo_commit=o["source_commit"],request_id=rid)
    patch={}
    for key, name in SOURCES.items():
        raw=read(src/name,1048576 if name.endswith(".py") else 16384)
        raw.decode("utf-8")
        require(b"\x00" not in raw, "bad source encoding")
        patch["Dofiles/papers/"+repo+"/"+name]=raw
        job[key]=digest(raw)
    require(job["project_sha256"]==o["registry_sha256"] and load(src/"project.json")["repo_id"]==repo,
            "registration changed")
    require(json.loads(patch["Dofiles/papers/"+repo+"/project_request.json"])==req,"request changed")
    patch["Dofiles/manager_run.json"]=dump(job)
    return "[paper-run] "+rid,patch


def main():
    a=argparse.ArgumentParser(description=__doc__)
    sub=a.add_subparsers(dest="cmd",required=True)
    for cmd in ("plan","prepare"):
        c=sub.add_parser(cmd)
        c.add_argument("options", help="JSON file of explicit routing facts")
        if cmd=="prepare":
            c.add_argument("observed")
            c.add_argument("source",type=Path)
            c.add_argument("output",type=Path)
    args=a.parse_args()
    options=load(args.options)
    p=plan(**options)
    if args.cmd=="prepare":
        obs=load(args.observed)
        title,files=stage(options,obs,args.source)
        args.output.mkdir(mode=0o700)
        for name,raw in files.items():
            dst=args.output/name
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open("xb") as f:
                f.write(raw)
        p.update(status="staged_only",title=title,expected_head=obs["head"],
                 files={k:digest(v) for k,v in files.items()})
    print(dump(p).decode().strip())
    if p["status"]=="blocked":
        sys.exit(2)


if __name__=="__main__":
    try:
        main()
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as err:
        raise SystemExit("Invalid routing evidence: "+(str(err) if type(err) is ValueError else type(err).__name__))

