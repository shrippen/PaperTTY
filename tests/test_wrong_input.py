"""A wrong input ends the program with a message, never with a traceback."""
import builtins
import os
import signal
import sys
from types import SimpleNamespace

import pytest
from click.testing import CliRunner
from PIL import Image

from papertty import console as tty_console
from papertty import papertty
from papertty.drivers.drivers_base import Dummy
from papertty.papertty import PaperTTY, cli

VCSA, TTY = "/dev/vcsa1", "/dev/tty1"
LAST_VCSA = "/dev/vcsa63"


@pytest.fixture
def started(monkeypatch):
    """Settings of every display that was started; the start then ends the command."""
    displays = []

    def start(self):
        displays.append(self)
        raise SystemExit

    monkeypatch.setattr(PaperTTY, "init_display", start)
    return displays


@pytest.fixture
def console(monkeypatch):
    """A console that passes the check, whatever this machine has."""
    monkeypatch.setattr(PaperTTY, "valid_vcsa", lambda self, vcsa: True)
    monkeypatch.setattr(os, "access", lambda path, mode: True)


@pytest.fixture
def picture(tmp_path):
    path = tmp_path / "picture.png"
    Image.new("1", (1000, 10)).save(path)
    return str(path)


def run(args, picture=None):
    args = [picture if arg == "PICTURE" else arg for arg in args]
    return CliRunner().invoke(cli, ["--driver", "Dummy", *args], input="text\n")


def assert_refused(result, words):
    assert isinstance(result.exception, SystemExit), result.exception
    assert result.exit_code != 0
    for word in words:
        assert word in result.output


@pytest.mark.parametrize("args, words", [
    (["terminal", "--cursor", "x"], ["--cursor", "legacy, default, block, none"]),
    (["terminal", "--cursor", "1.5"], ["--cursor", "whole number"]),
    (["terminal", "--cursor", ""], ["--cursor", "whole number"]),
    (["terminal", "--cursor", "block", "--nocursor"], ["--nocursor", "--cursor=none"]),
    (["terminal", "--mhz", "0"], ["--mhz", "1000"]),
    (["terminal", "--mhz", "-1"], ["--mhz", "1000"]),
    (["terminal", "--mhz", "2000000"], ["--mhz", "1000"]),
    (["terminal", "--mhz", "nan"], ["--mhz", "1000"]),
    (["terminal", "--mhz", "fast"], ["--mhz", "1000"]),
    (["terminal", "--rows", "x", "--cols", "80"], ["--rows", "65535"]),
    (["terminal", "--rows", "24", "--cols", "70000"], ["--cols", "65535"]),
    (["terminal", "--rows", "-1", "--cols", "80"], ["--rows", "65535"]),
    (["terminal", "--rows", "24"], ["--rows", "--cols"]),
    (["terminal", "--spacing", "x"], ["--spacing", "auto"]),
    (["terminal", "--attributes"], ["--attributes"]),
    (["terminal", "--sleep", "-1"], ["--sleep", "0 or more"]),
    (["terminal", "--sleep", "nan"], ["--sleep", "0 or more"]),
    (["terminal", "--font", ""], ["--font", "path"]),
    (["stdin", "--spacing", "1.5"], ["--spacing", "auto"]),
    (["stdin", "--width", "x"], ["--width", "1 or more"]),
    (["stdin", "--width", "0"], ["--width", "1 or more"]),
    (["stdin", "--font", ""], ["--font", "path"]),
    (["--encoding", "nope", "terminal"], ["--encoding", "utf-8"]),
    (["--encoding", "hex", "terminal"], ["--encoding", "utf-8"]),
    (["vnc", "--rotate", "x"], ["--rotate", "90"]),
    (["vnc", "--sleep", "-1"], ["--sleep", "0 or more"]),
    (["vnc", "--fullevery", "0"], ["--fullevery", "not 0"]),
    (["fb", "--rotate", "90.5"], ["--rotate", "90"]),
    (["fb", "--sleep", "inf"], ["--sleep", "0 or more"]),
    (["fb", "--fullevery", "0"], ["--fullevery", "not 0"]),
    (["fb", "--fb-num", "x"], ["--fb-num", "0 or more"]),
    (["fb", "--fb-num", "-1"], ["--fb-num", "0 or more"]),
    (["fb", "--fb-num", "999"], ["--fb-num", "group video"]),
    (["image", "--image", "/nope"], ["--image", "/nope"]),
    (["image", "--image", __file__], ["--image", "image"]),
    (["image"], ["--image", "stdin"]),
    (["image", "--image", "PICTURE", "--rotate", "nan"], ["--rotate", "degrees"]),
    (["image", "--image", "PICTURE", "--fill-color", "nocolor"], ["--fill-color", "white"]),
    (["image", "--image", "PICTURE", "--stretch", "--no-resize"], ["--stretch", "--no-resize"]),
])
def test_wrong_input(args, words, started, console, picture, monkeypatch):
    monkeypatch.setattr(papertty, "vnc_api", object())

    assert_refused(run(args, picture), words)
    assert started == []


@pytest.fixture
def truetype(tmp_path):
    """A TrueType font, taken from Pillow itself."""
    ImageFont = pytest.importorskip("PIL.ImageFont")
    font = ImageFont.load_default(size=10)
    if not hasattr(font, "font_bytes"):
        pytest.skip("Pillow without a built-in TrueType font")
    path = tmp_path / "font.ttf"
    path.write_bytes(font.font_bytes)
    return str(path)


@pytest.mark.parametrize("command", ["stdin", "terminal"])
def test_truetype_size_zero(command, truetype, started):
    assert_refused(run([command, "--font", truetype, "--size", "0"]), ["--size", "1 or more"])
    assert started == []


def test_image_bomb(started, picture, monkeypatch):
    """Pillow refuses pictures of far too many pixels."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    assert_refused(run(["image", "--image", picture]), ["--image", "exceeds limit"])
    assert started == []


def test_image_too_large(fake_hardware, picture):
    """The size of some displays is only known after their start."""
    result = run(["image", "--image", "PICTURE", "--no-resize"], picture)

    assert_refused(result, ["--no-resize", "1000x10"])


@pytest.fixture
def devices(monkeypatch):
    """/dev/vcsa1 and /dev/tty1 as they look to a user; set the errors to take rights away."""
    errors = SimpleNamespace(stat=None, open=None, access=True)
    numbers = {VCSA: (7, 129), TTY: (4, 1), LAST_VCSA: (7, 191), "/dev/tty63": (4, 63)}
    real_stat, real_open = os.stat, builtins.open

    def stat(path, *args, **kwargs):
        if path not in numbers:
            return real_stat(path, *args, **kwargs)
        if errors.stat:
            raise errors.stat
        return SimpleNamespace(st_rdev=os.makedev(*numbers[path]))

    def opened(path, *args, **kwargs):
        if path not in (VCSA, LAST_VCSA):
            return real_open(path, *args, **kwargs)
        if errors.open:
            raise errors.open
        return real_open(os.devnull, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(os, "access", lambda path, mode: errors.access)
    monkeypatch.setattr(tty_console, "open", opened, raising=False)
    return errors


@pytest.mark.parametrize("call", ["stat", "open"])
def test_vcsa_without_rights(call, devices, started):
    setattr(devices, call, PermissionError(13, "Permission denied"))

    assert_refused(run(["terminal"]), ["--vcsa", "sudo", "group tty"])
    assert started == []


@pytest.mark.parametrize("vcsa", ["/dev/vcsa99", os.devnull])
def test_wrong_vcsa(vcsa, started):
    assert_refused(run(["terminal", "--vcsa", vcsa]), ["--vcsa", "/dev/vcsa[1-63]"])
    assert started == []


@pytest.mark.parametrize("resize", [["--autofit"], ["--rows", "24", "--cols", "80"]])
def test_resize_without_rights(resize, devices, started):
    devices.access = False

    assert_refused(run(["terminal", *resize]), [TTY, "sudo"])
    assert started == []


def test_ctrl_c_ends_the_start(devices, monkeypatch):
    """A display that never gets ready hangs: Ctrl-C must end the program, not wait for the menu."""
    handlers = []

    def note(*args, **kwargs):
        handlers.append(signal.getsignal(signal.SIGINT))

    monkeypatch.setattr(PaperTTY, "init_display", note)
    monkeypatch.setattr(Dummy, "scrub", note)
    # ends the command after the start
    monkeypatch.setattr(PaperTTY, "vcsudev", lambda self, vcsa: sys.exit())

    before = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGUSR1)}
    run(["terminal", "--interactive", "--scrub"])
    for sig, handler in before.items():
        signal.signal(sig, handler)

    assert handlers == [before[signal.SIGINT]] * 2


@pytest.mark.parametrize("vcsa", [VCSA, LAST_VCSA])
def test_vcsa_reaches_display(vcsa, devices, started):
    run(["terminal", "--vcsa", vcsa])

    assert len(started) == 1


@pytest.mark.parametrize("args", [
    *[["terminal", "--cursor", value] for value in ("legacy", "default", "block", "none", "3", "-1", " 2 ")],
    *[["terminal", "--mhz", value] for value in ("0.5", "4", "1000", "")],
    ["terminal", "--rows", "24", "--cols", "80"],
    ["terminal", "--rows", "0", "--cols", "0"],
    ["terminal", "--rows", "", "--cols", ""],
    ["terminal", "--spacing", "auto", "--sleep", "0", "--size", "0"],
    ["terminal", "--spacing", "-1"],
    ["stdin", "--width", ""],
    ["stdin", "--width", "40"],
    ["--encoding", "utf-8", "terminal"],
    ["--encoding", "cp437", "terminal"],
    ["vnc", "--rotate", "-90", "--sleep", "0", "--fullevery", "-1"],
    ["vnc", "--rotate", ""],
    ["fb", "--fb-num", "0", "--rotate", "45", "--fullevery", "1"],
    ["image", "--image", "PICTURE", "--rotate", "-12.5", "--fill-color", "#fff"],
])
def test_valid_input(args, started, console, picture, monkeypatch):
    monkeypatch.setattr(papertty, "vnc_api", object())
    monkeypatch.setattr("papertty.options.open", lambda *a: open(os.devnull, "rb"), raising=False)

    run(args, picture)

    assert len(started) == 1
