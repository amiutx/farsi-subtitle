#!/usr/bin/env python3
"""Lossless timing-preserving SRT preparation, assembly, and verification."""
import argparse
import json
import re
from pathlib import Path

TIME = r"\d{2,}:\d{2}:\d{2},\d{3}"
STAMP = re.compile(rf"^({TIME})[ \t]+-->[ \t]+({TIME})(?:[ \t]+.*)?$")
HEADER = re.compile(r"^[0-9]+$")

def ms(t):
    h, m, rest = t.split(":")
    s, milli = rest.split(",")
    if int(m) >= 60 or int(s) >= 60:
        raise ValueError(f"Bad time: {t}")
    return ((int(h)*60+int(m))*60+int(s))*1000+int(milli)

def parse(path):
    raw = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    raw = raw.strip("\n")
    if not raw.strip():
        raise ValueError("Empty SRT")
    cues = []
    seen = set()
    for block in re.split(r"\n[ \t]*\n+", raw):
        lines = block.split("\n")
        if len(lines) < 3 or not HEADER.fullmatch(lines[0].strip()):
            raise ValueError(f"Invalid SRT cue header: {block[:80]!r}")
        original_id = lines[0].strip()
        n = int(original_id)
        if n in seen:
            raise ValueError(f"Duplicate cue ID {n}")
        seen.add(n)
        stamp = lines[1]
        match = STAMP.fullmatch(stamp)
        if not match or ms(match[2]) < ms(match[1]):
            raise ValueError(f"Invalid timing for cue {n}: {stamp!r}")
        text = "\n".join(lines[2:])
        if not text.strip():
            raise ValueError(f"Empty cue {n}")
        cues.append({"id":n, "original_id":original_id, "timestamp":stamp, "text":text})
    return cues

def dump_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")

def prepare(src, out, chunk_size, context):
    if chunk_size < 1 or context < 0:
        raise ValueError("Invalid chunk size/context")
    cues = parse(src)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for n, begin in enumerate(range(0, len(cues), chunk_size), 1):
        end = begin+chunk_size
        dump_json(out/f"chunk_{n:04d}.json", {
            "context_before": cues[max(0,begin-context):begin],
            "translate": cues[begin:end],
            "context_after": cues[end:end+context],
        })
    print(f"Prepared {len(cues)} source cues in {(len(cues)+chunk_size-1)//chunk_size} chunks")

def load_translations(folder):
    result = {}
    files = sorted(Path(folder).glob("*.json"))
    if not files:
        raise ValueError("No translation JSON files")
    for f in files:
        items = json.loads(f.read_text(encoding="utf-8-sig"))
        if not isinstance(items,list):
            raise ValueError(f"{f}: expected array")
        for item in items:
            if not isinstance(item,dict) or type(item.get("id")) is not int or not isinstance(item.get("text"),str):
                raise ValueError(f"{f}: invalid translated cue")
            i = item["id"]
            body = item["text"].replace("\r\n","\n").replace("\r","\n").strip()
            if not body or re.search(r"\n[ \t]*\n",body):
                raise ValueError(f"Empty text or internal blank line for cue {i}")
            if i in result:
                raise ValueError(f"Duplicated translation for cue {i}")
            result[i]=body
    return result

def validate(src, dest):
    a,b = parse(src),parse(dest)
    if len(a)!=len(b):
        raise ValueError(f"Count mismatch: {len(a)} vs {len(b)}")
    for x,y in zip(a,b):
        if (x["original_id"],x["timestamp"])!=(y["original_id"],y["timestamp"]):
            raise ValueError(f"Cue identity/timing mismatch at {x['id']}")
    print(f"PASS: {len(a)} cues, exact original order and timestamps; all translated cue bodies nonempty")

def build(src, translations, dest):
    cues=parse(src)
    translated=load_translations(translations)
    ids={c["id"] for c in cues}
    if set(translated)!=ids:
        raise ValueError(f"Missing IDs: {sorted(ids-set(translated))[:20]}; unexpected IDs: {sorted(set(translated)-ids)[:20]}")
    if Path(src).resolve()==Path(dest).resolve():
        raise ValueError("Refusing to overwrite source")
    content="\n\n".join(f"{c['original_id']}\n{c['timestamp']}\n{translated[c['id']]}" for c in cues)+"\n"
    Path(dest).write_text(content,encoding="utf-8")
    validate(src,dest)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("prepare"); p.add_argument("source"); p.add_argument("out"); p.add_argument("--chunk-size",type=int,default=80); p.add_argument("--context",type=int,default=10)
    p=sub.add_parser("build"); p.add_argument("source"); p.add_argument("translations"); p.add_argument("destination")
    p=sub.add_parser("validate"); p.add_argument("source"); p.add_argument("destination")
    a=parser.parse_args()
    if a.cmd=="prepare": prepare(a.source,a.out,a.chunk_size,a.context)
    elif a.cmd=="build": build(a.source,a.translations,a.destination)
    else: validate(a.source,a.destination)

if __name__=="__main__":
    main()
