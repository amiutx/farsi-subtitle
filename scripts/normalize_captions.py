#!/usr/bin/env python3
"""Convert complete provider JSON captions to source SRT without inferred timings."""
import argparse
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import json
from pathlib import Path
import re
from srt_tools import parse

PROVIDERS = ("supadata", "transcriptapi-org", "apify", "transcriptapi-com", "transcriptapi-io", "canonical")
def millis(value, unit):
    if isinstance(value,bool) or value is None:
        raise ValueError("Missing or invalid timing")
    try:
        v=Decimal(str(value))
    except InvalidOperation as e:
        raise ValueError("Invalid numeric timing") from e
    if not v.is_finite() or v < 0:
        raise ValueError("Timing must be finite and nonnegative")
    return int((v*unit).quantize(Decimal(1),rounding=ROUND_HALF_UP))
def stamp(ms):
    h, rem=divmod(ms,3600000); m, rem=divmod(rem,60000); s, ms=divmod(rem,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"
def segment_times(seg, provider):
    unit=Decimal(1) if provider=="supadata" else Decimal(1000)
    key="offset" if provider=="supadata" else "start"
    raw_start=seg.get(key)
    start=millis(raw_start,unit)
    if "end" in seg and provider!="supadata":
        end=millis(seg["end"],unit)
    elif "duration" in seg:
        # Round the actual summed endpoint, not independently rounded duration.
        millis(seg["duration"],unit)
        end=millis(Decimal(str(raw_start))+Decimal(str(seg["duration"])),unit)
    else:
        raise ValueError("Exact end or duration is required")
    if end<start:
        raise ValueError("End precedes start")
    return start,end
def extract(data, provider):
    if isinstance(data,dict):
        if data.get("isTranslated") or data.get("is_translated"):
            raise ValueError("Provider returned translated rather than native captions")
        if data.get("hasTranscript") is False:
            raise ValueError("No transcript")
        language=data.get("lang") or data.get("language_code") or data.get("language")
        if isinstance(language,str) and not re.fullmatch(r"(?:asr-)?en(?:[-_][A-Za-z0-9]+)*",language,re.I):
            raise ValueError("Not an English source track")
        if provider=="supadata":
            seq=data.get("content")
        elif provider=="apify":
            seq=data.get("segments")
        else:
            seq=data.get("transcript")
            if not isinstance(seq,list): seq=data.get("segments")
        if not isinstance(seq,list) and isinstance(data.get("result"),dict): return extract(data["result"],provider)
        if not isinstance(seq,list) and isinstance(data.get("data"),dict): return extract(data["data"],provider)
    elif isinstance(data,list):
        if provider=="apify" and len(data)==1 and isinstance(data[0],dict) and "segments" in data[0]:
            return extract(data[0],provider)
        seq=data
    else:
        raise ValueError("Invalid provider response")
    if not isinstance(seq,list) or not seq:
        raise ValueError("Full timed segment array required")
    return seq
def convert(provider,data):
    if provider not in PROVIDERS: raise ValueError("Unknown provider")
    result=[]; prev=-1
    for i,seg in enumerate(extract(data,provider),1):
        if not isinstance(seg,dict) or not isinstance(seg.get("text"),str):
            raise ValueError("Invalid segment")
        text=seg["text"].replace("\r\n","\n").replace("\r","\n").strip()
        if not text or re.search(r"\n[ \t]*\n",text): raise ValueError("Empty segment or embedded blank line")
        start,end=segment_times(seg,provider)
        if start<prev: raise ValueError("Source start times are out of sequence")
        prev=start
        result.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}")
    return "\n\n".join(result)+"\n"
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("provider",choices=PROVIDERS);p.add_argument("response");p.add_argument("output"); a=p.parse_args()
    source=Path(a.response); output=Path(a.output)
    if source.resolve()==output.resolve(): raise ValueError("Refusing to overwrite source")
    data=json.loads(source.read_text(encoding="utf-8-sig"),parse_float=Decimal)
    result=convert(a.provider,data); output.write_text(result,encoding="utf-8")
    print(f"PASS: {len(parse(output))} complete, timed source cues")
if __name__=="__main__": main()
