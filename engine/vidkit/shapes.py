"""Top-down vehicle drawings in the flat style: simple shapes, soft outlines.

Every drawing is one rigid part of a vehicle (see articulation.py), centred on the origin
and pointing along +x, in Manim frame units (metres times scale). The renderer moves and
turns each part on every frame. Parts with the same colour are joined into one path so
renders stay quick. The fill is the vehicle's style colour; the other shades come from it.
"""
from __future__ import annotations

from manim import Circle, Polygon, Rectangle, RoundedRectangle, VGroup, VMobject

from .articulation import is_articulated

VEHICLE_WIDTH = {"okada": 0.8, "keke": 1.4}
WIDE = ("truck", "tanker", "bus")
GLASS = "#2A3238"
TYRE = "#22272C"


def vehicle_width(vtype: str) -> float:
    """Drawing width in metres. The simulation uses only lengths."""
    if vtype in VEHICLE_WIDTH:
        return VEHICLE_WIDTH[vtype]
    return 2.5 if any(w in vtype for w in WIDE) else 2.0


def _rgb(hex_colour: str) -> tuple[float, float, float]:
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(rgb) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02X}" for c in rgb)


def mix(a: str, b: str, t: float) -> str:
    """Colour a moved t of the way towards colour b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex([x + (y - x) * t for x, y in zip(ra, rb)])


def shade(fill: str, t: float = 0.12) -> str:
    """A second tone of the fill: darker for light colours, lighter for dark ones."""
    r, g, b = _rgb(fill)
    light = 0.299 * r + 0.587 * g + 0.114 * b > 0.5
    return mix(fill, "#000000" if light else "#FFFFFF", t)


def outline(fill: str) -> str:
    return mix(fill, "#000000", 0.45)


class _Draw:
    """Small helper: shapes in metres, relative to the part centre, collected by colour."""

    def __init__(self, scale: float):
        self.s = scale
        self.layers: list[tuple[str, float, list[VMobject], bool]] = []

    def _layer(self, colour: str, opacity: float, stroke: bool) -> list[VMobject]:
        """Shapes are drawn in the order given; a shape joins the last path if it looks the same."""
        if self.layers:
            c, o, items, st = self.layers[-1]
            if (c, o, st) == (colour, opacity, stroke):
                return items
        items: list[VMobject] = []
        self.layers.append((colour, opacity, items, stroke))
        return items

    def box(self, x0, x1, w, colour, r=0.2, y=0.0, opacity=1.0, stroke=False):
        """A rounded box from x0 to x1 (metres along the vehicle), w wide, centred at y."""
        s = self.s
        length, width = abs(x1 - x0), w
        rr = min(r, length / 2 - 1e-3, width / 2 - 1e-3)
        if rr <= 0:
            m = Rectangle(width=length * s, height=width * s)   # fewer points than a rounded one
        else:
            m = RoundedRectangle(corner_radius=rr * s, width=length * s, height=width * s)
        m.move_to(((x0 + x1) / 2 * s, y * s, 0))
        self._layer(colour, opacity, stroke).append(m)

    def poly(self, pts, colour, round_r=0.0, opacity=1.0, stroke=False):
        s = self.s
        m = Polygon(*[(x * s, y * s, 0) for x, y in pts])
        if round_r > 0:
            m.round_corners(round_r * s)
        self._layer(colour, opacity, stroke).append(m)

    def dot(self, x, y, r, colour, stroke=False):
        m = Circle(radius=r * self.s).move_to((x * self.s, y * self.s, 0))
        self._layer(colour, 1.0, stroke).append(m)

    def group(self, edge: str) -> VGroup:
        out = VGroup()
        for colour, opacity, items, stroke in self.layers:
            flat = VMobject()
            for m in items:
                flat.append_vectorized_mobject(m)
            flat.set_fill(colour, opacity=opacity)
            flat.set_stroke(edge, width=1.2 if stroke else 0, opacity=0.9 if stroke else 0)
            out.add(flat)
        return out


def _car(d: _Draw, L: float, W: float, fill: str) -> None:
    d.box(-L / 2, L / 2, W, fill, r=0.42 * W / 2, stroke=True)
    d.box(-0.22 * L, 0.10 * L, 0.80 * W, shade(fill), r=0.25)          # roof panel
    d.box(0.10 * L, 0.27 * L, 0.80 * W, GLASS, r=0.2)                   # windscreen
    d.box(-0.33 * L, -0.24 * L, 0.74 * W, GLASS, r=0.15)                # rear window


def _cab(d: _Draw, x0: float, x1: float, W: float, fill: str) -> None:
    """A truck cab from x0 (back) to x1 (front)."""
    d.box(x0, x1, W, fill, r=0.35, stroke=True)
    n = x1 - x0
    d.box(x1 - 0.30 * n, x1 - 0.08 * n, 0.86 * W, GLASS, r=0.15)       # windscreen
    d.box(x0 + 0.10 * n, x1 - 0.38 * n, 0.70 * W, shade(fill), r=0.2)  # roof


def _ribs(d: _Draw, x0: float, x1: float, W: float, colour: str, n: int) -> None:
    gap = (x1 - x0) / (n + 1)
    for k in range(1, n + 1):
        x = x0 + k * gap
        d.box(x - 0.06, x + 0.06, W, colour, r=0.0)


def _rigid_truck(d: _Draw, L: float, W: float, fill: str) -> None:
    cab_len = min(2.4, 0.3 * L)
    _cab(d, L / 2 - cab_len, L / 2, 0.94 * W, fill)
    back = L / 2 - cab_len - 0.3
    d.box(-L / 2, back, W, shade(fill, 0.06), r=0.15, stroke=True)       # cargo box
    _ribs(d, -L / 2, back, 0.9 * W, shade(fill, 0.18), 4)


def _trailer(d: _Draw, L: float, W: float, fill: str, tanker: bool) -> None:
    if tanker:
        d.box(-L / 2, L / 2, W, shade(fill, 0.06), r=W / 2, stroke=True)   # the tank
        d.box(-L / 2 + 0.8, L / 2 - 0.8, 0.22 * W, shade(fill, 0.22), r=0.1)  # walkway on top
        for x in (-0.25 * L, 0.0, 0.25 * L):
            d.dot(x, 0.0, 0.28 * W, shade(fill, 0.16))                    # hatches
    else:
        d.box(-L / 2, L / 2, W, shade(fill, 0.06), r=0.15, stroke=True)
        _ribs(d, -L / 2, L / 2, 0.9 * W, shade(fill, 0.18), 7)


def _danfo(d: _Draw, L: float, W: float, fill: str) -> None:
    d.box(-L / 2, L / 2, W, fill, r=0.35, stroke=True)
    d.box(0.30 * L, 0.42 * L, 0.84 * W, GLASS, r=0.15)                  # windscreen
    d.box(-0.44 * L, 0.26 * L, 0.70 * W, shade(fill), r=0.2)            # roof
    for y in (0.36 * W, -0.36 * W):                                     # side stripes
        d.box(-0.46 * L, 0.28 * L, 0.08 * W, outline(fill), r=0.0, y=y)
    _ribs(d, -0.44 * L, 0.26 * L, 0.70 * W, shade(fill, 0.22), 3)


def _keke(d: _Draw, L: float, W: float, fill: str) -> None:
    d.dot(L / 2 - 0.18, 0.0, 0.16, TYRE)                                # front wheel
    d.poly([(L / 2 - 0.15, 0.22 * W), (0.10 * L, W / 2), (-L / 2, W / 2), (-L / 2, -W / 2),
            (0.10 * L, -W / 2), (L / 2 - 0.15, -0.22 * W)], fill, round_r=0.2, stroke=True)
    d.box(-0.48 * L, 0.12 * L, 0.92 * W, shade(fill, 0.16), r=0.25)    # canopy
    d.box(0.12 * L, 0.24 * L, 0.72 * W, GLASS, r=0.1)                   # windscreen


def _okada(d: _Draw, L: float, W: float, fill: str) -> None:
    d.box(0.26 * L, 0.48 * L, 0.20, TYRE, r=0.08)                       # front wheel
    d.box(-0.48 * L, -0.24 * L, 0.24, TYRE, r=0.08)                     # rear wheel
    d.box(-0.36 * L, 0.32 * L, 0.38 * W, fill, r=0.12, stroke=True)    # frame and tank
    d.box(0.22 * L, 0.26 * L, W, TYRE, r=0.03)                          # handlebar
    d.box(-0.18 * L, 0.06 * L, 0.70 * W, "#4A5560", r=0.18)            # rider's shoulders
    d.dot(-0.02 * L, 0.0, 0.24, fill, stroke=True)                      # helmet


_MADE: dict[tuple, VGroup] = {}


def part_mobject(vtype: str, part: str, length: float, fill: str, scale: float) -> VGroup:
    """One part (body, cab or trailer) of a vehicle of this type, pointing along +x. Each look
    is drawn once and copied after that (busy scenes have dozens of the same car)."""
    key = (vtype, part, round(float(length), 6), fill, round(float(scale), 9))
    if key not in _MADE:
        _MADE[key] = _draw_part(vtype, part, length, fill, scale)
    return _MADE[key].copy()


def _draw_part(vtype: str, part: str, length: float, fill: str, scale: float) -> VGroup:
    d = _Draw(scale)
    W = vehicle_width(vtype)
    if part == "cab":
        _cab(d, -length / 2, length / 2, 0.94 * W, fill)
    elif part == "trailer":
        _trailer(d, length, W, fill, tanker="tanker" in vtype)
    elif vtype == "okada":
        _okada(d, length, W, fill)
    elif vtype == "keke":
        _keke(d, length, W, fill)
    elif vtype == "danfo" or "bus" in vtype:
        _danfo(d, length, W, fill)
    elif "truck" in vtype or is_articulated(vtype):
        _rigid_truck(d, length, W, fill)
    else:
        _car(d, length, W, fill)
    return d.group(outline(fill))
