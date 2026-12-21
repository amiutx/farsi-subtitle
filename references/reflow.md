# Timing-safe reflow instructions

Use only when readability or real overlapping source cues justify it. First create a fully reviewed one-to-one baseline SRT with the source timings unchanged. Reflow may redistribute the reviewed Persian text over adjacent cues by line breaks and grouping but is not a second rewrite. Correct any semantic or word changes in the baseline first. Do not remove any words in this step.

Construct one JSON object with a groups array. Each group maps a consecutive block of one or more original IDs to one or more Persian output cues. Include EVERY source ID exactly once, in source order. The first output start and last output end in a group equal the earliest start and latest end of that source group. Use integer milliseconds, not estimates of source timing. No output overlap within or across groups. No source group may bridge a silent gap over 500 ms. Preserve a brief original silence when possible, and use audio or actual source timing to justify any new internal boundary. A caption cannot span an entire large block simply to conceal shorter cues.

Example structure:
```json
{"groups":[{"source_ids":[1,2],"cues":[{"start_ms":1500,"end_ms":3500,"text":"ترجمه کاملِ دو بخش"}]}]}
```

These example times are illustrative; derive real values from the actual source. The program checks source mapping, text equivalence ignoring whitespace, exact outer bounds, positive durations, line count at most two per cue, chronological non-overlap, no large source pauses crossed, and coverage of the validated plan. It reports preferred visible character length and speed warnings. A timing plan can pass structural tests while still needing human/linguistic review and checking against actual speech. Keep material terms and typography intact. Do not change any letter to make a plan pass. If any warning cannot reasonably be fixed without reducing meaning or sync, prefer meaning, revise the plan conservatively, and do not claim a perfect technical result.
