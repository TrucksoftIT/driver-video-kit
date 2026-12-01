"""Lesson script file: front matter plus one block per spoken line."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from vidkit.errors import VidkitError

_FIELDS = ("en", "pcm", "source")


@dataclass(frozen=True)
class Line:
    id: str
    en: str
    pcm: str
    source: str


@dataclass(frozen=True)
class Script:
    lesson: str
    title: str
    pcm_approved_by: str | None
    lines: list[Line]


def load_script(path: Path) -> Script:
    path = Path(path)
    name = path.name
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise VidkitError(f"{name} must be saved as UTF-8. Re-save it from your editor with UTF-8 encoding.")
    except OSError:
        raise VidkitError(f"Cannot read the script file {name}.")
    text = text.lstrip("﻿").replace("\r\n", "\n")

    m = re.match(r"---\n(.*?)\n---\n?(.*)\Z", text, re.S)
    if not m:
        raise VidkitError(f"{name} must start with a front matter block between --- lines.")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        raise VidkitError(f"The front matter in {name} is not valid.")
    if not isinstance(meta, dict):
        raise VidkitError(f"The front matter in {name} is not valid.")
    for key in ("lesson", "title"):
        if not str(meta.get(key) or "").strip():
            raise VidkitError(f"{name} front matter is missing '{key}'.")
    raw_approved = meta.get("pcm_approved_by")
    if raw_approved is not None and not isinstance(raw_approved, str):
        raise VidkitError(
            f"'pcm_approved_by' in {name} must be the reviewer's name written as text. "
            "Write the name of the Pidgin speaker who approved the script."
        )
    approved = (raw_approved or "").strip() or None

    lines: list[Line] = []
    seen: set[str] = set()
    for block in re.split(r"^## ", "\n" + m.group(2), flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        lid = head.strip()
        if not lid:
            raise VidkitError(f"{name} has a line block with no id after '##'.")
        if lid in seen:
            raise VidkitError(f"{name} uses the line id '{lid}' more than once.")
        seen.add(lid)
        vals: dict[str, str] = {}
        for raw in body.split("\n"):
            fm = re.match(r"(en|pcm|source):\s*(.*)$", raw)
            if fm:
                vals[fm.group(1)] = fm.group(2).strip()
        for f in _FIELDS:
            if not vals.get(f):
                raise VidkitError(f"Line '{lid}' in {name} is missing '{f}:'.")
        lines.append(Line(lid, vals["en"], vals["pcm"], vals["source"]))
    if not lines:
        raise VidkitError(f"{name} has no lines. Add at least one '## id' block.")

    return Script(str(meta["lesson"]).strip(), str(meta["title"]).strip(), approved, lines)


def assert_pcm_final_allowed(script: Script) -> None:
    if not script.pcm_approved_by:
        raise VidkitError(
            "The Pidgin script has not been approved. "
            "A Pidgin speaker must read it and put their name in 'pcm_approved_by' first."
        )
