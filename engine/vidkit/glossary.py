"""Pidgin glossary: terms the colleague's lessons use, with the reviewer's approval."""
from __future__ import annotations

from pathlib import Path

import yaml

from .errors import VidkitError
from .pronounce import _Loader

STATUSES = ("approved", "proposed")


def load_glossary(path: Path) -> dict[str, dict]:
    """Read the glossary into {term: entry}. An empty file gives {}."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise VidkitError(f"{path.name} must be saved as UTF-8.")
    except OSError:
        raise VidkitError(f"Cannot read the glossary file {path}.")
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as e:
        raise VidkitError(f"Could not read the glossary {path.name}: {e}") from e
    if data is None:
        return {}
    if not isinstance(data, list):
        raise VidkitError(f"{path.name} must be a list of entries, each starting with '- term:'.")
    out: dict[str, dict] = {}
    for i, e in enumerate(data, 1):
        if not isinstance(e, dict):
            raise VidkitError(f"Entry {i} in {path.name} must have term, pcm and status.")
        term = str(e.get("term") or "").strip()
        if not term:
            raise VidkitError(f"Entry {i} in {path.name} is missing 'term'.")
        if not str(e.get("pcm") or "").strip():
            raise VidkitError(f"The term '{term}' in {path.name} is missing 'pcm'.")
        if e.get("status") not in STATUSES:
            raise VidkitError(f"The term '{term}' in {path.name} needs status: approved or proposed.")
        by = e.get("approved_by")
        if e["status"] == "approved" and not (isinstance(by, str) and by.strip()):
            raise VidkitError(f"The approved term '{term}' in {path.name} needs approved_by (the reviewer's name).")
        if term in out:
            raise VidkitError(f"The term '{term}' appears more than once in {path.name}.")
        out[term] = {"term": term, "pcm": str(e["pcm"]).strip(), "status": e["status"],
                     "approved_by": by.strip() if isinstance(by, str) else None}
    return out
