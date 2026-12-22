"""Checks of command line values: a wrong one is refused before the display starts.
Below them, the options several commands share."""
import codecs
import math
import sys
from io import BytesIO

import click
from PIL import Image, ImageColor

from papertty import DEFAULT_FONT

CURSOR_NAMES = ('legacy', 'default', 'block', 'none')
MAX_MHZ = 1000
MAX_TTY_SIZE = 0xFFFF
# time.sleep() overflows on huge values.
MAX_SLEEP = 1e9


def number(kind, valid, allowed):
    """Callback: a number of this kind within range; an empty value counts as not given"""
    def check(ctx, param, value):
        if value is None or value == '':
            return None
        try:
            result = kind(value)
        except ValueError:
            result = None
        if result is None or not valid(result):
            raise click.BadParameter("'{}' must be {}".format(value, allowed))
        return result
    return check


mhz = number(float, lambda v: 0 < v <= MAX_MHZ, "a number above 0, at most {} (MHz, not Hz)".format(MAX_MHZ))
tty_size = number(int, lambda v: 0 <= v <= MAX_TTY_SIZE, "a whole number from 0 to {}".format(MAX_TTY_SIZE))
sleep = number(float, lambda v: 0 <= v <= MAX_SLEEP, "seconds, 0 or more")
width = number(int, lambda v: v >= 1, "a whole number of characters, 1 or more")
rotation = number(int, lambda v: True, "a whole number of degrees, eg. 90, 180 or 270")
angle = number(float, math.isfinite, "a finite number of degrees")
full_every = number(int, lambda v: v != 0, "a whole number, not 0")
fb_number = number(int, lambda v: v >= 0, "a whole number, 0 or more")


def cursor(ctx, param, value):
    """A cursor name, or the number of pixels from the bottom"""
    if value in CURSOR_NAMES:
        return value
    try:
        int(value)
    except ValueError:
        raise click.BadParameter("'{}' must be one of {} or a whole number".format(value, ', '.join(CURSOR_NAMES)))
    return value


def spacing(ctx, param, value):
    """'auto' or a whole number; kept as text, the font decides what 'auto' means"""
    if value == 'auto':
        return value
    try:
        int(value)
    except ValueError:
        raise click.BadParameter("'{}' must be auto or a whole number".format(value))
    return value


def font(ctx, param, value):
    """An empty path would leave the program without a font"""
    if not value:
        raise click.BadParameter("must be the path to a TrueType or PIL font")
    return value


def encoding(ctx, param, value):
    """A text encoding Python knows"""
    try:
        codecs.lookup(value)
        b' '.decode(value, 'replace')
    except (LookupError, UnicodeError):
        raise click.BadParameter("'{}' is not a text encoding, use eg. latin_1, utf-8 or cp437".format(value))
    return value


def color(ctx, param, value):
    """A colour Pillow knows"""
    try:
        ImageColor.getrgb(value)
    except ValueError:
        raise click.BadParameter("'{}' must be a colour name (eg. white) or #rrggbb".format(value))
    return value


def read_image(location):
    """Load the image from a file, or from stdin without a location or with '-'"""
    try:
        if location is None or location == '-':
            # XXX: logging to stdout, in line with the rest of this project
            print('Reading image data from stdin... (set "--image" to load an image from a given file path)')
            image = Image.open(BytesIO(sys.stdin.buffer.read()))
        else:
            image = Image.open(location)
        # decode now: a broken file must not fail after the display started
        image.load()
    except Image.DecompressionBombError as error:
        raise click.BadParameter(str(error), param_hint="'--image'")
    except OSError as error:
        source, reason = location or 'stdin', error.strerror or "not an image Pillow can read"
        raise click.BadParameter("cannot read an image from {}: {}".format(source, reason), param_hint="'--image'")
    return image


def check_fb(fb_num):
    """Refuse a framebuffer that is missing or cannot be read"""
    try:
        for path in ('/sys/class/graphics/fb{}/virtual_size'.format(fb_num), '/dev/fb{}'.format(fb_num)):
            with open(path, 'rb'):
                pass
    except OSError as error:
        raise click.BadParameter(
            "{}. Choose an existing /dev/fbX; without rights, run with sudo or add the user to group video".format(error),
            param_hint="'--fb-num'")


def vcom(ctx, param, value):
    """Refuse a VCOM that is not positive"""
    if value is not None and value <= 0:
        raise click.BadParameter("must be positive (eg. for -1.46V, set --vcom 1460)")
    return value


def moved_vcom(ctx, param, value):
    """Name the place of --vcom to callers that still give it after the command"""
    if value is not None:
        raise click.UsageError("--vcom goes before the command (eg. for -1.46V: --vcom 1460 {})".format(ctx.info_name))


def together(*options):
    """Several options as one decorator, listed in --help in this order"""
    def decorate(command):
        for option in reversed(options):
            command = option(command)
        return command
    return decorate


text_look = together(
    click.option('--font', default=DEFAULT_FONT, callback=font, help='Path to a TrueType or PIL font', show_default=True),
    click.option('--size', 'fontsize', default=8, help='Font size', show_default=True),
    click.option('--no-rotate', '--portrait', 'portrait', default=False, is_flag=True,
                 help='Render text along the native panel axes without rotating it 90 degrees (upstream: --portrait). On landscape-native panels like IT8951 this reads as landscape'),
    click.option('--spacing', default='0', callback=spacing, help='Line spacing for the text, "auto" to automatically determine a good value', show_default=True),
)

folding = together(
    click.option('--width', default=None, callback=width, help='Fit to width [default: display width / font width]'),
    click.option('--nofold', default=False, is_flag=True, help="Don't fold the input", show_default=True),
)

flips = together(
    click.option('--flipx', default=False, is_flag=True, help='Flip X axis (EXPERIMENTAL/BROKEN)', show_default=False),
    click.option('--flipy', default=False, is_flag=True, help='Flip Y axis (EXPERIMENTAL/BROKEN)', show_default=False),
)
