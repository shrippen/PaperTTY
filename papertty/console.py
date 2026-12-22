"""The virtual console: check its devices."""
import os

VCSA_MAJOR = 7
TTY_MAJOR = 4
VCSA_MINORS = range(128, 191)
TTY_MINORS = range(1, 63)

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
