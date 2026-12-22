"""Known texts look on the display as in tests/pictures/, drawn whole and as a change.

The built-in bitmap font keeps the pictures the same on every machine.
"""
from pathlib import Path

import pytest
from PIL import Image

from papertty import papertty
from papertty.drivers.drivers_base import Bitmap
from papertty.papertty import PaperTTY

PICTURES = Path(__file__).parent / "pictures"

FIRST = ("$ uptime\n 10:15 up 3 days\n$ ", (2, 2, " "))
SECOND = ("$ uptime\n 10:16 up 3 days\n$ ls\nREADME.md", (9, 3, " "))


class SmallBitmap(Bitmap):
    """The Bitmap driver at the size of a small panel, also taking partial updates."""

    default_width, default_height = 120, 64

    def __init__(self):
        super().__init__()
        self.supports_partial = True


@pytest.fixture
def show(tmp_path, monkeypatch):
    """Show frames one after the other; return the file with the last picture."""
    monkeypatch.setattr(papertty, "get_drivers", lambda: {"Bitmap": {"class": SmallBitmap}})
    monkeypatch.chdir(tmp_path)

    def show(frames, **textargs):
        ptty = PaperTTY("Bitmap", font=PaperTTY.defaultfont, partial=True, cursor="default")
        ptty.init_display()
        image, last_text, last_cursor = None, None, None

        for text, cursor in frames:
            image = ptty.showtext(text, fill=ptty.black, cursor=cursor, oldimage=image, oldtext=last_text,
                                  oldcursor=last_cursor, **textargs)
            last_text, last_cursor = text, cursor
        return tmp_path / f"bitmap_frame_{len(frames) - 1}.png"
    return show


@pytest.mark.parametrize("portrait", [True, False], ids=["portrait", "rotated"])
@pytest.mark.parametrize("frames, name", [
    pytest.param([FIRST], "first", id="first"),
    pytest.param([SECOND], "second", id="second-whole"),
    pytest.param([FIRST, SECOND], "second", id="second-as-change"),
])
def test_text_picture(show, frames, name, portrait):
    stored = PICTURES / f"{name}-{'portrait' if portrait else 'rotated'}.png"

    drawn = show(frames, portrait=portrait)

    same = stored.exists() and Image.open(drawn).tobytes() == Image.open(stored).tobytes()
    assert same, f"{drawn} differs from {stored}; if that is intended, copy it there"
