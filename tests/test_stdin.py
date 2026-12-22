"""The stdin command, run without a display."""
import pytest
from click.testing import CliRunner

from papertty.papertty import cli


@pytest.mark.parametrize("driver", ["EPD2in13", "EPD2in13d", "EPD4in2", "IT8951"])
def test_partial_driver_shows_text(driver, fake_hardware):
    """No --rows or --autofit: the panel says how many rows there are."""
    result = CliRunner().invoke(cli, ["--driver", driver, "stdin"], input="one\ntwo\n", catch_exceptions=False)

    assert result.exit_code == 0
