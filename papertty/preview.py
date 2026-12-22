"""The preview command: save what a display would show as a PNG, without the display.

    console / stdin -> PaperTTY.showtext -> Canvas (a driver in memory) -> PNG
"""
import re
import sys

import click

from papertty import options
from papertty.console import read_console
from papertty.drivers.drivers_base import Canvas

DEFAULT_FILE = "preview.png"


def parse_size(ctx, param, value):
    """'800x480' -> (800, 480)"""
    if value is None:
        return None

    match = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", value)
    if not match:
        raise click.BadParameter("expected WIDTHxHEIGHT, e.g. 1872x1404")
    return int(match[1]), int(match[2])


def use_canvas(ptty, resolution):
    """Swap the display of `ptty` for a Canvas that draws like it; return the Canvas."""
    panel = ptty.driver
    size = resolution or (panel.width, panel.height)
    if None in size:
        raise click.UsageError("This driver learns its size from the display: give --resolution WIDTHxHEIGHT")

    # What showtext asks a driver about, so it takes the same path as for the display.
    canvas = Canvas(*size)
    for name in ("supports_partial", "supports_multi_draw", "supports_1bpp", "enable_1bpp",
                 "align_1bpp_width", "align_1bpp_height"):
        setattr(canvas, name, getattr(panel, name))

    # Like IT8951.init(): in 1bpp mode only an aligned part of the panel is used.
    if canvas.supports_1bpp and canvas.enable_1bpp:
        canvas.width -= canvas.width % canvas.align_1bpp_width
        canvas.height -= canvas.height % canvas.align_1bpp_height

    ptty.driver = canvas
    ptty.initialized = True
    return canvas


def read_vcsa(ptty, vcsa):
    """Read the console once, as `terminal` does."""
    if not ptty.valid_vcsa(vcsa):
        raise click.ClickException("Not a usable console: {}".format(vcsa))

    character_width, vcsudev = ptty.vcsudev(vcsa)
    return read_console(vcsa, vcsudev, character_width, ptty.encoding)


@click.command()
@click.argument('out', default=DEFAULT_FILE, type=click.Path(dir_okay=False))
@click.option('--vcsa', default=None, type=click.Path(exists=True),
              help='Show this console (/dev/vcsa[1-63]) with its cursor instead of stdin')
@click.option('--resolution', default=None, callback=parse_size, metavar='WIDTHxHEIGHT',
              help="Panel size [default: the driver's; required for IT8951]")
@options.text_look
@options.folding
@options.flips
@click.pass_obj
def preview(settings, out, vcsa, resolution, font, fontsize, width, nofold, portrait, flipx, flipy, spacing):
    """Save stdin or a console as a PNG, without a display (default: preview.png).

    The picture is what the panel would get, in its native orientation: without
    --portrait the text is rotated by 90 degrees. --width and --nofold apply to
    stdin only.
    """
    settings.args.update(font=font, fontsize=fontsize, spacing=spacing)
    if vcsa:
        settings.args['cursor'] = 'default'

    ptty = settings.get_tty()
    canvas = use_canvas(ptty, resolution)

    cursor = None
    if vcsa:
        text, cursor = read_vcsa(ptty, vcsa)
    else:
        text = sys.stdin.read()
        if not nofold:
            text = ptty.fold_input(text, width, portrait)

    ptty.showtext(text, fill=ptty.black, cursor=cursor, portrait=portrait, flipx=flipx, flipy=flipy)

    try:
        canvas.frame_buffer.save(out, format="PNG")
    except OSError as error:
        raise click.FileError(out, hint=error.strerror) from error
    click.echo("Saved {}".format(out))
