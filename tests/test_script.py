from pathlib import Path

import pytest

from vidkit.errors import VidkitError
from vidkit.script import Line, Script, assert_pcm_final_allowed, load_script

FIXTURE = Path(__file__).parent / "fixtures" / "lesson_ok" / "script.md"

HEAD = "---\nlesson: l\ntitle: T\npcm_approved_by:\n---\n"


def write(tmp_path, text):
    p = tmp_path / "script.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_fixture_parses():
    s = load_script(FIXTURE)
    assert s.lesson == "joining-the-expressway"
    assert s.title == "Joining the expressway safely"
    assert len(s.lines) >= 1
    first = s.lines[0]
    assert first == Line(
        id="hook",
        en="Stopping at the end of the slip road is dangerous.",
        pcm="To stop for end of slip road dey dangerous.",
        source="key point 1",
    )
    assert s.pcm_approved_by is None


def test_missing_pcm_names_line(tmp_path):
    p = write(tmp_path, HEAD + "## hook\nen: Hi.\nsource: x\n")
    with pytest.raises(VidkitError) as e:
        load_script(p)
    assert "hook" in str(e.value) and "pcm" in str(e.value)


def test_missing_source_names_line(tmp_path):
    p = write(tmp_path, HEAD + "## hook\nen: Hi.\npcm: Hi o.\n")
    with pytest.raises(VidkitError) as e:
        load_script(p)
    assert "hook" in str(e.value) and "source" in str(e.value)


def test_duplicate_ids_raise(tmp_path):
    block = "## a\nen: x\npcm: y\nsource: z\n"
    with pytest.raises(VidkitError, match="a"):
        load_script(write(tmp_path, HEAD + block + block))


def test_missing_front_matter_keys_raise(tmp_path):
    with pytest.raises(VidkitError, match="title"):
        load_script(write(tmp_path, "---\nlesson: l\n---\n## a\nen: x\npcm: y\nsource: z\n"))
    with pytest.raises(VidkitError):
        load_script(write(tmp_path, "## a\nen: x\npcm: y\nsource: z\n"))


def test_no_lines_raises(tmp_path):
    with pytest.raises(VidkitError):
        load_script(write(tmp_path, HEAD))


def test_empty_approval_blocks_pcm_final():
    s = load_script(FIXTURE)
    with pytest.raises(VidkitError, match="Pidgin speaker"):
        assert_pcm_final_allowed(s)


def test_whitespace_approval_is_none(tmp_path):
    p = write(tmp_path, HEAD.replace("pcm_approved_by:", "pcm_approved_by: '   '") + "## a\nen: x\npcm: y\nsource: z\n")
    assert load_script(p).pcm_approved_by is None


def test_filled_approval_passes(tmp_path):
    p = write(tmp_path, HEAD.replace("pcm_approved_by:", "pcm_approved_by: Chidi O.") + "## a\nen: x\npcm: y\nsource: z\n")
    s = load_script(p)
    assert s.pcm_approved_by == "Chidi O."
    assert_pcm_final_allowed(s)


def test_naira_roundtrip(tmp_path):
    p = write(tmp_path, HEAD + "## fine\nen: The fine is ₦5,000.\npcm: Dem go fine you ₦5,000.\nsource: s ₦\n")
    s = load_script(p)
    assert "₦5,000" in s.lines[0].en and "₦5,000" in s.lines[0].pcm


def test_non_utf8_file_raises(tmp_path):
    p = tmp_path / "script.md"
    p.write_bytes((HEAD + "## a\nen: caf\xe9\npcm: y\nsource: z\n").encode("latin-1"))
    with pytest.raises(VidkitError, match="UTF-8") as e:
        load_script(p)
    assert "script.md" in str(e.value)


@pytest.mark.parametrize("val", ["yes", "0", "No", "[a, b]", "12"])
def test_non_string_approval_raises(tmp_path, val):
    p = write(tmp_path, HEAD.replace("pcm_approved_by:", f"pcm_approved_by: {val}") + "## a\nen: x\npcm: y\nsource: z\n")
    with pytest.raises(VidkitError, match="reviewer") as e:
        load_script(p)
    assert "script.md" in str(e.value)
