"""The preview command: the picture a display would get, without the display."""
import signal
import sys
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner
from PIL import Image

from papertty.drivers import drivers_base
from papertty.papertty import PaperTTY, cli, get_drivers

TEXT = "$ uptime\n 10:15 up 3 days\nA line long enough to be folded on every one of the small panels here\n$ \n"
IT8951_RESOLUTION = "800x600"       # what the fake controller in conftest.py answers
PANELS = [("EPD2in13", (128, 250)), ("EPD4in2", (400, 300)), ("EPD7in5v2", (800, 480)), ("IT8951", (800, 600))]
ROWS, COLS = 3, 10


def run(*args, text=TEXT):
    return CliRunner().invoke(cli, list(args), input=text, catch_exceptions=False)


def preview(driver, out, *args, text=TEXT):
    size = ["--resolution", IT8951_RESOLUTION] if driver == "IT8951" else []
    result = run("--driver", driver, "preview", str(out), *size, *args, text=text)

    assert result.exit_code == 0, result.output
    return Image.open(out)


@pytest.fixture
def no_hardware(monkeypatch):
    """Any use of SPI or GPIO fails the test."""
    def touched(*args, **kwargs):
        pytest.fail("hardware touched")

    monkeypatch.setattr(drivers_base, "SpiDev", touched)
    for name in ("setup", "input", "output", "setmode", "setwarnings"):
        monkeypatch.setattr(drivers_base.GPIO, name, touched)


@pytest.fixture
def shown(monkeypatch):
    """What `stdin` sends to a panel, pasted on a picture of that panel."""
    def shown(driver, size, *args):
        picture = Image.new("1", size, 255)
        # EPD7in5v2 imports RPi.GPIO itself (known deviation in ARCHITECTURE.md).
        monkeypatch.setitem(sys.modules, "RPi", MagicMock())
        monkeypatch.setitem(sys.modules, "RPi.GPIO", MagicMock())
        cls = get_drivers()[driver]["class"]
        monkeypatch.setattr(cls, "draw", lambda self, x, y, image, *mode: picture.paste(image, (x, y)))
        if driver == "IT8951":
            monkeypatch.setattr(cls, "draw_multi",
                                lambda self, images: [self.draw(i["x"], i["y"], i["image"]) for i in images])

        result = run("--driver", driver, "stdin", *args)

        assert result.exit_code == 0, result.output
        return picture
    return shown


@pytest.mark.parametrize("driver", sorted(get_drivers()))
def test_panel_size_without_hardware(driver, no_hardware, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    picture = preview(driver, tmp_path / "out.png")

    panel = get_drivers()[driver]["class"]()
    size = (800, 600) if driver == "IT8951" else (panel.width, panel.height)
    assert picture.size == size
    assert picture.format == "PNG"
    assert [p.name for p in tmp_path.iterdir()] == ["out.png"]


@pytest.mark.parametrize("args", [[], ["--portrait"], ["--nofold"], ["--width", "12"]],
                         ids=["rotated", "portrait", "nofold", "width"])
@pytest.mark.parametrize("driver, size", PANELS, ids=[p[0] for p in PANELS])
def test_same_as_stdin(driver, size, args, fake_hardware, shown, tmp_path):
    expected = shown(driver, size, *args)

    picture = preview(driver, tmp_path / "out.png", *args)

    assert picture.size == size
    assert picture.tobytes() == expected.tobytes()


def test_default_file(no_hardware, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    result = run("--driver", "EPD4in2", "preview")

    assert result.exit_code == 0, result.output
    assert Image.open(tmp_path / "preview.png").size == (400, 300)


@pytest.mark.parametrize("flip, method", [("--flipx", Image.Transpose.FLIP_LEFT_RIGHT),
                                          ("--flipy", Image.Transpose.FLIP_TOP_BOTTOM)])
def test_flip(flip, method, no_hardware, tmp_path):
    """A panel without partial refresh mirrors the whole picture."""
    plain = preview("EPD7in5v2", tmp_path / "plain.png")

    flipped = preview("EPD7in5v2", tmp_path / "flipped.png", flip)

    assert flipped.tobytes() == plain.transpose(method).tobytes()


@pytest.fixture
def console(tmp_path, monkeypatch):
    """A console of ROWS x COLS. When `terminal` idles, the user presses Ctrl-C."""
    text = b"".join(line.ljust(COLS) for line in (b"one", b"two", b"three"))
    vcsa = tmp_path / "vcsa1"
    vcsa.write_bytes(bytes((ROWS, COLS, 4, 1)) + text)
    (tmp_path / "vcs1").write_bytes(text)

    monkeypatch.setattr(PaperTTY, "valid_vcsa", lambda self, vcsa: True)
    monkeypatch.setattr("time.sleep", lambda s: s == 0.1 and signal.raise_signal(signal.SIGINT))

    handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGUSR1)}
    yield str(vcsa)
    for sig, handler in handlers.items():
        signal.signal(sig, handler)


@pytest.mark.parametrize("args", [[], ["--portrait"]], ids=["rotated", "portrait"])
def test_console_same_as_terminal(args, console, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run("--driver", "Bitmap", "terminal", "--noclear", "--vcsa", console, *args).exit_code == 0

    picture = preview("Bitmap", tmp_path / "out.png", "--vcsa", console, *args, text="")

    assert picture.tobytes() == Image.open(tmp_path / "bitmap_frame_0.png").tobytes()
    # The cursor is part of it: the same text without one looks different.
    plain = preview("Bitmap", tmp_path / "plain.png", "--nofold", *args, text="one\ntwo\nthree\n")
    assert picture.tobytes() != plain.tobytes()


@pytest.mark.parametrize("args, message", [
    (["--driver", "IT8951", "preview"], "--resolution"),
    (["--driver", "EPD4in2", "preview", "--resolution", "400"], "WIDTHxHEIGHT"),
    (["--driver", "EPD4in2", "preview", "--resolution", "0x300"], "WIDTHxHEIGHT"),
    (["--driver", "EPD4in2", "preview", "--vcsa", "/nonexistent/vcsa1"], "does not exist"),
    (["--driver", "EPD4in2", "preview", "/nonexistent/out.png"], "/nonexistent/out.png"),
    (["--driver", "EPD4in2", "preview", "--width", "abc"], "--width"),
    (["--driver", "EPD4in2", "preview", "--spacing", "x"], "--spacing"),
], ids=["it8951", "no-height", "zero", "no-console", "no-folder", "width", "spacing"])
def test_errors(args, message, no_hardware, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    result = run(*args)

    assert result.exit_code != 0
    assert message in result.output
    assert not list(tmp_path.iterdir())


def test_not_a_console(no_hardware, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(PaperTTY, "valid_vcsa", lambda self, vcsa: False)
    (tmp_path / "vcsa1").write_bytes(b"")

    result = run("--driver", "EPD4in2", "preview", "--vcsa", "vcsa1")

    assert result.exit_code != 0
    assert not (tmp_path / "preview.png").exists()
