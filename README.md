# PaperTTY

A personal, **vibe-coded** fork of [joukos/PaperTTY](https://github.com/joukos/PaperTTY): render a Linux virtual console (or VNC / framebuffer / image) on affordable SPI e-ink displays, typically from a Raspberry Pi.

## Intention of this repository

This is **not** a polished product or a promise of ongoing professional maintenance.

- **Primary goal:** make PaperTTY useful for my own setup on current Raspberry Pi OS.
- **Secondary goal:** share the result in case it helps someone else.
- **I am not a coder.** Large parts of this fork were produced with AI assistance (“vibe coding”). Treat the code as best-effort: read it, test it, and expect rough edges.
- Upstream PaperTTY and [papertty-init](https://github.com/mcarr823/papertty-init) remain the historical sources of truth for design; this repo is a practical update layer on top.

If something works for you, great. If it breaks, issues and PRs from people who know what they’re doing are welcome — please be patient and specific.

## Why this fork exists

Upstream development has slowed, and the old dependency stack no longer installs cleanly on current Raspberry Pi OS. This fork keeps the same CLI idea, with packaging and GPIO/SPI updates for modern Pi OS, plus installers based on papertty-init.

- Python **3.11+** (including Raspberry Pi OS **Trixie** / Python 3.13)
- Modern **Pillow** and **click 8**
- SPI via **spidev**; GPIO via **gpiozero** (lgpio on current Pi OS), with optional **RPi.GPIO** fallback
- **vncdotool** optional (`pip install 'papertty[vnc]'`)
- Top-level **`--vcom`** for IT8951 panels
- Installers for Lite, desktop, and venv-only setups

## Supported displays

Drivers fall into two buckets:

1. **Upstream / older ports** — the classic Waveshare SPI drivers that shipped with joukos/PaperTTY (still largely untested by me; some were tested by upstream authors years ago).
2. **Experimental (this fork)** — newer V2/V3/V4/HD/color ports in [`papertty/drivers/drivers_extended.py`](papertty/drivers/drivers_extended.py). These were vibe-coded from Waveshare demos and **have not been run on real panels**. They print a warning at init.

List everything with:

```bash
papertty --driver EPD2in13 list
```

Per-panel notes: [GitHub Wiki](https://github.com/shrippen/PaperTTY/wiki) (also mirrored under [`wiki/`](wiki/) in the repo). ⚠️ marks experimental drivers.

| Driver | Notes |
|--------|--------|
| `EPD2in13` / `v2` | Older 2.13″ revisions (upstream) |
| `EPD2in13v3` / `v4` ⚠️ | Newer 2.13″ / HAT+ — **experimental** |
| `EPD7in5v2` | Common 7.5″ V2 (upstream) |
| `EPD7in5_HD` ⚠️ | 7.5″ HD — **experimental**, not the same as V2 |
| `IT8951` | HD IT8951 boards (6″, 7.8″, 9.7″, 10.3″, …); needs `--vcom` |

For IT8951, set **`--vcom`** from the FPC sticker (e.g. `-1.45V` → `--vcom 1450`).

Typical HAT wiring (BCM): RST 17, DC 25, CS 8, BUSY 24, SPI0. Enable SPI (`raspi-config`). For IT8951, also add `dtoverlay=spi0-0cs` to `/boot/firmware/config.txt` so GPIO 8 (CS) is free for manual control.

## Installers

| Script | When to use |
|--------|-------------|
| [`install/cli.sh`](install/cli.sh) | **Raspberry Pi OS Lite** — SPI, optional console autologin, fonts, panel/GPIO prompts, systemd **or** crontab |
| [`install/gui.sh`](install/gui.sh) | **Raspberry Pi OS desktop** — XFCE autologin, tty1 or tmux |
| [`install/simple.sh`](install/simple.sh) | Venv only — no boot/SPI changes |
| [`install/uninstall.sh`](install/uninstall.sh) | Undo the installers; after a one-liner, run it from a fresh clone |

Paths (papertty-init compatible):

- Startup script: `~/.local/bin/papertty-init/startpapertty.sh`
- Fonts: `~/.local/share/fonts/papertty-init/`
- Venv: `~/.local/share/papertty/venv`
- Source clone (curl installers): `~/.local/share/papertty/src`

`bash install/uninstall.sh` asks once, then removes the systemd unit, the `startpapertty.sh` crontab lines, the autostart entries, the start scripts, the fonts and `~/.local/share/papertty`. It does not revert SPI, boot/login, splash, screen blanking or locker, lightdm autologin or apt packages; it lists what to check.

### One-liners (no prior clone)

Same idea as papertty-init’s `bash -c "$(curl …)"`. On the Pi, these fetch this repo and run the installer:

```bash
# Venv only (Lite or desktop, or even a PC)
bash -c "$(curl -fsSL https://raw.githubusercontent.com/shrippen/PaperTTY/main/install/simple.sh)"

# Full Lite setup (SPI, autologin options, boot service)
bash -c "$(curl -fsSL https://raw.githubusercontent.com/shrippen/PaperTTY/main/install/cli.sh)"

# Desktop / XFCE setup
bash -c "$(curl -fsSL https://raw.githubusercontent.com/shrippen/PaperTTY/main/install/gui.sh)"
```

Optional env vars: `PAPERTTTY_REPO_URL`, `PAPERTTTY_REF` (default `main`), `PAPERTTTY_SRC` (clone directory).

### From a local clone

```bash
git clone https://github.com/shrippen/PaperTTY.git PaperTTY
cd PaperTTY
bash install/cli.sh      # Lite
bash install/gui.sh      # desktop
bash install/simple.sh   # venv only
```

## Manual usage

```bash
papertty --driver EPD2in13 list

sudo papertty --driver EPD2in13 terminal --autofit

sudo papertty --driver IT8951 --vcom 1450 terminal --autofit \
  --font /usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf

sudo papertty --driver EPD2in13 scrub
sudo papertty --driver IT8951 --vcom 1450 scrub
```

Preview: save stdin or a console as a PNG in the panel's size, without a display
(default file `preview.png`). The picture is in the panel's native orientation.

```bash
ls -l | papertty --driver EPD4in2 preview out.png
sudo papertty --driver EPD4in2 preview --vcsa /dev/vcsa1
echo hello | papertty --driver IT8951 preview --resolution 1872x1404
```

VNC (optional):

```bash
pip install 'papertty[vnc]'
sudo papertty --driver EPD2in13 vnc --host localhost --display 0
```

## Development install

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -e .
pip install -e '.[vnc,lgpio,usb]'   # optional

pip install -e '.[test]'
python -m pytest                    # needs no display
```

## How it works

```text
tty / VNC / fb / image  ->  PaperTTY (Pillow)  ->  dirty regions
                                              ->  display driver
                                              ->  SPI + GPIO
                                              ->  e-ink panel
```

## Requirements

- Raspberry Pi (or compatible) with SPI for real hardware
- Raspberry Pi OS **Bookworm** or **Trixie** recommended
- Adequate 5V supply for larger panels

## Upstream / license

- Application code: originally CC0 (Jouko Strömmer et al.)
- Display drivers under `papertty/drivers/`: GPL-3.0 (Waveshare-derived)
- Overview: [`LICENSE`](LICENSE) (the package as a whole is effectively GPL-3.0 because of the drivers)
- See [`papertty/drivers/LICENSE`](papertty/drivers/LICENSE)

## Disclaimer

Use at your own risk. E-ink panels and SPI HATs can misbehave; experimental drivers especially may do the wrong thing. I cannot support every board or OS image. Shared in the hope it is useful — not as a guarantee that it is.
