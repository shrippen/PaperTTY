"""install/uninstall.sh against a fake HOME and stubbed system commands."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

INSTALL_DIR = Path(__file__).resolve().parent.parent / "install"
RESOURCES = INSTALL_DIR.parent / "papertty" / "resources"
# The script refuses root, so root runs it as this user.
NOBODY = 65534
# The latin-1 byte makes grep take the crontab for a binary file.
FOREIGN_CRON = b"0 3 * * * /usr/bin/backup  # keep me\n0 4 * * * /opt/f\xfcr.sh\n"
OWN_CRON = b"@reboot /x/startpapertty.sh\n"

STUBS = {
    "sudo": 'exec "$@"',
    "systemctl": 'echo "$*" >>"${SYSTEMCTL_LOG}"',
    "crontab": """case "$1" in
  -l) cat "${CRONTAB_FILE}" ;;
  -r) rm "${CRONTAB_FILE}" ;;
  -) cat >"${CRONTAB_FILE}" ;;
esac""",
}

# Relative to the fake root.
INSTALLED = [
    "etc/papertty.service",
    "home/.config/autostart/PaperttyInitStartTmux.desktop",
    "home/.config/autostart/PaperttyInitSwitchTty.desktop",
    "home/.config/autostart/PaperttyInitStartPaperTTY.desktop",
    "home/.config/autostart/PaperttyInitDisablePowerManager.desktop",
    "home/.local/bin/papertty-init/startpapertty.sh",
    "home/.local/share/fonts/papertty-init/UbuntuMono-R.ttf",
    "home/.local/share/papertty/venv/bin/papertty",
]
FOREIGN = [
    "home/.config/autostart/other.desktop",
    "home/.local/bin/other-tool",
]


@pytest.fixture
def root():
    # Not tmp_path: nobody cannot traverse pytest's private directories.
    path = Path(tempfile.mkdtemp())
    for name, body in STUBS.items():
        write(path / "stubs" / name, f"#!/bin/sh\n{body}\n")
        (path / "stubs" / name).chmod(0o755)
    (path / "home").mkdir()

    yield path

    shutil.rmtree(path)


def write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def install(root):
    for name in INSTALLED + FOREIGN:
        write(root / name)
    (root / "crontab").write_bytes(FOREIGN_CRON + OWN_CRON)


def uninstall(root, answer, script_dir="clone"):
    """Run a copy of install/ from root/script_dir, typing answer."""
    copy = root / script_dir / "install"
    shutil.copytree(INSTALL_DIR, copy)
    # common.sh may refer to it
    shutil.copytree(RESOURCES, copy.parent / "papertty" / "resources")

    user = {}
    if os.geteuid() == 0:
        for path in [root, *root.rglob("*")]:
            os.chown(path, NOBODY, NOBODY)
        user = {"user": NOBODY, "group": NOBODY, "extra_groups": []}

    env = {
        "HOME": str(root / "home"),
        "LANG": "C.UTF-8",
        "PATH": f"{root / 'stubs'}:/usr/bin:/bin",
        "PAPERTTTY_SERVICE_PATH": str(root / "etc/papertty.service"),
        "CRONTAB_FILE": str(root / "crontab"),
        "SYSTEMCTL_LOG": str(root / "systemctl.log"),
    }
    return subprocess.run(
        ["bash", str(copy / "uninstall.sh")], input=answer, env=env, cwd=root,
        capture_output=True, text=True, timeout=30, **user)


def test_removes_only_own_files(root):
    install(root)

    # From the installer's own clone, which gets deleted while running.
    result = uninstall(root, "y\n", "home/.local/share/papertty/src")

    assert result.returncode == 0, result.stderr
    for name in INSTALLED:
        assert not (root / name).exists(), name
    for name in ("bin/papertty-init", "share/fonts/papertty-init", "share/papertty"):
        assert not (root / "home/.local" / name).exists(), name
    for name in FOREIGN:
        assert (root / name).exists(), name
    assert (root / "crontab").read_bytes() == FOREIGN_CRON
    assert (root / "systemctl.log").read_text().splitlines() == [
        "disable --now papertty.service", "daemon-reload"]


def test_no_changes_nothing(root):
    install(root)
    result = uninstall(root, "n\n")

    assert "Aborting, nothing changed" in result.stderr
    assert result.returncode != 0
    for name in INSTALLED + FOREIGN:
        assert (root / name).exists(), name
    assert (root / "crontab").read_bytes() == FOREIGN_CRON + OWN_CRON
    assert not (root / "systemctl.log").exists()


def test_nothing_installed(root):
    result = uninstall(root, "")

    assert result.returncode == 0, result.stderr
    assert "Nothing to remove." in result.stdout


def test_drops_empty_crontab(root):
    (root / "crontab").write_bytes(OWN_CRON)

    result = uninstall(root, "y\n")

    assert result.returncode == 0, result.stderr
    assert not (root / "crontab").exists()


@pytest.mark.parametrize("trace, named, unnamed", [
    ("home/.config/autostart/PaperttyInitStartTmux.desktop", ["SPI", "lightdm", "tmux"], ["login/boot"]),
    ("home/.local/bin/papertty-init/startpapertty.sh", ["SPI", "login/boot"], ["lightdm", "tmux"]),
    ("home/.local/share/papertty/venv/bin/papertty", ["python3-pip"], ["SPI", "login/boot", "lightdm"]),
], ids=["desktop", "console", "minimal"])
def test_names_leftovers(root, trace, named, unnamed):
    write(root / trace)

    result = uninstall(root, "y\n")

    leftovers = result.stdout.split("Not reverted")[1]
    assert all(word in leftovers for word in named), leftovers
    assert not any(word in leftovers for word in unnamed), leftovers
