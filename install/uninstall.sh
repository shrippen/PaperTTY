#!/usr/bin/env bash
# Undo what cli.sh, gui.sh and simple.sh created. System settings they changed
# are only listed, as their former state is unknown.
#
# From a clone:
#   bash install/uninstall.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

SERVICE_NAME="papertty.service"
# Overridable so tests run without /etc.
SERVICE_PATH="${PAPERTTTY_SERVICE_PATH:-/etc/systemd/system/papertty.service}"
CRON_MARK="startpapertty.sh"
LIGHTDM_CONF="/etc/lightdm/lightdm.conf"
AUTODIR="${HOME}/.config/autostart"
AUTOSTART_FILES=(
  "${AUTODIR}/PaperttyInitStartTmux.desktop"
  "${AUTODIR}/PaperttyInitSwitchTty.desktop"
  "${AUTODIR}/PaperttyInitStartPaperTTY.desktop"
  "${AUTODIR}/PaperttyInitDisablePowerManager.desktop"
)
BINDIR="${HOME}/.local/bin/papertty-init"
FONTDIR="${HOME}/.local/share/fonts/papertty-init"
INSTALL_ROOT="${HOME}/.local/share/papertty"

# Collect what exists: PATHS to delete, and which installers left traces.
find_installed() {
  local path
  HAS_UNIT=0
  HAS_CRON=0
  HAS_GUI=0
  HAS_BINDIR=0
  PATHS=()

  if [ -e "${SERVICE_PATH}" ]; then
    HAS_UNIT=1
  fi
  # No grep -q: it may quit early and fail the pipe under pipefail.
  if crontab -l 2>/dev/null | grep -F "${CRON_MARK}" >/dev/null; then
    HAS_CRON=1
  fi
  for path in "${AUTOSTART_FILES[@]}"; do
    if [ -e "${path}" ]; then
      HAS_GUI=1
      PATHS+=("${path}")
    fi
  done
  if [ -d "${BINDIR}" ]; then
    HAS_BINDIR=1
  fi
  for path in "${BINDIR}" "${FONTDIR}" "${INSTALL_ROOT}"; do
    if [ -e "${path}" ]; then
      PATHS+=("${path}")
    fi
  done
}

show_plan() {
  local path
  echo "This will remove:"
  if [ "${HAS_UNIT}" -eq 1 ]; then
    echo "  ${SERVICE_PATH} (stopped and disabled)"
  fi
  if [ "${HAS_CRON}" -eq 1 ]; then
    echo "  crontab lines with ${CRON_MARK}"
  fi
  for path in "${PATHS[@]}"; do
    echo "  ${path}"
  done
}

remove_unit() {
  sudo systemctl disable --now "${SERVICE_NAME}"
  sudo rm -f "${SERVICE_PATH}"
  sudo systemctl daemon-reload
}

# Keep all other lines; drop the crontab if none are left.
# grep -a: a byte that is no UTF-8 would make it drop foreign lines.
remove_cron_lines() {
  local rest
  rest="$(crontab -l | grep -avF "${CRON_MARK}" || true)"
  if [ -z "${rest}" ]; then
    crontab -r
    return 0
  fi
  printf '%s\n' "${rest}" | crontab -
}

# Name only what the detected installers may have changed.
show_leftovers() {
  # cli.sh: unit or crontab, or a start script without desktop autostart.
  local has_cli=0
  if [ "${HAS_UNIT}" -eq 1 ] || [ "${HAS_CRON}" -eq 1 ]; then
    has_cli=1
  elif [ "${HAS_GUI}" -eq 0 ] && [ "${HAS_BINDIR}" -eq 1 ]; then
    has_cli=1
  fi

  echo ""
  echo "Not reverted, please check:"
  echo "  - apt packages, other programs may need them: python3-venv, python3-pip, python3-dev,"
  echo "    python3-gpiozero, python3-lgpio, python3-rpi.gpio, git, wget, unzip, fonts-dejavu-core"
  echo "    libopenjp2-7, libjpeg-dev, libfreetype-dev, libtiff6 or libtiff5-dev"
  if [ "${HAS_GUI}" -eq 1 ]; then
    echo "    and for the desktop: tmux, tasksel, xfce4, xfce4-terminal"
  fi
  if [ "${has_cli}" -eq 1 ] || [ "${HAS_GUI}" -eq 1 ]; then
    echo "  - SPI (sudo raspi-config)"
  fi
  if [ "${has_cli}" -eq 1 ]; then
    echo "  - login/boot behaviour and splash screen (sudo raspi-config)"
  fi
  if [ "${HAS_GUI}" -eq 1 ]; then
    echo "  - screen blanking (sudo raspi-config)"
    echo "  - autologin in ${LIGHTDM_CONF}"
    if [ -f "${LIGHTDM_CONF}.bak" ]; then
      echo "    backup: ${LIGHTDM_CONF}.bak (may already contain the autologin)"
    fi
    echo "  - screen locker: Hidden=true in /etc/xdg/autostart/light-locker.desktop"
  fi
  if [ -f "${HOME}/old-crontab.txt" ]; then
    echo "  - crontab backup ${HOME}/old-crontab.txt"
  fi
}

main() {
  require_not_root
  find_installed
  if [ "${HAS_UNIT}" -eq 0 ] && [ "${HAS_CRON}" -eq 0 ] && [ "${#PATHS[@]}" -eq 0 ]; then
    echo "Nothing to remove."
    return 0
  fi

  show_plan
  yes_or_no "Remove these?" || die "Aborting, nothing changed"

  # This script may live below INSTALL_ROOT.
  cd /
  if [ "${HAS_UNIT}" -eq 1 ]; then
    remove_unit
  fi
  if [ "${HAS_CRON}" -eq 1 ]; then
    remove_cron_lines
  fi
  if [ "${#PATHS[@]}" -gt 0 ]; then
    # PaperTTY ran with sudo and may have left files of root.
    rm -rf "${PATHS[@]}" 2>/dev/null || sudo rm -rf "${PATHS[@]}"
  fi

  show_leftovers
  echo ""
  echo "Done. Reboot to stop a PaperTTY that is still running."
}

# One line: bash must not read on after the script is deleted.
main "$@"; exit
