# Persian display in Substital

Keep translation in logical reading order. Make deliberate line breaks before formatting and protect multiword terms such as (Mind Map) when drafting. Resolve ambiguous phrasing from the original source. Never spell Persian words backwards. After review, format each physical line separately. Do not put direction controls in IDs, timestamps or markup attributes.

Use Isolation by default. Wrap Persian lines with RLI (U+2067) and PDI (U+2069), and wrap each recognized LTR span within them with LRI (U+2066) and PDI. When an English term has matching parentheses, keep the pair in the same LTR span. The Embedding compatibility option uses RLE (U+202B), LRE (U+202A) and PDF (U+202C) instead. These modes reproduce the two tested Substital samples. Do not use directional overrides. The script removes stale direction controls before rebuilding them. It retains Persian half-spaces, diacritics, cue boundaries, text order and standard inline styling tags. Non-Persian lines remain in logical order without extra controls.

Run from the skill folder using actual file paths. The source must be a reviewed UTF-8 SRT with logically ordered words. Keep source and output separate.

```bash
python scripts/bidi_srt.py apply reviewed.fa.srt final.fa.srt
python scripts/bidi_srt.py check reviewed.fa.srt final.fa.srt
```

For the Embedding compatibility mode add `--mode embedding` to both commands. Applying the same mode twice does not accumulate markers. A successful apply already runs check. Never expose a second subtitle file unless requested. Inspect technical codes, equations, nested brackets, rare markup and expressions that cross styling tags for readability. Phrase recognition is heuristic. The player can still wrap text to the available width or remove special characters. No local script can identify the remote player's settings. If scripts cannot run, use a trustworthy equivalent Unicode-aware formatter and verify the resulting file if available. Do not print escape sequences as subtitle characters or claim an unperformed verification.

Guide: https://www.w3.org/International/questions/qa-bidi-unicode-controls.en
