"""The terminal command on a fake console, run without a display."""
import signal

import pytest
from click.testing import CliRunner
from gpiozero import Device
from gpiozero.pins.mock import MockFactory

from papertty.drivers import drivers_base
from papertty.papertty import PaperTTY, cli, get_drivers

ROWS, COLS = 3, 10


@pytest.fixture
def console(tmp_path, monkeypatch):
    """A console of ROWS x COLS. Every time the program idles, the user presses Ctrl-C."""
    text = b"".join(line.ljust(COLS) for line in (b"one", b"two", b"three"))
    vcsa, vcs = tmp_path / "vcsa1", tmp_path / "vcs1"
    vcsa.write_bytes(bytes((ROWS, COLS, 0, 0)) + text)
    vcs.write_bytes(text)

    monkeypatch.setattr(PaperTTY, "valid_vcsa", lambda self, vcsa: True)
    monkeypatch.setattr(PaperTTY, "vcsudev", lambda self, vcsa: (1, str(vcs)))
    # Only the console loop sleeps that short; drivers wait at least 1 ms, IT8951 up to 500 ms.
    monkeypatch.setattr("time.sleep", lambda s: s == 0.1 and signal.raise_signal(signal.SIGINT))

    handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGUSR1)}
    yield str(vcsa)
    for sig, handler in handlers.items():
        signal.signal(sig, handler)


@pytest.fixture
def calls(monkeypatch):
    """The order in which drivers are started and drawn on."""
    log = []

    def spy(name, method):
        def wrapper(self, *args, **kwargs):
            result = method(self, *args, **kwargs)
            log.append(name)
            return result
        return wrapper

    for driver in ("Bitmap", "EPD2in13", "IT8951"):
        cls = get_drivers()[driver]["class"]
        for name in ("init", "draw"):
            monkeypatch.setattr(cls, name, spy(name, getattr(cls, name)))
    return log


@pytest.mark.parametrize("driver", ["Bitmap", "EPD2in13", "IT8951"])
def test_menu_full_refresh(driver, fake_hardware, console, calls, tmp_path, monkeypatch):
    """Menu "r" starts the display again and leaves the text on it."""
    monkeypatch.chdir(tmp_path)
    args = ["--driver", driver, "terminal", "--interactive", "--noclear", "--vcsa", console]

    result = CliRunner().invoke(cli, args, input="r\nx\n", catch_exceptions=False)

    assert result.exit_code == 0
    assert calls.count("init") > 1
    assert calls[-1] == "draw"


def test_it8951_waits_before_restart(fake_hardware, monkeypatch):
    """A reset cuts off a running refresh: a second init() lets it finish first."""
    driver = get_drivers()["IT8951"]["class"]()
    driver.init()
    log = []
    monkeypatch.setattr(driver, "wait_for_display_ready", lambda: log.append("wait"))
    monkeypatch.setattr(drivers_base.GPIO, "output",
                        lambda pin, value: pin == driver.RST_PIN and log.append("reset"))

    driver.init()

    assert log[:2] == ["wait", "reset"]


def test_pins_set_up_twice(monkeypatch):
    """gpiozero refuses a pin that is still open: a second init() must free it first."""
    monkeypatch.setattr(Device, "pin_factory", MockFactory())
    monkeypatch.setattr(drivers_base.GPIO, "_backend", "gpiozero")
    monkeypatch.setattr(drivers_base.GPIO, "pins", {})

    for _ in range(2):
        drivers_base.GPIO.setup(17, drivers_base.GPIO.OUT)
        drivers_base.GPIO.setup(24, drivers_base.GPIO.IN)
