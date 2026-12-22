"""Every driver starts with the settings the program hands to all of them."""
import pytest

from papertty.papertty import PaperTTY, get_drivers

# reset() of this driver imports RPi.GPIO directly (ARCHITECTURE.md, "Known deviations").
NEEDS_RPI_GPIO = "EPD7in5v2"


def driver_param(name):
    if name != NEEDS_RPI_GPIO:
        return name

    return pytest.param(name, marks=pytest.mark.xfail(raises=ImportError, reason="imports RPi.GPIO"))


@pytest.mark.parametrize("name", [driver_param(name) for name in sorted(get_drivers())])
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
