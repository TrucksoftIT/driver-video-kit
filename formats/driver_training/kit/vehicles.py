"""Vehicle types of the driver_training format: their lengths in metres.

The engine draws every vehicle by its type (vidkit.shapes) and sets its width
(vidkit.shapes.vehicle_width): car (windscreen, roof, rear window), rigid_truck (cab and
cargo box), articulated_truck and tanker (a cab and a trailer that bends behind it, see
vidkit.articulation), danfo (minibus with roof stripes), keke (tricycle with a canopy) and
okada (motorbike with a rider). Widths: the trucks and the tanker 2.5 m, car and danfo
2.0 m, keke 1.4 m, okada 0.8 m. A kit cannot supply its own vehicle shapes, so only the
lengths live here. The simulation spaces every vehicle by its full length.
"""
from __future__ import annotations

LENGTHS: dict[str, float] = {
    "car": 4.5,
    "rigid_truck": 9.0,
    "articulated_truck": 16.5,
    "tanker": 16.5,    # articulated: cab and tank trailer
    "danfo": 6.0,      # minibus
    "okada": 2.0,      # motorcycle taxi
    "keke": 3.0,       # tricycle taxi
}
