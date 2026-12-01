"""Pronunciation table: whole-word text replacements applied before a line is voiced."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .errors import VidkitError


class _Loader(yaml.SafeLoader):
    """YAML 1.2 style booleans: only true and false. So no, yes, on and off stay words."""


_Loader.yaml_implicit_resolvers = {
    ch: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:bool"]
    for ch, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))


def load_pronunciation(path: Path) -> dict:
    """Read the table. A missing file means an empty table."""
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_Loader) or {}
    except yaml.YAMLError as e:
        raise VidkitError(f"Could not read the pronunciation file {path}: {e}") from e
    if not isinstance(data, dict):
        raise VidkitError(f"The pronunciation file {path} must list words under each language.")
    return data


def apply_pronunciation(text: str, lang: str, table: dict) -> str:
    """Replace whole words, case-sensitive. Entries like km/h match as one token."""
    raw = table.get(lang) or {}
    if not isinstance(raw, dict):
        raise VidkitError(f"The pronunciation list for '{lang}' must be a set of word: spoken pairs.")
    entries = {str(k): str(v) for k, v in raw.items()}
    # Longest first, and one pass, so a replacement is never replaced again.
    keys = sorted(entries, key=len, reverse=True)
    if not keys:
        return text
    pattern = re.compile(r"(?<![\w/])(?:" + "|".join(re.escape(k) for k in keys) + r")(?![\w/])")
    return pattern.sub(lambda m: entries[m.group(0)], text)
