#!/bin/bash
# PaperTTY startup script. The installer fills in the values below;
# edit them afterwards as you like.
#
# IT8951 panels need VCOM from the FPC cable label (positive millivolts).
# Example: panel prints -1.45V -> VCOM="1450"

set -eu
PAPERTTTY_BIN="@PAPERTTTY_BIN@"
DRIVER="@DRIVER@"
FONT="@FONT@"
EXTRA_ARGS="@EXTRA_ARGS@"
VCOM="@VCOM@"

if [ ! -x "${PAPERTTTY_BIN}" ]; then
  echo "PaperTTY binary not found at ${PAPERTTTY_BIN}" >&2
  exit 1
fi

if [ "${DRIVER^^}" = "IT8951" ] && [ -z "${VCOM}" ]; then
  echo "VCOM is not set. Read it from the panel FPC label" >&2
  echo "(e.g. -1.45V -> 1450) and set VCOM in this script." >&2
  exit 1
fi

if [ -n "${VCOM}" ]; then
  # shellcheck disable=SC2086
  exec sudo env PYTHONUNBUFFERED=1 "${PAPERTTTY_BIN}" --driver "${DRIVER}" --vcom "${VCOM}" terminal --font "${FONT}" ${EXTRA_ARGS}
fi

# shellcheck disable=SC2086
exec sudo env PYTHONUNBUFFERED=1 "${PAPERTTTY_BIN}" --driver "${DRIVER}" terminal --font "${FONT}" ${EXTRA_ARGS}
