import pytest

from vidkit.errors import VidkitError
from vidkit.glossary import load_glossary


def write(tmp_path, text):
    p = tmp_path / "pidgin-terms.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_empty_file_returns_empty(tmp_path):
    assert load_glossary(write(tmp_path, "")) == {}


def test_comment_only_and_empty_list(tmp_path):
    assert load_glossary(write(tmp_path, "# nothing yet\n[]\n")) == {}


def test_loads_entries_keyed_by_term(tmp_path):
    g = load_glossary(write(tmp_path, (
        "- term: slip road\n  pcm: \"road wey dey join main road\"\n  status: approved\n  approved_by: Ada\n"
        "- term: lay-by\n  pcm: \"place to park\"\n  status: proposed\n  approved_by: null\n")))
    assert set(g) == {"slip road", "lay-by"}
    assert g["slip road"]["approved_by"] == "Ada"
    assert g["lay-by"]["status"] == "proposed"


def test_utf8_text(tmp_path):
    g = load_glossary(write(tmp_path, "- term: go\n  pcm: \"ọ̀nà\"\n  status: proposed\n"))
    assert g["go"]["pcm"] == "ọ̀nà"


def test_no_stays_a_string(tmp_path):
    g = load_glossary(write(tmp_path, "- term: no\n  pcm: no\n  status: proposed\n"))
    assert g["no"]["pcm"] == "no"


def test_duplicate_term_raises(tmp_path):
    with pytest.raises(VidkitError, match="more than once"):
        load_glossary(write(tmp_path, (
            "- {term: a, pcm: b, status: proposed}\n- {term: a, pcm: c, status: proposed}\n")))


def test_bad_status_raises(tmp_path):
    with pytest.raises(VidkitError, match="status"):
        load_glossary(write(tmp_path, "- {term: a, pcm: b, status: maybe}\n"))


def test_approved_needs_approved_by(tmp_path):
    with pytest.raises(VidkitError, match="approved_by"):
        load_glossary(write(tmp_path, "- {term: a, pcm: b, status: approved}\n"))


def test_missing_fields_raise(tmp_path):
    with pytest.raises(VidkitError, match="pcm"):
        load_glossary(write(tmp_path, "- {term: a, status: proposed}\n"))


def test_bad_yaml_and_bad_shape_raise(tmp_path):
    with pytest.raises(VidkitError):
        load_glossary(write(tmp_path, "- [unclosed\n"))
    with pytest.raises(VidkitError):
        load_glossary(write(tmp_path, "a: b\n"))
    with pytest.raises(VidkitError):
        load_glossary(write(tmp_path, "- just text\n"))


def test_missing_file_raises(tmp_path):
    with pytest.raises(VidkitError):
        load_glossary(tmp_path / "nope.yaml")
