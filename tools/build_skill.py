#!/usr/bin/env python3
"""Build a platform-independent Farsi Subtitle Agent Skill archive."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

def build(output):
    target = Path(output) if output else ROOT / "dist" / f"farsi-subtitle-skill-v{VERSION}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    files = [ROOT / "SKILL.md", ROOT / "INSTALL_PROMPT.md"]
    for folder in ("references", "scripts"):
        files.extend(p for p in (ROOT / folder).rglob("*")
                     if p.is_file() and not p.is_symlink()
                     and p.suffix in ({".md", ".json"} if folder == "references" else {".py"})
                     and "__pycache__" not in p.parts
                     and not p.name.endswith(".local.json")
                     and p.name != "settings.json")
    with ZipFile(target, "x", ZIP_DEFLATED) as z:
        for path in sorted(set(files)):
            if path == ROOT / "SKILL.md":
                arcname = "farsi-subtitle/SKILL.md"
            elif path == ROOT / "INSTALL_PROMPT.md":
                arcname = "farsi-subtitle/INSTALL_PROMPT.md"
            else:
                arcname = "farsi-subtitle/" + path.relative_to(ROOT).as_posix()
            if path.suffix == ".py":
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
            z.write(path, arcname)
    with ZipFile(target) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f"Archive validation failed: {bad}")
        names = z.namelist()
        if "farsi-subtitle/SKILL.md" not in names:
            raise ValueError("SKILL.md missing from archive")
    print(target.resolve())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    build(parser.parse_args().output)
