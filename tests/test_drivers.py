"""Every driver starts with the settings the program hands to all of them."""
import sys

import pytest

from papertty.drivers.drivers_base import GPIO
from papertty.drivers.drivers_full import EPD7in5v2
from papertty.papertty import PaperTTY, get_drivers


@pytest.mark.parametrize("name", sorted(get_drivers()))
def test_driver_starts(name, fake_hardware):
    ptty = PaperTTY(name, partial=True, vcom=1450, mhz=2)

    ptty.init_display()

    assert ptty.ready()


@pytest.mark.parametrize("name", ["EPD1in54", "EPD2in13", "EPD2in13v2", "EPD2in9", "EPD4in2"])
@pytest.mark.parametrize("partial", [True, False])
def test_partial_reaches_driver(name, partial, fake_hardware):
    ptty = PaperTTY(name, partial=partial)

    ptty.init_display()

    assert ptty.driver.partial_refresh is partial


def test_reset_without_rpi_gpio(fake_hardware, monkeypatch):
    """EPD7in5v2 resets through drivers_base, whichever GPIO library is installed."""
    monkeypatch.setitem(sys.modules, "RPi.GPIO", None)
    levels = []
    monkeypatch.setattr(GPIO, "output", lambda pin, value: levels.append((pin, value)))
    driver = EPD7in5v2()

    driver.reset()

    assert levels == [(driver.RST_PIN, GPIO.HIGH), (driver.RST_PIN, GPIO.LOW), (driver.RST_PIN, GPIO.HIGH)]
