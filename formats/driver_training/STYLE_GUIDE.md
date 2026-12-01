# Driver training: style guide

Made from a reference reel the owner pointed to (a top-down road animation about slip roads). Style only.
No assets were copied: no frames, footage, fonts, logos, music or voices from the reel are in this folder.

## Purpose
Short driver training videos for the company's driver learning app. Audience: the company's truck drivers
in Nigeria (traffic drives on the right, FRSC Highway Code). Shape: wide (16:9), 1920x1080, drafts
1280x720. Languages: English and Nigerian Pidgin (every video renders in both).

## What the reference is
The owner chose not to download the reel. The format was made from three low-resolution stills of it
(162x288 pixels, from a 9:16 vertical video), kept in `study/reference/` on the building PC only. That
folder is git-ignored and never shipped. Because of that:

- **Colours are measured** from the stills with Pillow (most common pixel in a small area). At this
  resolution thin lines and small shapes blend with what is around them, so the exact shade of a thin
  line is an estimate.
- **Positions, sizes and pacing are estimates.** The stills are vertical (road running up the screen).
  This format turns the road on its side: it runs left to right across the wide frame.
- There is no video, so cut times and caption timing were not measured. Pacing is an estimate.

## Colours
| Name | Hex | Measured from the stills | Where it is used |
|---|---|---|---|
| road | #7D848C | measured: #7D848C (tarmac, all three stills) | tarmac of every road and slip road |
| verge | #B3C58B | measured: #B3C58B (grass) | background (the engine fills the frame with it) |
| line | #F2F4F5 | estimate: brightest line pixel #D8DFE7 (thin line blended with the grey) | lane lines and edge lines |
| tree | #87A162 | measured: #87A162 (tree centre) | round trees on the verge |
| tree_light | #9DB878 | estimate: lighter top of the trees | small highlight on each tree |
| hero | #EE873A | measured: #EE873A (centre of the orange car) | the one hero vehicle |
| traffic_1 | #F4F3EE | measured: #F6F5F0 / #EFF3F4 (white cars) | white traffic; about half of background traffic |
| traffic_2 | #2E3940 | measured: #233039 to #4E5B64 (dark cars) | dark traffic; about a quarter of background traffic |
| traffic_3 | #B4BAC0 | estimate: silver cars, between #A4A6A5 and #CDCDCD | light grey traffic; about a quarter of background traffic |
| card | #F5F2EB | measured: #F5F2EB (caption card) | caption card and tag fill |
| card_text, text | #363B3E | measured: #363B3E (caption text) | all callout text |
| callout | #F5F2EB | estimate: same cream as the card | pointer lines and arrows |
| highlight | #E3C07A | estimate: dashed tan box; its pixels read #AAA297 to #B7B3AA, blended with the road | dashed highlight box and its light tint |

The engine's own defaults stay for `good` (tick, #2FA84F), `bad` (cross, #D93A3A) and `draft` (#D93A3A).
`blind_spot` (the zones) uses the `bad` red, clear see-through red with a solid red outline; `stopping`
(the bar) uses the `callout` cream.
Neither is in the reel; both were added at the owner's request (1 Dec 2026).

## Layout (estimates)
Positions, sizes and pacing below are estimates from the stills. They are not measured.

- Camera: fixed for the whole video, looking straight down. 80 m of road across the frame (estimate). A car
  is about 5.6% of the frame width and a 16.5 m articulated truck about 20%. The reel shows about 46 m. It was
  64 m in the first pilot; it was widened (1 Dec 2026) so a truck can join a highway at 70 km/h on screen.
- Road: grey tarmac, solid white edge lines with a strip of tarmac outside them, short white dashes
  between lanes, shorter and closer dashes between lane 1 and a slip road lane. Green verge with round
  darker trees (fixed places, the same in every video).
- Caption: one cream card with dark bold text, top left (estimate). The engine sets its text size; it was
  made larger for phones (1 Dec 2026). A caption too wide for 62% of the frame goes on two lines.
- Tags: small cream labels with a thin line to the vehicle (estimate). In the reel the tag sits beside the
  vehicle; the engine puts it above.
- Highlight box: dashed tan outline with a light see-through tan tint inside (estimate). The reel darkens
  the inside of the box instead.
- Vehicles: flat top-down shapes with soft outlines, drawn by the engine by type (see Vehicle types).
  Background traffic is white, dark grey or light grey, picked per vehicle from the scene's seed.
- Pacing: one caption per spoken line, changing when the line starts (estimate).
- Font: Inter Bold (SIL Open Font License, `assets/fonts/OFL.txt`), the free font closest to the reel's
  plain rounded sans. The engine draws all text in this one font file.

Known gaps against the reel (engine owned): tags sit above the vehicle, not beside it; the highlight box is
tinted, not darkened.

## Building blocks
- `kit/roads.py`: the three layouts below (road drawing, lane paths, camera, highlight boxes).
- `kit/vehicles.py`: vehicle lengths. The engine draws the vehicles by type (`vidkit/shapes.py`); an
  articulated truck or tanker is a cab and a trailer that follows the cab's path (`vidkit/articulation.py`).
- `kit/__init__.py`: the `KIT` the engine loads.
- Callouts (caption, tag, highlight, arrow, gap bracket, speed tag, tick, cross, blind spots, stopping
  distance) are the engine's.

## Kit vocabulary
Use only the words in this section in a `scene.yaml`. Units are metres and km/h. Traffic drives on the
right and travels left to right across the screen; lane 1 is the bottom lane, next to the verge.

### Layouts
| Layout | Lanes | Starts | Highlights | Paths |
|---|---|---|---|---|
| `straight_road` | 2 or 3 | `left_edge` | `lane_1_ahead`, `lane_2_ahead` | `lane_1` .. `lane_n` |
| `straight_road_with_slip_road` | 2 or 3 | `left_edge`, `slip_road` | `merge_zone`, `slip_road_end` | lanes + `slip_road` |
| `straight_road_with_exit_slip` | 2 or 3 | `left_edge` | `exit_zone`, `exit_bend` | lanes + `exit` |

- `straight_road`: a straight road. `lane_1_ahead` and `lane_2_ahead` box a stretch of that lane on the
  right half of the screen.
- `straight_road_with_slip_road` (join): a slip road comes in from the bottom left, bends, and runs beside
  lane 1 as an extra lane for 58 m (most of the screen width), then tapers into lane 1 just past the right
  edge. `merge_zone` boxes the extra lane and lane 1 where joining is possible. `slip_road_end` boxes the end
  of the extra lane. A vehicle that starts on `slip_road` stops at the end of it unless it has a `merge`
  action.
- `straight_road_with_exit_slip` (leave): an extra lane opens beside lane 1, then bends away to the bottom
  right. `exit_zone` boxes the extra lane and lane 1. `exit_bend` boxes the bend. A vehicle in lane 1 with
  an `exit` action moves into the exit lane, then follows the bend off screen.

Starts: `left_edge` puts the vehicle at the left of the screen in its `lane:` (default 1). `slip_road`
puts it at the start of the slip road, just off screen at the bottom left.

### Vehicle types
| Type | Length | Width (engine) | How it is drawn |
|---|---|---|---|
| `car` | 4.5 m | 2.0 m | windscreen, roof panel, rear window |
| `rigid_truck` | 9 m | 2.5 m | cab and cargo box |
| `articulated_truck` | 16.5 m | 2.5 m | cab and box trailer; the trailer bends behind the cab |
| `tanker` | 16.5 m | 2.5 m | cab and round-ended tank trailer; bends like the articulated truck |
| `danfo` | 6 m | 2.0 m | minibus with roof stripes |
| `okada` | 2 m | 0.8 m | motorbike with a rider |
| `keke` | 3 m | 1.4 m | tricycle with a canopy |

Background traffic (`- traffic: light | medium | heavy`, with `speed_kmh` and `seed`) is always cars, in a
mix of white, dark grey and light grey. The same seed always gives the same cars and colours. The traffic
item may also have `courtesy: on` (the default) or `courtesy: off`; see Actions.

### Colour roles
`hero` (orange, exactly one vehicle, id `hero`), `traffic_1` (white, the default), `traffic_2` (dark),
`traffic_3` (silver).

### Actions
Each action goes under a beat's `actions:` as `- vehicle: <id>` and `do: <action>`, plus its settings.
| Action | Settings (default) | What it does |
|---|---|---|
| `cruise` | `speed_kmh` (the vehicle's own speed) | drive on at that speed |
| `follow` | `headway_s` (1.5) | keep this time gap to the vehicle ahead |
| `brake` | `to_kmh` (0), `decel` (3.0 m/s2) | slow down to that speed |
| `stop` | none | brake to a stop |
| `change_lane` | `to` (a lane number, needed) | move one lane at a time to that lane when it is safe |
| `merge` | none | from `slip_road`: join lane 1 inside the merge zone when there is a safe gap |
| `exit` | none | from lane 1: move into the exit and leave (exit layout only) |

A sideways move takes about 2 seconds. A merging vehicle fits in like a careful driver: near the merge
zone it drops in behind the lane 1 vehicle ahead of it. With `courtesy: on` (the default) the lane 1 vehicle
behind it also eases off a little (a comfortable brake, never harder) while the merging vehicle keeps a fair
speed. An articulated truck cruising at 70 km/h joins 70 km/h light or medium traffic on screen (medium
traffic really flows at about 50 km/h, so the truck matches that). A vehicle that is slow, or already
stopped at the end of the slip road, gets no help: in busy traffic it waits there until a gap comes. Use
`courtesy: off` for a lesson where nobody lets the truck in (for example "do not expect to be let in"):
then the truck only joins a gap that is already big enough. Give a merging vehicle its `merge` action while
it is still on the curve of the slip road, or earlier: a merge given when the truck is already beside lane 1
may run out of road. `vidkit check` prints a warning when a merge, lane change or exit does not finish
before the video ends in the estimated English or Pidgin timing (warnings do not stop the check).

### Extras
Each goes on a beat by its name. Text always needs both `en:` and `pcm:`.
| Extra | Settings (default) |
|---|---|
| `arrow` | `on` (hero), `dx`, `dy` metres from the vehicle (20, 0), `label` |
| `gap_bracket` | `a` (hero), `b` (needed), `label` |
| `speed_tag` | `on` (hero), `kmh` (the vehicle's speed when the beat starts) |
| `tick` | `on` (hero), or `at: [x, y]` in metres |
| `cross` | `on` (hero), or `at: [x, y]` in metres |
| `blind_spots` | `on` (needed), `label` |
| `stopping_distance` | `on` (needed), `metres` (needed, above 0), `label` (needed) |

- `blind_spots`: four simple, even, clear red zones: in front of the cab, behind the trailer, and along
  both sides about one lane deep (the right, passenger side zone runs the whole length of the truck as one
  piece). They move and bend with the cab and trailer, and are cut off at the road edge, so they never
  show on the verge: a truck in lane 1 shows no right-side zone, and a truck in the top lane no left-side
  zone. Put the truck in a middle lane to show both sides. The sizes are an illustration only, scaled to
  the vehicle. Any facts about blind spots must come from the lesson content, in the script and label.
- `stopping_distance`: a cream bar from the front of the vehicle, exactly `metres` long on the road, with
  its label. There is no built-in formula: the number must come from the lesson content. If the lesson
  content gives no number, do not use this extra.

Each beat may also have one `caption` (en 7 words, pcm 9 words at most), up to two `tag`s (on a vehicle,
en 3 words, pcm 4 words at most) and one `highlight` from its layout.

### Example
`examples/sample/` (script.md and scene.yaml): the orange articulated truck joins 70 km/h light traffic
from the slip road, one idea per beat: a caption per line, a tag on the danfo, then the `merge_zone`
highlight while the truck joins. `examples/truck_aids/`: an articulated truck on a straight road with
`stopping_distance` (its 20 m is a made-up sample, not a fact) and then `blind_spots` (truck in lane 2 of 3,
a car in its right-side zone). Both show the look
only and make no road-rule claims.

## Approval
Approved by: Samuel Sholarin
Date: 1 December 2026

Do not save golden frames until this section is filled in.
