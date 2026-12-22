"""Partial updates of text leave the same picture on the display as drawing all of it."""
import pytest

from papertty import papertty
from papertty.papertty import PaperTTY

from panel import Panel

SHORT = "one\ntwo\n"
CHANGED = "one\n\ntoo\n"
WIDER = "x" * 60 + "\n" + "y" * 60 + "\n"
LONGER = "row\n" * 60

ORIENTATIONS = pytest.mark.parametrize("portrait", [True, False], ids=["portrait", "rotated"])


@pytest.fixture
def start(monkeypatch):
    """Start the program on a Panel."""
    monkeypatch.setattr(papertty, "get_drivers", lambda: {"Panel": {"class": Panel}})

    def start(partial):
        ptty = PaperTTY("Panel", partial=partial, cursor="default")
        ptty.init_display()
        return ptty
    return start


@pytest.fixture
def show(start):
    """Show texts one after the other; return the panel."""
    def show(*frames, partial, **textargs):
        """A frame is (text, cursor)."""
        ptty = start(partial)
        image, last_text, last_cursor = None, None, None

        for text, cursor in frames:
            image = ptty.showtext(text, fill=ptty.black, cursor=cursor, oldimage=image, oldtext=last_text,
                                  oldcursor=last_cursor, **textargs)
            last_text, last_cursor = text, cursor
        return ptty.driver
    return show


@ORIENTATIONS
@pytest.mark.parametrize("flips", [{}, {"flipx": True}, {"flipy": True}], ids=["plain", "flipx", "flipy"])
@pytest.mark.parametrize("frames", [
    pytest.param([(SHORT, None)], id="first"),
    pytest.param([(SHORT, None), (CHANGED, None)], id="changed"),
    pytest.param([(WIDER, None)], id="wider"),
    pytest.param([(SHORT, None), (WIDER, None), (SHORT, None)], id="wider-later"),
    pytest.param([(LONGER, None)], id="longer"),
    pytest.param([(SHORT, None), (LONGER, None)], id="longer-later"),
    pytest.param([(SHORT, (0, 0, "o")), (SHORT, (2, 1, "o"))], id="cursor"),
    pytest.param([(SHORT, (0, 0, "o")), (SHORT, (50, 1, " "))], id="cursor-outside"),
])
def test_same_as_full(show, frames, flips, portrait):
    if flips and not portrait:
        pytest.skip("flips of rotated text are broken (see --help)")

    changed = show(*frames, partial=True, portrait=portrait, **flips)
    full = show(frames[-1], partial=False, portrait=portrait, **flips)

    assert changed.picture.tobytes() == full.picture.tobytes()


@ORIENTATIONS
def test_change_stays_small(show, portrait):
    panel = show((SHORT, None), (CHANGED, None), partial=True, portrait=portrait)

    left, top, right, bottom = panel.boxes[-1]
    assert (right - left) * (bottom - top) < panel.width * panel.height / 2


@ORIENTATIONS
def test_full_refresh(start, portrait):
    """The menu's full refresh redraws the same picture, also over ghosts."""
    ptty = start(partial=True)
    ptty.showtext(SHORT, fill=ptty.black, portrait=portrait)
    before = ptty.driver.picture.copy()
    ptty.driver.picture.paste(ptty.black, (0, 0, *ptty.driver.picture.size))

    ptty.full_refresh(SHORT, portrait=portrait)

    assert ptty.driver.picture.tobytes() == before.tobytes()
    assert ptty.partial
