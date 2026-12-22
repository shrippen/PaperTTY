"""The installers fill the templates in papertty/resources/."""

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
COMMON = REPO / "install" / "common.sh"


def fake(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(0o755)


def common(func, *args):
    """Call one function of install/common.sh."""
    script = f'set -euo pipefail; source "$0"; {func} "$@"'
    subprocess.run(["bash", "-c", script, str(COMMON), *map(str, args)], check=True)


def start(tmp_path, panel, font, extra_args, vcom):
    """Generate the start script and run it; sudo and papertty are stand-ins."""
    log = tmp_path / "args"
    venv = tmp_path / "venv"
    script = tmp_path / "startpapertty.sh"
    fake(venv / "bin" / "papertty", f'printf "%s\\n" "$@" > "{log}"\n')
    fake(tmp_path / "path" / "sudo", 'exec "$@"\n')

    common("write_startpapertty_sh", script, venv, panel, font, extra_args, vcom)
    env = {"PATH": f"{tmp_path / 'path'}:/usr/bin:/bin"}
    result = subprocess.run([str(script)], env=env, capture_output=True, text=True)
    args = log.read_text().splitlines() if log.exists() else None
    return script, result, args


@pytest.mark.parametrize("panel, vcom", [("EPD2in13", ""), ("IT8951", "1450")])
def test_start_script(tmp_path, panel, vcom):
    font = "/home/a & b/my fonts/R&D/Mono.ttf"
    script, result, args = start(tmp_path, panel, font, "--autofit --size 30", vcom)

    assert result.returncode == 0, result.stderr
    assert "@" not in script.read_text()
    subprocess.run(["bash", "-n", str(script)], check=True)
    voltage = ["--vcom", vcom] if vcom else []
    assert args == ["--driver", panel, *voltage, "terminal", "--font", font,
                    "--autofit", "--size", "30"]


# The program takes driver names in any case.
@pytest.mark.parametrize("panel", ["IT8951", "it8951"])
def test_it8951_needs_vcom(tmp_path, panel):
    _, result, args = start(tmp_path, panel, "/f.ttf", "--autofit", "")

    assert result.returncode == 1
    assert "VCOM" in result.stderr
    assert args is None


def test_service_unit(tmp_path):
    unit = tmp_path / "papertty.service"
    template = REPO / "papertty" / "resources" / "papertty.service"

    common("fill_template", template, unit, "BINDIR=/home/a & b/bin")

    text = unit.read_text()
    assert "ExecStart=/home/a & b/bin/startpapertty.sh\n" in text
    assert "@" not in text
    assert "Environment=" not in text


@pytest.mark.parametrize("script", sorted((REPO / "install").glob("*.sh")), ids=lambda p: p.name)
def test_installer_syntax(script):
    subprocess.run(["bash", "-n", str(script)], check=True)
