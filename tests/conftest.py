"""Fixtures all tests share."""
import itertools
import struct

import pytest

from papertty.drivers import drivers_base

# Answer of an IT8951 controller: width, height, image address, firmware, LUT version.
IT8951_INFO = struct.pack(">HHHH16s16s", 800, 600, 0x36E0, 0x0012, b"", b"")


class FakeSpi:
    """Stands in for SpiDev: takes every byte, answers like an idle IT8951."""

    def __init__(self, bus=0, device=0):
        pass

    def writebytes(self, data):
        pass

    def readbytes(self, n):
        return IT8951_INFO if n == len(IT8951_INFO) else bytes(n)

    def setSpeed(self, hz):
        pass

    def setMode(self, mode):
        pass

    def setNoCs(self, value):
        pass


@pytest.fixture
def fake_hardware(monkeypatch):
    """Replace SPI, GPIO and waiting, so a driver runs without a display."""
    # Drivers disagree on which level means busy: alternating ends every wait.
    busy = itertools.cycle((drivers_base.GPIO.LOW, drivers_base.GPIO.HIGH))

    monkeypatch.setattr(drivers_base, "SpiDev", FakeSpi)
    monkeypatch.setattr(drivers_base.GPIO, "_backend", "fake")
    monkeypatch.setattr(drivers_base.GPIO, "setup", lambda pin, io_type: None)
    monkeypatch.setattr(drivers_base.GPIO, "input", lambda pin: next(busy))
    monkeypatch.setattr(drivers_base.GPIO, "output", lambda pin, value: None)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
