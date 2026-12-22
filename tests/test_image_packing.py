"""Turning an image into display bytes: the drivers give what their own loops gave."""
import hashlib
import random

import pytest
from PIL import Image

import old_packing
from conftest import FakeSpi
from papertty.drivers import (drivers_4in2, drivers_color, drivers_extended, drivers_full,
                              drivers_partial)
from papertty.papertty import get_drivers

SEED = 20261222

# Widths of whole bytes: the old per-pixel loops garbled any other, and no panel has one.
PANEL_SIZES = [(8, 1), (24, 5), (104, 212), (200, 200)]
ANY_SIZES = [(1, 1), (7, 3), (12, 2), (122, 250), (128, 296)]

# No 1 bit per pixel, or they crash on the first draw.
NOT_PACKING = {"Bitmap", "Dummy", "IT8951", "EPD5in65f", "EPD5in83b"}


class Recorder(FakeSpi):
    """Keeps a checksum of all that goes over SPI."""

    def __init__(self):
        super().__init__()
        self.sent = []

    def writebytes(self, data):
        self.sent.append(list(data))

    def checksum(self):
        return hashlib.sha256(repr(self.sent).encode()).hexdigest()[:16]


def random_image(rng, size, mode="1"):
    bytes_per_row = (size[0] + 7) // 8 if mode == "1" else size[0]
    return Image.frombytes(mode, size, rng.randbytes(bytes_per_row * size[1]))


def sent_by(driver, call):
    driver.SPI = Recorder()
    call()
    return driver.SPI.sent


@pytest.mark.parametrize("mode", ["1", "L"])
@pytest.mark.parametrize("size", PANEL_SIZES)
def test_full_and_partial_buffer(size, mode):
    rng = random.Random(SEED)
    full = drivers_full.EPD2in7()
    partial = drivers_partial.EPD2in13d()
    for driver in (full, partial):
        driver.width, driver.height = size
    image = random_image(rng, size, mode)

    for reverse in (False, True):
        expected = old_packing.full_buffer(full, image, reverse)
        assert list(full.get_frame_buffer(image, reverse)) == expected

    assert list(partial.get_frame_buffer(image)) == old_packing.partial_buffer(partial, image)


@pytest.mark.parametrize("cls", [drivers_full.EPD2in7, drivers_partial.EPD2in13d])
def test_wrong_size_message(cls):
    with pytest.raises(ValueError, match="Image must be same dimensions as display"):
        cls().get_frame_buffer(Image.new("1", (8, 8)))


@pytest.mark.parametrize("mode", ["1", "L"])
@pytest.mark.parametrize("cls, old", [
    (drivers_partial.EPD1in54, old_packing.partial_memory),
    (drivers_partial.EPD2in13, old_packing.epd2in13_memory),
])
def test_frame_memory(cls, old, mode, fake_hardware):
    rng = random.Random(SEED)
    driver = cls()
    # Narrower than a byte, not whole bytes, over the right and bottom edge, off the panel.
    regions = [(0, 0, 200, 250), (3, 5, 7, 4), (8, 1, 21, 9), (13, 7, 64, 20),
               (112, 190, 48, 80), (208, 0, 16, 8), (0, 260, 16, 8), (-1, 0, 8, 8)]

    for x, y, width, height in regions:
        image = random_image(rng, (width, height), mode)
        expected = sent_by(driver, lambda: old(driver, image, x, y))
        assert sent_by(driver, lambda: driver.set_frame_memory(image, x, y)) == expected


@pytest.mark.parametrize("mode", ["1", "L"])
def test_region_into_buffer(mode):
    rng = random.Random(SEED)
    new, old = drivers_4in2.EPD4in2(), drivers_4in2.EPD4in2()
    new.frame_buffer = list(rng.randbytes(len(new.frame_buffer)))
    old.frame_buffer = list(new.frame_buffer)

    for _ in range(30):
        width, height = rng.randint(1, 120), rng.randint(1, 60)
        x, y = rng.randint(0, 400 - width), rng.randint(0, 300 - height)
        image = random_image(rng, (width, height), mode)

        new.set_frame_buffer(x, y, image)
        old_packing.epd4in2_region(old, x, y, image)

        assert new.frame_buffer == old.frame_buffer


def test_region_over_the_edge():
    """A part beyond the panel is cut off."""
    driver = drivers_4in2.EPD4in2()
    driver.frame_buffer = [0xFF] * len(driver.frame_buffer)

    driver.set_frame_buffer(392, 299, Image.new("1", (16, 2), 0))

    assert driver.frame_buffer == [0xFF] * (len(driver.frame_buffer) - 1) + [0x00]


@pytest.mark.parametrize("color, sent", [("black", 0x00), ("white", 0xFF)])
def test_epd3in7_color_image(color, sent):
    """The image and vnc commands also hand over color images."""
    driver = drivers_full.EPD3in7()

    assert driver.pack_image(Image.new("RGB", (16, 2), color)) == [sent] * 4


@pytest.mark.parametrize("mode", ["1", "L"])
@pytest.mark.parametrize("size", PANEL_SIZES)
def test_epd3in7(size, mode):
    driver = drivers_full.EPD3in7()
    image = random_image(random.Random(SEED), size, mode)

    assert driver.pack_image(image) == old_packing.epd3in7_image(driver, image)


@pytest.mark.parametrize("mode", ["1", "L"])
@pytest.mark.parametrize("size", PANEL_SIZES + ANY_SIZES)
def test_epd7in5b_v2(size, mode):
    rng = random.Random(SEED)
    driver = drivers_color.EPD7in5b_V2()
    driver.width, driver.height = size

    # as the panel stands, turned by 90 degrees, and too large
    for given in (size, size[::-1], (size[0] + 1, size[1])):
        image = random_image(rng, given, mode)
        assert driver.getbuffer(image) == old_packing.epd7in5bv2_buffer(driver, image)


@pytest.mark.parametrize("invert", [False, True])
@pytest.mark.parametrize("size", PANEL_SIZES + ANY_SIZES)
def test_buffered(size, invert):
    driver = drivers_extended.EPD1in54v2()
    driver.width, driver.height = size
    driver.frame_buffer = random_image(random.Random(SEED), size)

    assert driver.frame_bytes(invert) == old_packing.buffered_bytes(driver, invert)


def draw_all(driver, partial):
    """Whole frames in both modes, then a part where the driver takes one."""
    rng = random.Random(SEED)
    size = (driver.width, driver.height)
    driver.partial_refresh = partial

    driver.draw(0, 0, random_image(rng, size))
    driver.draw(0, 0, random_image(rng, size, "L"))

    takes_parts = (isinstance(driver, (drivers_partial.WavesharePartial,
                                       drivers_extended.WaveshareBuffered))
                   and not isinstance(driver, drivers_partial.EPD2in13d))
    if takes_parts:
        driver.draw(16, 24, random_image(rng, (48, 32)))


# What draw() sent over SPI before the drivers shared the packing.
# EPD1in54b, 1in54c, 2in13b, 2in7b, 2in9b and 4in2b send no image at all: their
# get_frame_buffer() returns nothing. Whoever repairs that renews their checksums.
SENT = {
    "EPD1in54": "2df97cb809c10b9a",
    "EPD1in54b": "5f346184690e412b",
    "EPD1in54c": "5f346184690e412b",
    "EPD1in54v2": "a0001c0eda26067e",
    "EPD2in13": "70b8e17a881b0b32",
    "EPD2in13b": "5f346184690e412b",
    "EPD2in13d": "e3686121d72a4dca",
    "EPD2in13v2": "3ac89e2d49d555b6",
    "EPD2in13v3": "fd2d17fdc5e1f2a5",
    "EPD2in13v4": "e0d30ae02a3114b3",
    "EPD2in66": "a010e61ee89b257f",
    "EPD2in66b": "6cf84a8ec4e17dd1",
    "EPD2in7": "e3dbafb0f3260dcc",
    "EPD2in7b": "c402250cee075b4a",
    "EPD2in7b_V2": "c029f8f0955dabef",
    "EPD2in7v2": "177137963f3e6114",
    "EPD2in9": "31ceb27242ce1304",
    "EPD2in9b": "5f346184690e412b",
    "EPD2in9d": "8edc37765519087a",
    "EPD2in9v2": "48d9933055b0a5fe",
    "EPD3in7": "c0408ba884637a14",
    "EPD4in01f": "e196647867536826",
    "EPD4in2": "d23ff398117abb8a",
    "EPD4in2b": "5f346184690e412b",
    "EPD4in2b_V2": "8342a8447924163a",
    "EPD4in2v2": "19d8032f74de68cc",
    "EPD5in83": "ae2042c7a6ab98b5",
    "EPD5in83b_V2": "34237ecbf99cb0f3",
    "EPD5in83v2": "5f67974886b5f297",
    "EPD7in5": "2e715ae8ff53f53a",
    "EPD7in5_HD": "7aa90e9d82387fb8",
    "EPD7in5b": "4385fbdd2a5c5f2e",
    "EPD7in5b_HD": "bfbc0c52610da397",
    "EPD7in5b_V2": "026bbb61a3f8d141",
    "EPD7in5v2": "81568ddd411d6e82",
}


@pytest.mark.parametrize("name", sorted(set(get_drivers()) - NOT_PACKING))
def test_bytes_on_spi(name, fake_hardware):
    driver = get_drivers()[name]["class"]()
    driver.SPI = Recorder()

    for partial in (False, True):
        draw_all(driver, partial)

    assert driver.SPI.checksum() == SENT.get(name)
