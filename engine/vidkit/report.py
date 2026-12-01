"""check-report.md: the problems found while rendering a lesson, warnings, and the files written."""
from __future__ import annotations

from pathlib import Path

from .checker import Problem


def write_report(path: Path, lesson: str, problems: list[Problem], outputs: list[Path],
                 warnings: list[Problem] | None = None) -> Path:
    lines = [f"# Check report: {lesson}", "", "## Problems", ""]
    if problems:
        lines += [f"- {p.where}: {p.message}" for p in problems]
    else:
        lines.append("No problems found.")
    if warnings:
        lines += ["", "## Warnings", ""]
        lines += [f"- Warning: {w.where}: {w.message}" for w in warnings]
    lines += ["", "## Files written", ""]
    lines += [f"- {Path(o).name}" for o in outputs] or ["None."]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return path
