"""The kit contract: what a format's kit must offer, and how to load it."""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from .errors import VidkitError

if TYPE_CHECKING:  # Path2D comes from geometry.py in a later task.
    from .geometry import Path2D
    from .style import Style


class Layout(Protocol):
    lane_counts: set[int]
    starts: set[str]
    highlights: dict[str, tuple[float, float, float, float]]

    def lane_paths(self, lanes: int) -> "dict[str, Path2D]": ...

    def draw(self, style: "Style", lanes: int): ...


class Kit(Protocol):
    layouts: dict[str, Layout]
    vehicle_types: dict[str, float]  # type -> length in metres
    actions: set[str]
    extras: set[str]


def load_kit(format_dir: Path) -> Kit:
    format_dir = Path(format_dir)
    for candidate in (format_dir / "kit" / "__init__.py", format_dir / "kit.py"):
        if candidate.is_file():
            break
    else:
        raise VidkitError(f"No kit found in {format_dir}. Add kit.py or a kit folder.")
    is_pkg = candidate.name == "__init__.py"
    safe = re.sub(r"\W", "_", format_dir.resolve().name)
    name = f"vidkit_kit_{safe}"
    spec = importlib.util.spec_from_file_location(
        name, candidate, submodule_search_locations=[str(candidate.parent)] if is_pkg else None)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException as e:
        for key in [k for k in sys.modules if k == name or k.startswith(name + ".")]:
            del sys.modules[key]
        if isinstance(e, VidkitError):
            raise
        if not isinstance(e, Exception):
            raise
        raise VidkitError(f"The kit in {format_dir} could not be loaded: {e}") from e
    if not hasattr(module, "KIT"):
        raise VidkitError(f"The kit file {candidate.name} must define KIT.")
    return module.KIT
