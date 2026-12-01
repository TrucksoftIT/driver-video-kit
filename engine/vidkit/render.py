"""Builds and renders the silent Manim video for one lesson in one language.

The camera is fixed for the whole scene. A layout may give view(lanes) ->
(x centre, y centre, width) in metres; otherwise the camera fits all lane paths.
One time ValueTracker drives every vehicle: updaters look up the frame round(t * fps)
in the Trajectories. The video plays as one tracker animation per beat, so callouts
show from their beat's start until the next beat starts (the last beat: to the end).

Vehicles are drawn by shapes.py, one drawing per rigid part (articulation.py: a cab and a
trailer for articulated vehicles). Beat extras are drawn by extras.py.
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import numpy as np
from manim import ORIGIN, UL, UR, Scene as ManimScene, ValueTracker, VGroup, linear, tempconfig

from . import callouts as co
from .articulation import part_poses, parts
from .errors import VidkitError
from .extras import _on, _text, build as build_extra, place, posed
from .motion import Trajectories
from .scene import Beat, Scene
from .style import Style
from .timing import Timeline, beat_start
from .shapes import part_mobject, vehicle_width  # noqa: F401  (vehicle_width: older callers)
from .view import chunks, make_view, vehicles_in_view

FRAME_H = 8.0           # Manim frame height in units; the width follows the pixel aspect
CORNER_BUFF = 0.3
CHUNK_S = 2.0           # seconds per tracker animation; vehicles out of view drop out between chunks
CAPTION_MAX_W = 0.62   # share of the frame width a caption card may use before it wraps
CAR_LENGTH = 4.5       # metres, for a vehicle type the kit does not list


class _Plan:
    """Everything the Manim scene needs, worked out before Manim starts."""

    def __init__(self, scene: Scene, kit, style: Style, traj: Trajectories, timeline: Timeline,
                 lang: str, draft: bool, frame_w: float, frame_h: float):
        self.scene, self.kit, self.style, self.traj, self.lang, self.draft = scene, kit, style, traj, lang, draft
        self.layout = kit.layouts[scene.layout]
        self.fps = traj.fps
        self.frames = next(iter(traj.positions.values())).shape[0] if traj.positions else 0
        self.frame_w = frame_w
        self.view = make_view(self.layout, scene.lanes, frame_w, frame_h)
        self.frame_h = frame_h
        starts = sorted(((min(max(round(beat_start(timeline, b) * self.fps), 0), self.frames), i)
                         for i, b in enumerate(scene.beats)))
        self.segments: list[tuple[int, int, Beat | None]] = []
        bounds = [s for s, _ in starts] + [self.frames]
        if starts and starts[0][0] > 0:
            self.segments.append((0, starts[0][0], None))
        elif not starts:
            self.segments.append((0, self.frames, None))
        for k, (s, i) in enumerate(starts):
            self.segments.append((s, bounds[k + 1], scene.beats[i]))
        self._parts: dict[str, list] = {}

    def pos(self, vid: str, f: int) -> np.ndarray:
        if vid not in self.traj.positions:
            raise VidkitError(f"The vehicle '{vid}' is not in the scene.")
        return self.traj.positions[vid][min(max(f, 0), self.frames - 1)]

    def point(self, vid: str, f: int) -> np.ndarray:
        x, y, _ = self.pos(vid, f)
        return np.array(self.view.to_frame(x, y))

    def length(self, vid: str) -> float:
        return float(self.kit.vehicle_types.get(self.traj.types.get(vid, "car"), CAR_LENGTH))

    def part_poses(self, vid: str) -> list:
        """[(Part, (frames, 3) poses)] for the vehicle, front part first."""
        if vid not in self._parts:
            if vid not in self.traj.positions:
                raise VidkitError(f"The vehicle '{vid}' is not in the scene.")
            vtype, length = self.traj.types.get(vid, "car"), self.length(vid)
            self._parts[vid] = list(zip(parts(vtype, length), part_poses(vtype, length, self.traj.positions[vid])))
        return self._parts[vid]

    def kmh(self, vid: str, f: int) -> float:
        a, b = self.pos(vid, f), self.pos(vid, f + 1)
        if f + 1 >= self.frames:
            a, b = self.pos(vid, f - 1), self.pos(vid, f)
        return math.hypot(b[0] - a[0], b[1] - a[1]) * self.fps * 3.6


class _LessonScene(ManimScene):
    def __init__(self, plan: _Plan, **kwargs):
        self.plan = plan
        super().__init__(**kwargs)

    def frame_of(self) -> int:
        return int(round(self.clock.get_value() * self.plan.fps))

    def follow(self, mob, vid: str):
        """Keep mob's anchor point on the vehicle as it moves."""
        def update(m):
            here = self.plan.point(vid, self.frame_of())
            m.shift(here - m.anchor)
            m.anchor = here
        mob.add_updater(update)
        return mob

    def construct(self):
        p, style = self.plan, self.plan.style
        self.clock = ValueTracker(0.0)
        road = p.layout.draw(style, p.scene.lanes)
        road.scale(p.view.scale, about_point=ORIGIN).shift(np.array(p.view.to_frame(0.0, 0.0)))
        self.add(road)
        self.cars: dict[str, VGroup] = {}
        overlays = [co.draft_label(style).to_corner(UR, buff=CORNER_BUFF)] if p.draft else []
        drawn: list = []
        for f0, f1, beat in p.segments:
            shown = self.callouts(beat, f0) if beat is not None else []
            for c0, c1 in chunks(f0, f1, max(1, round(CHUNK_S * p.fps))):
                # Only the vehicles in view during this chunk are updated and drawn. Long videos
                # queue many cars upstream; drawing them all on every frame grows with length squared.
                self.clock.set_value(c0 / p.fps)
                self.remove(*drawn)
                drawn = [self.car(vid) for vid in
                         vehicles_in_view(p.traj, p.view, p.frame_w, p.frame_h, c0, c1)]
                for m in drawn:
                    m.update()
                self.add(*drawn)
                self.add(*shown, *overlays)  # re-adding keeps callouts on top of the cars
                for m in shown:
                    m.update()
                # c1 - c0 frames exactly: Manim draws at 0, 1/fps, ... below run_time.
                run = (c1 - c0 - 0.5) / p.fps
                self.play(self.clock.animate.set_value(c0 / p.fps + run), run_time=run, rate_func=linear)
            self.clock.set_value(f1 / p.fps)
            for m in shown:
                m.clear_updaters()
            self.remove(*shown)

    def car(self, vid: str) -> VGroup:
        """The vehicle's drawing (one piece per part), made once and kept for later chunks."""
        if vid in self.cars:
            return self.cars[vid]
        p, style = self.plan, self.plan.style
        vtype = p.traj.types.get(vid, "car")
        name = p.traj.colours.get(vid, "")
        fill = style.colours.get(name) or style.colours.get("traffic_1", "#DDDDDD")
        mob = VGroup()
        for part, arr in p.part_poses(vid):
            piece = posed(part_mobject(vtype, part.name, part.length, fill, p.view.scale))

            def update(m, arr=arr):
                x, y, h = arr[min(max(self.frame_of(), 0), len(arr) - 1)]
                place(m, p.view, x, y, h)
            piece.add_updater(update)
            mob.add(piece)
        self.cars[vid] = mob
        return mob

    def callouts(self, beat: Beat, f: int) -> list:
        p, style, lang, out = self.plan, self.plan.style, self.plan.lang, []
        self.stack: dict[str, int] = {}
        try:
            if beat.caption:
                card = co.caption_card(_text(beat.caption, lang), style, CAPTION_MAX_W * p.frame_w)
                out.append(card.to_corner(UL, buff=CORNER_BUFF))
            if beat.highlight:
                x0, y0, x1, y1 = p.layout.highlights[beat.highlight]
                a, b = p.view.to_frame(x0, y0), p.view.to_frame(x1, y1)
                out.append(co.highlight_box((a[0], a[1], b[0], b[1]), style))
            for t in beat.tags:
                vid = _on(t)
                tag = co.pointer_tag(_text(t.get("text"), lang), p.point(vid, f), style, self.rise(vid))
                out.append(self.follow(tag, vid))
            for e in beat.extras:
                out.append(self.extra(e, f))
        except (VidkitError, ValueError, TypeError, KeyError) as e:
            raise VidkitError(f"Beat on line '{beat.line}' could not be drawn: {e}") from e
        return out

    def rise(self, vid: str) -> float:
        """Each further tag on the same vehicle sits above the one before."""
        level = self.stack.get(vid, 0)
        self.stack[vid] = level + 1
        return co.TAG_RISE + level * co.TAG_STEP

    def extra(self, e: dict, f: int):
        return build_extra(self, e, f)


def render_silent(*, scene: Scene, kit, style: Style, traj: Trajectories, timeline: Timeline,
                  lang: str, draft: bool, work_dir: Path, out: Path) -> Path:
    """Render the silent video to out. Manim's media go to work_dir, which is removed after."""
    width, height = (style.draft_width, style.draft_height) if draft else (style.width, style.height)
    frame_w = FRAME_H * width / height
    co.font_family(style)  # fails early with a plain message if the font is missing
    plan = _Plan(scene, kit, style, traj, timeline, lang, draft, frame_w, FRAME_H)
    if plan.frames == 0:
        raise VidkitError("The lesson has no frames to render.")
    work_dir = Path(work_dir)
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)
    opts = {"pixel_width": width, "pixel_height": height, "frame_rate": traj.fps,
            "frame_height": FRAME_H, "frame_width": frame_w, "media_dir": str(work_dir),
            "disable_caching": True, "preview": False, "renderer": "cairo", "output_file": "silent",
            "format": "mp4", "verbosity": "ERROR", "progress_bar": "none",
            # A fast, near-lossless middle file: mux encodes the final video from it.
            "video_encoder_options": {"preset": "ultrafast", "crf": "12"},
            "background_color": style.colours.get("verge", "#5E8C3E")}
    with tempconfig(opts):
        lesson = _LessonScene(plan)
        lesson.render()
        movie = Path(lesson.renderer.file_writer.movie_file_path)
    if not movie.is_file():
        raise VidkitError(f"Manim did not write the {lang} video.")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(movie), str(out))
    shutil.rmtree(work_dir, ignore_errors=True)
    return out
