# Shared processing pipeline

Stages: acquisition → raw timed captions → source SRT → indexed chunks → reviewed translation → optional timing-safe reflow → reviewed SRT → Unicode direction formatting → final SRT. The language model is the translator; deterministic Python code performs file handling and structural QA, never invents or translates captions. Use the supplied Persian translation prompt unchanged.

Each job is isolated by its own directory. Keep the original and the chunk plan unchanged. The source fingerprint and chunk hashes reject accidental source replacement. Use a separate job for a changed source, editorial standard or target language. Do not put credentials in any job. Only persist data in the host's authorized private storage, and only retain it as needed.

```text
jobdir/
  original.srt
  manifest.json
  chunks/chunk_0001.json
  translations/chunk_0001.json
  glossary.json (model-maintained; not in translations/)
```

All chunk translation files contain JSON arrays of objects with integer id and nonempty text. Use corresponding filenames. Context cues are not target IDs. Save newly translated chunks after review and use status to identify pending or invalid files; never silently overwrite an unrelated job. Review the full source over all chunks before drafting, with a glossary for terms, first occurrence, names and topic context, and keep it consistent throughout. When multiple jobs are explicitly requested, use separate job directories and obey provider quotas independently; do not launch parallel fetches or unbounded batches.

```bash
python scripts/job_state.py init original.srt jobdir --chunk-size 80 --context 10
python scripts/job_state.py status jobdir
python scripts/job_state.py build jobdir baseline.fa.srt
python scripts/reflow_srt.py analyze baseline.fa.srt
```

The status result is a structural checkpoint, not certification of linguistic quality. Review all source/target pairs twice for meaning and fluency, then perform timing and formatting QA using the existing reflow instructions. If changing a translation, edit its chunk file, rerun status and rebuild. When timing is unchanged, verify original vs reviewed with srt_tools.py validate. With reflow, verify the reviewed file with reflow_srt.py validate. Then apply bidi_srt.py to the reviewed file and verify its exported result as described in bidi.md. Only publish the final formatted file. Check readability flags manually and correct any errors; do not sacrifice meaning for target characters per second.

Resume after interruptions if the host still has access to the actual job directory (or an authorized user-provided copy). It is not a permanent job queue, distributed service, translation API, or cross-host synchronization. No API billing controls are implemented by this offline tool; provider-side guards and routing rules remain mandatory.
