"""The virtual console: check its devices, read its content and cursor."""
import os
import struct

VCSA_MAJOR = 7
TTY_MAJOR = 4
VCSA_MINORS = range(128, 192)
TTY_MINORS = range(1, 64)

REMEDY = "use --vcsa /dev/vcsa[1-63] and run with sudo or add the user to group tty"


def valid_vcsa(vcsa, tty):
    """Check that the vcsa device and associated terminal seem sane, print what is wrong"""
    try:
        vs = os.stat(vcsa)
        ts = os.stat(tty)
    except OSError as error:
        print("--vcsa: {} - {}".format(error, REMEDY))
        return False

    vcsa_major, vcsa_minor = os.major(vs.st_rdev), os.minor(vs.st_rdev)
    tty_major, tty_minor = os.major(ts.st_rdev), os.minor(ts.st_rdev)
    if not (vcsa_major == VCSA_MAJOR and vcsa_minor in VCSA_MINORS):
        print("--vcsa: not a valid vcsa device node: {} ({}/{}) - {}".format(vcsa, vcsa_major, vcsa_minor, REMEDY))
        return False

    try:
        with open(vcsa, 'rb'):
            pass
    except OSError as error:
        print("--vcsa: no read access, {} - {}".format(error, REMEDY))
        return False

    if not (tty_major == TTY_MAJOR and tty_minor in TTY_MINORS):
        print("Not a valid TTY device node: {}".format(vcsa))
    if not os.access(tty, os.W_OK):
        print("No write access to {} so cannot set terminal size, maybe run with sudo?".format(tty))
    return True


def read_console(vcsa, vcsudev, character_width, encoding):
    """Return the text of a console, a line per row, and its cursor (x, y, character).

    vcsudev is /dev/vcsu* (character_width 4, UTF-32) or /dev/vcs* (1, `encoding`).
    """
    with open(vcsa, 'rb') as f:
        with open(vcsudev, 'rb') as vcsu:
            # read the first 4 bytes to get the console attributes
            attributes = f.read(4)
            rows, cols, x, y = list(map(ord, struct.unpack('cccc', attributes)))

            # read from the text buffer
            buff = vcsu.read()

    if character_width == 4:
        # work around weird bug
        buff = buff.replace(b'\x20\x20\x20\x20', b'\x20\x00\x00\x00')
        encoding = 'utf_32'
    # find character under cursor (in case using a non-fixed width font)
    char_under_cursor = buff[character_width * (y * rows + x):character_width * (y * rows + x + 1)]
    cursor = (x, y, char_under_cursor.decode(encoding, 'ignore'))
    # add newlines per column count
    line = cols * character_width
    text = ''.join([buff[i:i + line].decode(encoding, 'replace') + '\n' for i in range(0, len(buff), line)])
    return text, cursor
