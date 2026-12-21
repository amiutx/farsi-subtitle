#!/usr/bin/env python3
"""Offline per-video job checkpoints; exact coverage and source-integrity checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from srt_tools import parse, prepare, load_translations, build

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_json(path, data):
    path = Path(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def init(source, job, size=80, context=10):
    source, job = Path(source), Path(job)
    if size < 1 or context < 0:
        raise ValueError("Invalid chunk size/context")
    parse(source)
    if job.exists():
        manifest = verify(job)
        if (manifest["source_sha256"], manifest["chunk_size"], manifest["context"]) != (digest(source), size, context):
            raise ValueError("Existing job belongs to another source or chunk plan")
        return status(job)
    job.parent.mkdir(parents=True, exist_ok=True)
    # Stage in the same parent; publish a full job only after all files exist.
    temp = Path(tempfile.mkdtemp(prefix=".subtitle-job-", dir=job.parent))
    try:
        shutil.copyfile(source, temp/"original.srt")
        prepare(temp/"original.srt", temp/"chunks", size, context)
        (temp/"translations").mkdir()
        chunks = []
        for f in sorted((temp/"chunks").glob("chunk_*.json")):
            data=json.loads(f.read_text(encoding="utf-8"))
            chunks.append({"file": f.name, "sha256": digest(f),
                           "ids": [x["id"] for x in data["translate"]]})
        write_json(temp/"manifest.json", {"version":1,"source_sha256":digest(temp/"original.srt"),
                    "chunk_size":size,"context":context,"chunks":chunks})
        if job.exists():
            raise ValueError("Job already exists")
        temp.rename(job)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    return status(job)

def verify(job):
    job = Path(job)
    data = json.loads((job/"manifest.json").read_text(encoding="utf-8"))
    if data["version"] != 1 or digest(job/"original.srt") != data["source_sha256"]:
        raise ValueError("Job version or source changed")
    expected = []
    actual_names = sorted(p.name for p in (job/"chunks").glob("*.json"))
    if actual_names != sorted(c["file"] for c in data["chunks"]):
        raise ValueError("Unexpected or missing chunk file")
    for n, c in enumerate(data["chunks"], 1):
        if c["file"] != f"chunk_{n:04d}.json":
            raise ValueError("Invalid manifest filename")
        f = job/"chunks"/c["file"]
        if digest(f) != c["sha256"]:
            raise ValueError(f"Source chunk changed: {f.name}")
        chunk = json.loads(f.read_text(encoding="utf-8"))
        if [x["id"] for x in chunk["translate"]] != c["ids"]:
            raise ValueError("Manifest cue IDs changed")
        expected.extend(c["ids"])
    if expected != [x["id"] for x in parse(job/"original.srt")]:
        raise ValueError("Manifest does not cover original source in order")
    return data

def status(job):
    job=Path(job)
    data=verify(job)
    result={"complete":[], "pending":[], "invalid":{}, "unexpected":[]}
    expected={c["file"] for c in data["chunks"]}
    result["unexpected"]=sorted(p.name for p in (job/"translations").glob("*.json") if p.name not in expected)
    for c in data["chunks"]:
        filename=c["file"]; path=job/"translations"/filename
        if not path.is_file():
            result["pending"].append(filename); continue
        try:
            # Use the same validation semantics as the assembler, isolated per chunk.
            with tempfile.TemporaryDirectory() as td:
                shutil.copyfile(path, Path(td)/filename)
                items=load_translations(td)
            if set(items)!=set(c["ids"]):
                raise ValueError("Incorrect cue ID coverage")
            result["complete"].append(filename)
        except (ValueError, OSError, TypeError) as exc:
            result["invalid"][filename]=str(exc)
    return result

def assemble(job, output):
    job=Path(job); report=status(job)
    if report["pending"] or report["invalid"] or report["unexpected"]:
        raise ValueError("Incomplete job: "+json.dumps(report,ensure_ascii=False))
    build(job/"original.srt",job/"translations",output)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("init"); p.add_argument("source"); p.add_argument("job"); p.add_argument("--chunk-size",type=int,default=80); p.add_argument("--context",type=int,default=10)
    p=sub.add_parser("status"); p.add_argument("job")
    p=sub.add_parser("build"); p.add_argument("job"); p.add_argument("output")
    a=parser.parse_args()
    if a.cmd=="init": print(json.dumps(init(a.source,a.job,a.chunk_size,a.context),ensure_ascii=False,indent=2))
    elif a.cmd=="status": print(json.dumps(status(a.job),ensure_ascii=False,indent=2))
    else: assemble(a.job,a.output)
if __name__=="__main__":
    main()
