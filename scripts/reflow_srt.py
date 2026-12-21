#!/usr/bin/env python3
"""Validate a review-first subtitle reflow plan. Never invent translated content."""
import argparse
import json
from pathlib import Path
import re
import unicodedata
from srt_tools import parse, STAMP, ms
from normalize_captions import stamp

def bounds(cue):
    m=STAMP.fullmatch(cue["timestamp"])
    if not m: raise ValueError("Malformed timestamp")
    return ms(m[1]),ms(m[2])

def compact(text):
    return "".join(ch for ch in text if not ch.isspace())

def visible_count(text):
    # Approximation: formatting tags, marks, bidi controls and ZWNJ don't
    # consume a display character. Spaces do consume a display character.
    plain=re.sub(r"<[^>]*>","",text)
    return sum(1 for c in plain if c not in "\r\n" and unicodedata.category(c) not in {"Cf","Mn","Me"})

def analyze(path):
    cues=parse(path)
    warnings=[]
    prev_end=-1
    for cue in cues:
        start,end=bounds(cue)
        ls=cue["text"].splitlines()
        lengths=[visible_count(line) for line in ls]
        chars=sum(lengths)
        cps=chars*1000/(end-start) if end>start else float("inf")
        if start<prev_end: warnings.append(f"Cue {cue['id']}: overlapping timestamp")
        if end<=start: warnings.append(f"Cue {cue['id']}: zero/negative duration")
        if len(ls)>2: warnings.append(f"Cue {cue['id']}: {len(ls)} lines (maximum 2)")
        if max(lengths,default=0)>42: warnings.append(f"Cue {cue['id']}: {max(lengths)} visible chars on a line (target <=42)")
        if cps>17: warnings.append(f"Cue {cue['id']}: {cps:.1f} chars/s (preferred <=17)")
        prev_end=max(prev_end,end)
    print(f"Analyzed {len(cues)} captions; {len(warnings)} technical/readability warnings. Length/CPS are approximate.")
    for w in warnings: print(w)
    return warnings

def read_locked(source,baseline):
    a,b=parse(source),parse(baseline)
    def identity(c): return c["original_id"],c["timestamp"]
    if len(a)!=len(b) or any(identity(x)!=identity(y) for x,y in zip(a,b)):
        raise ValueError("Baseline must map one-to-one to all original cues and original timings")
    if any(bounds(a[i])[0]>bounds(a[i+1])[0] for i in range(len(a)-1)):
        raise ValueError("Source starts must be nondecreasing")
    return a,b

def render(source,baseline,plan):
    a,b=read_locked(source,baseline)
    if not isinstance(plan,dict) or not isinstance(plan.get("groups"),list) or not plan["groups"]:
        raise ValueError("A nonempty groups array is required")
    offset=0
    prev_end=-1
    output=[]
    for group in plan["groups"]:
        if not isinstance(group,dict): raise ValueError("Invalid group")
        ids=group.get("source_ids"); pieces=group.get("cues")
        if not isinstance(ids,list) or not ids or not all(type(i) is int for i in ids):
            raise ValueError("Every group needs consecutive source IDs")
        if not isinstance(pieces,list) or not pieces: raise ValueError("Every group needs nonempty output cues")
        block=a[offset:offset+len(ids)]; draft=b[offset:offset+len(ids)]
        if [c["id"] for c in block] != ids:
            raise ValueError("Source ID missing, repeated or out of order")
        offset+=len(ids)
        intervals=[bounds(c) for c in block]
        start=intervals[0][0]; end=max(t[1] for t in intervals)
        covered=intervals[0][1]
        for l,r in intervals[1:]:
            if l-covered>500: raise ValueError("Group crosses a source silence greater than 500 ms")
            covered=max(covered,r)
        if len(ids)>1 and (len(ids)>12 or end-start>45000):
            raise ValueError("Reflow group too large for timing-safe local adjustments")
        if not all(isinstance(p,dict) for p in pieces):
            raise ValueError("Invalid output cue")
        if pieces[0].get("start_ms")!=start or pieces[-1].get("end_ms")!=end:
            raise ValueError("Group must preserve exact outer source bounds")
        concat=[]
        for piece in pieces:
            l,r=piece.get("start_ms"),piece.get("end_ms")
            text=piece.get("text")
            if type(l) is not int or type(r) is not int or not (start<=l<r<=end) or l<prev_end:
                raise ValueError("Out-of-range, overlapping or nonpositive output timing")
            if not isinstance(text,str): raise ValueError("Missing output text")
            text=text.replace("\r\n","\n").replace("\r","\n").strip()
            if not text or len(text.splitlines())>2 or re.search(r"\n[ \t]*\n",text):
                raise ValueError("Cue requires one or two nonempty lines")
            concat.append(text);prev_end=r
            output.append(f"{len(output)+1}\n{stamp(l)} --> {stamp(r)}\n{text}")
        if compact(" ".join(concat))!=compact(" ".join(c["text"] for c in draft)):
            raise ValueError("Reflow changed, omitted or duplicated reviewed translation text")
    if offset!=len(a): raise ValueError("Plan omitted remaining original cues")
    return "\n\n".join(output)+"\n"

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("analyze");a.add_argument("srt")
    for mode in ("build","validate"):
        a=sub.add_parser(mode);a.add_argument("source");a.add_argument("baseline");a.add_argument("plan");a.add_argument("output")
    a=p.parse_args()
    if a.cmd=="analyze": analyze(a.srt);return
    plan=json.loads(Path(a.plan).read_text(encoding="utf-8-sig"))
    expected=render(a.source,a.baseline,plan); out=Path(a.output)
    if a.cmd=="build":
        if out.resolve() in {Path(a.source).resolve(),Path(a.baseline).resolve(),Path(a.plan).resolve()}:
            raise ValueError("Refusing to overwrite inputs")
        out.write_text(expected,encoding="utf-8")
    elif out.read_text(encoding="utf-8-sig")!=expected:
        raise ValueError("Output does not match fully validated plan")
    print(f"PASS: {len(parse(a.source))} source cues accounted for; {len(parse(out))} final cues, no text changes, non-overlapping, exact group boundaries.")
    analyze(out)
if __name__=="__main__": main()
