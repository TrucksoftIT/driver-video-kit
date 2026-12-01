# Formats

A format is a fixed look for one family of videos. Every video in a format looks the same, so
viewers learn it once.

## Folder layout

```
formats/<name>/
  style.toml          the fixed values: size, colours, font, limits, voice
  STYLE_GUIDE.md      what the look is, what was measured, who approved it
  kit/                building blocks (roads, vehicles, labels); defines KIT
  fonts/              the font file and its licence
  examples/sample/    a short lesson (script.md and scene.yaml) that shows the look
  golden/             approved key frames (frame_25.png, frame_50.png, frame_75.png)
```

New formats are made with the `video-format-maker` skill. Check one with `vidkit golden formats/<name>`.

## Formats

(none yet)
