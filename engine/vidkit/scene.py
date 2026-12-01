"""Scene list (scene.yaml): the moving picture of one lesson, beat by beat."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .errors import VidkitError

EXTRA_KEYS = ("arrow", "gap_bracket", "speed_tag", "tick", "cross", "blind_spots", "stopping_distance")
_BEAT_KEYS = {"line", "at", "actions", "caption", "tag", "tags", "highlight", *EXTRA_KEYS}
_DENSITIES = ("light", "medium", "heavy")


@dataclass
class VehicleSpec:
    id: str
    type: str
    colour: str
    start: str
    lane: int | None


@dataclass
class TrafficSpec:
    density: str
    speed_kmh: float
    seed: int
    courtesy: bool = True   # lane 1 traffic eases off to let a merging vehicle in (scene: courtesy: on|off)


@dataclass
class Beat:
    line: str
    at: float
    actions: list[dict]
    caption: dict[str, str] | None
    tags: list[dict]
    highlight: str | None
    extras: list[dict] = field(default_factory=list)


@dataclass
class Scene:
    title: str
    format: str
    layout: str
    lanes: int
    vehicles: list[VehicleSpec]
    traffic: TrafficSpec | None
    beats: list[Beat]


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _dicts(value, where: str, key: str) -> list[dict]:
    items = _as_list(value)
    for item in items:
        if not isinstance(item, dict):
            raise VidkitError(f"{where}: '{key}' must be a mapping or a list of mappings.")
    return items


def _fix_on(d: dict) -> dict:
    """YAML reads an unquoted 'on' key as True. Treat it as 'on'."""
    return {("on" if k is True else k): v for k, v in d.items()}


def _num(kind, value, field_name: str, where: str):
    try:
        return kind(value)
    except (ValueError, TypeError):
        what = "a whole number" if kind is int else "a number"
        raise VidkitError(f"{where}: '{field_name}' must be {what}, not '{value}'.") from None


def _on_off(value, field_name: str, where: str) -> bool:
    """YAML reads unquoted on and off as True and False; quoted "on" and "off" work too."""
    if isinstance(value, bool):
        return value
    if str(value).strip().lower() in ("on", "off"):
        return str(value).strip().lower() == "on"
    raise VidkitError(f"{where}: '{field_name}' must be on or off, not '{value}'.")


def _need(d: dict, key: str, where: str):
    if key not in d:
        raise VidkitError(f"{where} is missing '{key}'.")
    return d[key]


def load_scene(path: Path) -> Scene:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise VidkitError(f"{path.name} must be saved as UTF-8.")
    except OSError:
        raise VidkitError(f"Cannot read the scene file {path.name}.")
    except yaml.YAMLError as e:
        raise VidkitError(f"{path.name} could not be read: {e}")
    if not isinstance(data, dict):
        raise VidkitError(f"{path.name} must hold a mapping at the top level.")

    vehicles: list[VehicleSpec] = []
    traffic: TrafficSpec | None = None
    for i, item in enumerate(_as_list(data.get("vehicles")), 1):
        if not isinstance(item, dict):
            raise VidkitError(f"vehicle {i} must be a mapping.")
        if "traffic" in item:
            if traffic is not None:
                raise VidkitError("Only one traffic item is allowed in vehicles.")
            if item["traffic"] not in _DENSITIES:
                raise VidkitError(f"traffic must be one of light, medium or heavy, not '{item['traffic']}'.")
            traffic = TrafficSpec(item["traffic"], _num(float, _need(item, "speed_kmh", "traffic item"), "speed_kmh", "traffic item"),
                                  _num(int, _need(item, "seed", "traffic item"), "seed", "traffic item"),
                                  _on_off(item.get("courtesy", True), "courtesy", "traffic item"))
        else:
            where = f"vehicle {i}"
            vehicles.append(VehicleSpec(
                id=str(_need(item, "id", where)), type=str(_need(item, "type", where)),
                colour=str(item.get("colour", "traffic_1")), start=str(_need(item, "start", where)),
                lane=item.get("lane")))

    beats: list[Beat] = []
    for n, b in enumerate(_as_list(data.get("beats")), 1):
        if not isinstance(b, dict):
            raise VidkitError(f"beat {n} must be a mapping.")
        where = f"beat {n}"
        unknown = sorted(set(b) - _BEAT_KEYS)
        if unknown:
            raise VidkitError(f"{where} has an unknown key '{unknown[0]}'. Check the spelling.")
        extras: list[dict] = []
        for key in EXTRA_KEYS:
            for e in _dicts(b.get(key), where, key):
                extras.append({**_fix_on(e), "type": key})
        caption = b.get("caption")
        if caption is not None and not isinstance(caption, dict):
            raise VidkitError(f"{where}: 'caption' needs en and pcm.")
        beats.append(Beat(
            line=str(_need(b, "line", where)), at=_num(float, b.get("at", 0.0), "at", f"{where} ({b.get('line')})"),
            actions=_dicts(b.get("actions"), where, "actions"), caption=caption,
            tags=[_fix_on(t) for t in _dicts(b.get("tag", b.get("tags")), where, "tag")],
            highlight=b.get("highlight"), extras=extras))

    return Scene(title=str(data.get("title", "")), format=str(_need(data, "format", "scene")),
                 layout=str(_need(data, "layout", "scene")), lanes=_num(int, _need(data, "lanes", "scene"), "lanes", "scene"),
                 vehicles=vehicles, traffic=traffic, beats=beats)
