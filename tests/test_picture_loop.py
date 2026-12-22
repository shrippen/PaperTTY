"""The loop that shows the pictures of a VNC desktop or the framebuffer."""
import io
import os

import pytest
from click.testing import CliRunner
from PIL import Image, ImageOps

from papertty import papertty
from papertty.papertty import PaperTTY, cli

from panel import HEIGHT, WIDTH, Panel

SIZE = (WIDTH, HEIGHT)
ALL = (0, 0, WIDTH, HEIGHT)
# A change and the area drawn for it: widened to whole bytes.
DOT = (10, 12, 14, 16)
DOT_DRAWN = (8, 12, 16, 16)
ADDRESS = ("localhost", "0")
SLEEP = 3


class SourceEnd(Exception):
    """The source has no further picture: the only way out of the endless loop."""


class WholePanel(Panel):
    """A display without partial updates."""

    def __init__(self):
        super().__init__()
        self.supports_partial = False


class FakeVnc:
    """Stands in for vncdotool's api module, the client included."""

    def __init__(self, pictures, end=SourceEnd):
        self.pictures = iter(pictures)
        self.end = end
        self.screen = None
        self.log = []

    def connect(self, address, password=None):
        self.log.append(("connect", address, password))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.log.append("exit")

    def refreshScreen(self):
        self.screen = next(self.pictures, None)
        if self.screen is None:
            raise self.end

    def disconnect(self):
        self.log.append("disconnect")


def picture(*blocks, size=SIZE):
    """A white picture with black blocks."""
    image = Image.new("L", size, 255)
    for box in blocks:
        image.paste(0, box)
    return image


def run_vnc(monkeypatch, ptty, pictures, **options):
    monkeypatch.setattr(papertty, "vnc_api", FakeVnc(pictures))
    ptty.showvnc(*ADDRESS, **options)


def run_fb(monkeypatch, ptty, pictures, **options):
    frames = iter(pictures)
    size = pictures[0].size

    def fake_open(path, mode="r"):
        path = os.path.normpath(path)
        if path == "/sys/class/graphics/fb1/virtual_size":
            return io.StringIO("{},{}\n".format(*size))
        if path == "/sys/class/graphics/fb1/bits_per_pixel":
            return io.StringIO("32\n")

        assert (path, mode) == ("/dev/fb1", "rb")
        frame = next(frames, None)
        if frame is None:
            raise SourceEnd
        return io.BytesIO(frame.convert("RGB").tobytes("raw", "BGRX"))

    monkeypatch.setattr(papertty, "open", fake_open, raising=False)
    ptty.showfb(1, **options)


@pytest.fixture(params=[run_vnc, run_fb], ids=["vnc", "fb"])
def show(request, monkeypatch, capsys):
    """Show pictures one after the other; return the panel."""
    waits = []
    monkeypatch.setattr(papertty.time, "sleep", waits.append)

    def show(*pictures, panel=Panel, partial=True, **options):
        monkeypatch.setattr(papertty, "get_drivers", lambda: {"Panel": {"class": panel}})
        ptty = PaperTTY("Panel", partial=partial)
        ptty.init_display()
        # drop what loading the font printed
        capsys.readouterr()

        waits.clear()
        with pytest.raises(SourceEnd):
            request.param(monkeypatch, ptty, pictures, sleep=SLEEP, **options)

        assert waits == [float(SLEEP)] * len(pictures)
        return ptty.driver
    return show


def test_first_picture_whole(show, capsys):
    panel = show(picture(DOT))

    assert panel.boxes == [ALL]
    assert panel.picture.tobytes() == picture(DOT).convert("1").tobytes()
    assert capsys.readouterr().out == "initial (1): (80, 48)\n"


def test_same_picture_draws_nothing(show):
    assert show(picture(DOT), picture(DOT), picture(DOT)).boxes == [ALL]


def test_change_draws_its_area(show, capsys):
    panel = show(picture(), picture(DOT), picture(DOT))

    assert panel.boxes == [ALL, DOT_DRAWN]
    assert panel.picture.tobytes() == picture(DOT).convert("1").tobytes()
    assert capsys.readouterr().out == "initial (1): (80, 48)\npartial (2): (8, 12, 16, 16)\n"


def test_whole_after_interval(show, capsys):
    panel = show(picture(), picture(DOT), picture(), picture(DOT), full_interval=3)

    assert panel.boxes == [ALL, DOT_DRAWN, ALL, DOT_DRAWN]
    assert capsys.readouterr().out.splitlines()[2:] == ["full (0): (80, 48)", "partial (1): (8, 12, 16, 16)"]


def test_unchanged_after_interval(show, capsys):
    """As it is today: the counter is back at 0, so the picture is drawn once more."""
    panel = show(picture(), picture(DOT), picture(DOT), picture(DOT), full_interval=2)

    assert panel.boxes == [ALL, ALL, ALL]
    assert capsys.readouterr().out.splitlines()[1:] == ["full (0): (80, 48)", "initial (1): (80, 48)"]


@pytest.mark.parametrize("panel, partial", [(WholePanel, True), (Panel, False)], ids=["driver", "nopartial"])
def test_without_partial_updates(show, panel, partial):
    assert show(picture(), picture(DOT), panel=panel, partial=partial).boxes == [ALL, ALL]


@pytest.mark.parametrize("angle, turn, size", [
    (90, Image.Transpose.ROTATE_90, (HEIGHT, WIDTH)),
    (180, Image.Transpose.ROTATE_180, SIZE),
    (270, Image.Transpose.ROTATE_270, (HEIGHT, WIDTH)),
])
def test_rotate(show, angle, turn, size):
    source = picture(DOT, size=size)
    panel = show(source, rotate=angle)

    assert panel.picture.tobytes() == source.transpose(turn).convert("1").tobytes()


def test_invert(show):
    panel = show(picture(DOT), invert=True)

    assert panel.picture.tobytes() == ImageOps.invert(picture(DOT)).convert("1").tobytes()


def test_scaled_to_panel(show):
    large = picture((16, 16, 48, 32), size=(2 * WIDTH, 2 * HEIGHT))
    panel = show(large)

    assert panel.boxes == [ALL]
    assert panel.picture.tobytes() == large.resize(SIZE).convert("1").tobytes()


@pytest.fixture
def vnc_command(monkeypatch):
    """Run the vnc command; return the result and the panels it initialized."""
    started = []

    class Watched(Panel):
        def init(self, **kwargs):
            started.append(self)

    monkeypatch.setattr(papertty, "get_drivers", lambda: {"Panel": {"class": Watched}})

    def run(api, *args):
        monkeypatch.setattr(papertty, "vnc_api", api)
        return CliRunner().invoke(cli, ["--driver", "Panel", "vnc", *args]), started
    return run


def test_vnc_timeout_exits(vnc_command):
    api = FakeVnc([], end=TimeoutError)
    result, _ = vnc_command(api, "--password", "secret")

    assert result.exit_code == 1
    assert result.output.endswith("\nTimeout to server localhost:0\n")
    assert api.log == [("connect", "localhost:0", "secret"), "disconnect", "exit"]
    assert api.timeout == 30


def test_vncdotool_missing(vnc_command):
    result, started = vnc_command(None)

    assert result.exit_code == 2
    assert "VNC support requires vncdotool. Install with: pip install 'papertty[vnc]'" in result.output
    assert not started
