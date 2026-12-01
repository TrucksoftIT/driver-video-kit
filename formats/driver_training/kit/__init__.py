"""Kit for the driver_training format: Nigerian roads seen from above, traffic keeping right.

roads.py holds the layouts (road drawing, lane paths, camera, highlight boxes).
vehicles.py holds the vehicle lengths (the engine draws the vehicles, by type).
Actions come from vidkit.actions; extras are the engine's callouts (vidkit.callouts,
vidkit.truck_aids for blind_spots and stopping_distance).
The full list a scene.yaml may use is in ../STYLE_GUIDE.md, "Kit vocabulary".
"""
from __future__ import annotations

from types import SimpleNamespace

from .roads import LAYOUTS
from .vehicles import LENGTHS

KIT = SimpleNamespace(
    layouts=LAYOUTS,
    vehicle_types=dict(LENGTHS),
    actions={"cruise", "follow", "brake", "stop", "change_lane", "merge", "exit"},
    extras={"arrow", "gap_bracket", "speed_tag", "tick", "cross", "blind_spots", "stopping_distance"},
)
