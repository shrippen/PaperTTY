"""VCOM is a voltage of the panel: a wrong value must never reach it."""
import pytest
from click.testing import CliRunner

from papertty.papertty import PaperTTY, cli

BEFORE_COMMAND = ["--vcom", None, "terminal"]
ON_TERMINAL = ["terminal", "--vcom", None]


def run(args, vcom):
    args = [vcom if arg is None else arg for arg in args]
    return CliRunner().invoke(cli, ["--driver", "Dummy", *args])


@pytest.fixture
def started(monkeypatch):
    """VCOM of every display that was started; the start then ends the command."""
    values = []

    def start(self):
        values.append(self.vcom)
        raise SystemExit

    monkeypatch.setattr(PaperTTY, "init_display", start)
    return values


@pytest.mark.parametrize("args", [BEFORE_COMMAND, ON_TERMINAL])
@pytest.mark.parametrize("vcom", ["-1460", "0", "1.46"])
def test_wrong_vcom_ends_program(args, vcom, started):
    result = run(args, vcom)

    assert result.exit_code != 0
    assert "--vcom" in result.output
    assert started == []


@pytest.mark.parametrize("args", [BEFORE_COMMAND, ON_TERMINAL])
def test_vcom_reaches_display(args, started):
    run(args, "1460")

    assert started == [1460]
