import shutil

import pytest

from vidkit.cli import add_command, main
from vidkit.errors import VidkitError
from vidkit.tools import require_tool


def test_require_tool_missing_ffmpeg_says_how_to_install(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n: None)
    with pytest.raises(VidkitError, match="winget install Gyan.FFmpeg"):
        require_tool("ffmpeg")


def test_require_tool_unknown_tool_still_plain(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n: None)
    with pytest.raises(VidkitError, match="nothing-here was not found"):
        require_tool("nothing-here")


def test_require_tool_returns_path(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda n: "C:/bin/ffmpeg.exe")
    assert str(require_tool("ffmpeg")).endswith("ffmpeg.exe")


def _raise(_args):
    raise VidkitError("boom")


def test_cli_turns_vidkit_error_into_exit_1(capsys):
    add_command("_raise", "test only", lambda p: None, _raise)
    assert main(["_raise"]) == 1
    err = capsys.readouterr().err
    assert "boom" in err and "Traceback" not in err
