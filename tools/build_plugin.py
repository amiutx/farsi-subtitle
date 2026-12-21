#!/usr/bin/env python3
"""Build a standalone ChatGPT Agent Plugins package from the shared skill."""
import argparse
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "integrations" / "chatgpt"
SKILL = "skills/translate-subtitles"
EXPECTED_SERVERS = {"supadata", "transcriptapi-org", "apify", "transcriptapi-com", "transcriptapi-io"}

def build(output):
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("VERSION must contain a semantic version")
    manifest = json.loads((TEMPLATE / "plugin.json").read_text(encoding="utf-8"))
    manifest["version"] = version
    if manifest["name"] != "farsi-subtitle":
        raise ValueError("Unexpected plugin identifier")
    mcp = json.loads((TEMPLATE / "mcp.json").read_text(encoding="utf-8"))
    if set(mcp["mcpServers"]) != EXPECTED_SERVERS:
        raise ValueError("Check provider configuration before packaging")
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if not skill.startswith("---\nname: farsi-subtitle\n"):
        raise ValueError("Unexpected skill metadata")
    skill = skill.replace("name: farsi-subtitle\n", "name: translate-subtitles\n", 1)
    entries = {
        "plugin.json": (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "mcp.json": (json.dumps(mcp, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "assets/icon.svg": (TEMPLATE / "assets" / "icon.svg").read_bytes(),
        SKILL + "/SKILL.md": skill.encode("utf-8"),
    }
    # Keep one shared skill source. Package only the approved source directories,
    # never credentials, generated files, caches, symlinks, or local settings.
    for folder, suffixes in (("references", {".md", ".json"}), ("scripts", {".py"})):
        directory = ROOT / folder
        for path in sorted(directory.rglob("*")):
            if path.is_symlink() or not path.is_file() or path.suffix not in suffixes:
                continue
            relative = path.relative_to(ROOT)
            if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
                continue
            if path.suffix == ".json" and (path.name.endswith(".local.json") or path.name == "settings.json"):
                continue
            if path.suffix == ".py":
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
            entries[SKILL + "/" + relative.as_posix()] = path.read_bytes()
    for required in ("references/translation-prompt-fa.md", "references/provider-routing.md", "scripts/srt_tools.py", "scripts/bidi_srt.py"):
        if SKILL + "/" + required not in entries:
            raise ValueError("Missing skill component: " + required)
    for name in re.findall(r"\]\((references/[^)]+)\)", skill):
        if SKILL + "/" + name not in entries:
            raise ValueError("Missing skill reference: " + name)
    target = Path(output) if output else ROOT / "dist" / f"farsi-subtitle-plugin-v{version}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x", ZIP_DEFLATED) as archive:
        for name, body in sorted(entries.items()):
            archive.writestr(name, body)
    with ZipFile(target) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(entries):
            raise ValueError("Plugin archive failed validation")
    print(target.resolve())

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", help="New ZIP file path; defaults to dist/farsi-subtitle-plugin-vVERSION.zip")
    args = p.parse_args()
    build(args.output)
