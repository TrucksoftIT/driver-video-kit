import json
import subprocess
from pathlib import Path

import pytest

from vidkit.errors import VidkitError


def _hex_close(hex_a: str, hex_b: str, tol: int = 10) -> bool:
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    return all(abs(x - y) <= tol for x, y in zip(a, b))


@pytest.fixture(scope="module")
def three_colour_video(tmp_path_factory) -> Path:
    """6 seconds: red for 2 s, blue for 2 s, green for 2 s. The folder name has a space."""
    folder = tmp_path_factory.mktemp("ref video")
    out = folder / "three colours.mp4"
    graph = ("color=c=red:s=320x240:d=2:r=25[a];color=c=blue:s=320x240:d=2:r=25[b];"
             "color=c=green:s=320x240:d=2:r=25[c];[a][b][c]concat=n=3:v=1:a=0[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-filter_complex", graph, "-map", "[v]",
                    "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def test_measure_finds_cuts_colours_and_files(three_colour_video, tmp_path):
    from vidkit.measure import measure
    out_dir = tmp_path / "out dir"
    result = measure(three_colour_video, out_dir)
    assert abs(result["duration"] - 6.0) < 0.2
    assert (result["width"], result["height"]) == (320, 240)
    assert len(result["cuts"]) == 2
    assert abs(result["cuts"][0] - 2.0) <= 0.1 and abs(result["cuts"][1] - 4.0) <= 0.1
    palette = result["palette"]
    assert 1 <= len(palette) <= 8
    assert palette == sorted(palette, key=lambda c: -c["share"])
    for want in ("#ff0000", "#0000ff", "#008000"):
        assert any(_hex_close(c["hex"], want) for c in palette), (want, palette)
    assert abs(sum(c["share"] for c in palette) - 1.0) < 0.01
    assert (out_dir / "sheet.png").is_file()
    assert len(list((out_dir / "frames").glob("*.png"))) >= 8  # about 1 a second plus one per cut
    assert json.loads((out_dir / "measure.json").read_text(encoding="utf-8")) == result


def test_measure_missing_video_is_a_plain_error(tmp_path):
    from vidkit.measure import measure
    with pytest.raises(VidkitError, match="not found"):
        measure(tmp_path / "nope.mp4", tmp_path / "out")


def test_side_by_side_makes_a_sheet(three_colour_video, tmp_path):
    from PIL import Image

    from vidkit.measure import measure, side_by_side
    measure(three_colour_video, tmp_path / "a")
    ref = sorted((tmp_path / "a" / "frames").glob("*.png"))[:3]
    out = side_by_side(ref, ref[:2], tmp_path / "cmp" / "side.png")
    assert out.is_file()
    with Image.open(out) as im:
        assert im.width > im.height * 0.5 and im.height > 100


def test_measure_cli(three_colour_video, tmp_path, capsys):
    from vidkit.cli import main
    assert main(["measure", str(three_colour_video), "--out", str(tmp_path / "o")]) == 0
    assert (tmp_path / "o" / "measure.json").is_file()
    assert "cuts" in capsys.readouterr().out


def test_frames_are_named_by_time_and_compare_picks_them_in_order(three_colour_video, tmp_path):
    from vidkit.measure import measure, pick_frames
    measure(three_colour_video, tmp_path / "m")
    picked = pick_frames(tmp_path / "m" / "frames", 100)
    times = [float(p.name.split("_")[1].removesuffix(".png").removesuffix("_cut")) for p in picked]
    assert times == sorted(times)
    assert any(p.name.endswith("_cut.png") for p in picked)
    # a cut frame sits between the whole-second frames around it, not before all of them
    first_cut = next(i for i, p in enumerate(picked) if p.name.endswith("_cut.png"))
    assert first_cut > 0
    few = pick_frames(tmp_path / "m" / "frames", 4)
    assert len(few) == 4 and [p.name for p in few] == sorted(p.name for p in few)


def test_max_cuts_keeps_the_earliest_and_says_what_was_skipped(three_colour_video, tmp_path, capsys):
    from vidkit.cli import main
    from vidkit.measure import measure
    result = measure(three_colour_video, tmp_path / "m", max_cuts=1)
    assert len(list((tmp_path / "m" / "frames").glob("*_cut.png"))) == 1
    assert (tmp_path / "m" / "frames" / "t_0002.00_cut.png").is_file() or \
        list((tmp_path / "m" / "frames").glob("t_0002.0*_cut.png"))
    assert len(result["cuts"]) == 2 and result["cuts_skipped"] == 1
    assert main(["measure", str(three_colour_video), "--out", str(tmp_path / "n"), "--max-cuts", "1"]) == 0
    out = capsys.readouterr().out
    assert "skipped 1 cuts" in out
