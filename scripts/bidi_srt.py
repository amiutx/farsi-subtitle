#!/usr/bin/env python3
"""Format Persian SRT in logical order and verify text, line breaks and timings."""
import argparse
from pathlib import Path
import re
from unicodedata import bidirectional
from srt_tools import parse, validate

# Ignore pre-existing directional instructions, including overrides. Preserve
# joiners, non-joiners, diacritics, variation selectors and visible characters.
DIRECTION = re.compile(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
MODES = {
    "isolation": ("\u2067", "\u2066", "\u2069"),
    "embedding": ("\u202b", "\u202a", "\u202c"),
}
TAG = re.compile(r"(<(?:/?(?:b|i|u|s|font|span|br|ruby|rt)\b)[^<>\n]*>|\{\\[^{}\n]*\})",re.I)
# A single direction range covers each complete English phrase. Keep paired
# brackets with their LTR text and leave Persian punctuation outside the range.
ALNUM = r"A-Za-z0-9À-ÖØ-öø-ÿĀ-ɏ"
DIGITS = r"0-9۰-۹٠-٩"
WORD = rf"[{ALNUM}]+(?:[./_:@’'&+‐‑–#-]+[{ALNUM}]+)*(?:\+\+|[+#%])?"
NUMBER = rf"[+−-]?[{DIGITS}]+(?:[.,٫٬:/–-][{DIGITS}]+)*(?:[%٪])?"
# Match decimals and ranges before ordinary word tokens except for 3D, 5G etc.
TOKEN = rf"(?:{NUMBER}(?![{ALNUM}])|{WORD})"
SEP = r"(?:[ \t\u00a0]+(?:[&=/+×−–-][ \t\u00a0]+)?|[ \t\u00a0]*[=×][ \t\u00a0]*)"
PHRASE = rf"{TOKEN}(?:{SEP}{TOKEN})*"
PAIR = rf"(?:\({PHRASE}\)|\[{PHRASE}\])"
LTR = re.compile(rf"{PAIR}|{PHRASE}")

def clean(line):
    return DIRECTION.sub("", line)

def format_line(line, mode="isolation"):
    line=clean(line)
    visible=TAG.sub("",line)
    if not any(bidirectional(ch) in ("R","AL") for ch in visible):
        return line
    rtl,ltr,end=MODES[mode]
    parts=TAG.split(line)
    for i in range(0,len(parts),2):
        parts[i]=LTR.sub(lambda m: ltr+m.group(0)+end, parts[i])
    return rtl+"".join(parts)+end

def transform(text, mode):
    return "\n".join(format_line(row,mode) for row in text.split("\n"))

def check(source,output,mode):
    validate(source,output)
    original=parse(source)
    finished=parse(output)
    for a,b in zip(original,finished):
        if clean(a["text"])!=clean(b["text"]):
            raise ValueError(f"Visible content or line breaks changed in cue {a['id']}")
        if transform(a["text"],mode)!=b["text"]:
            raise ValueError(f"Unexpected direction controls in cue {a['id']}")
        for line in b["text"].split("\n"):
            if not TAG.sub("", clean(line)).strip():
                raise ValueError(f"Empty subtitle line in cue {a['id']}")
            depth=0
            rtl,ltr,end=MODES[mode]
            for ch in line:
                if ch in (rtl,ltr): depth+=1
                elif ch==end: depth-=1
                if depth<0 or depth>2:
                    raise ValueError("Invalid bidirectional nesting")
            if depth: raise ValueError("Unclosed direction control")
    print(f"PASS: {len(original)} cues, {mode}, balanced controls, same visible text and lines")

def apply(source,output,mode="isolation"):
    source,output=Path(source),Path(output)
    if output.resolve()==source.resolve() or (output.exists() and output.samefile(source)):
        raise ValueError("Choose a separate output file")
    cues=parse(source)
    blocks=[]
    for c in cues:
        text=transform(c["text"],mode)
        blocks.append(c["original_id"]+"\n"+c["timestamp"]+"\n"+text)
    with output.open("w",encoding="utf-8",newline="\r\n") as f:
        f.write("\n\n".join(blocks)+"\n")
    check(source,output,mode)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["apply","check"])
    p.add_argument("source");p.add_argument("output")
    p.add_argument("--mode",choices=MODES,default="isolation")
    args=p.parse_args()
    (apply if args.command=="apply" else check)(args.source,args.output,args.mode)
