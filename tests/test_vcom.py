"""VCOM is a voltage of the panel: a wrong value must never reach it."""
import pytest
from click.testing import CliRunner

from papertty.papertty import PaperTTY, cli


def run(*args):
    return CliRunner().invoke(cli, ["--driver", "Dummy", *args])


@pytest.fixture
def started(monkeypatch):
    """VCOM of every display that was started; the start then ends the command."""
    values = []

    def start(self):
        values.append(self.vcom)
        raise SystemExit

    monkeypatch.setattr(PaperTTY, "init_display", start)
    # a console that passes the check, whatever this machine has
    monkeypatch.setattr(PaperTTY, "valid_vcsa", lambda self, vcsa: True)
    return values


@pytest.mark.parametrize("vcom", ["-1460", "0", "1.46"])
def test_wrong_vcom_ends_program(vcom, started):
    result = run("--vcom", vcom, "terminal")

    assert result.exit_code != 0
    assert "--vcom" in result.output
    assert started == []


def test_vcom_reaches_display(started):
    run("--vcom", "1460", "terminal")

    assert started == [1460]


@pytest.mark.parametrize("vcom", ["1460", "-1460"])
def test_old_place_names_the_new_one(vcom, started):
    """Until 1.0.0 terminal had a --vcom of its own; a wrong value is not suggested again."""
    result = run("terminal", "--vcom", vcom)

    assert result.exit_code != 0
    assert "before the command (eg. for -1.46V: --vcom 1460 terminal)" in result.output
    assert started == []


def test_help_shows_one_place():
    assert "--vcom" not in run("terminal", "--help").output
