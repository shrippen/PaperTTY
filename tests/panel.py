"""A display that keeps its picture, like e-paper, and refuses to be drawn on outside its edges."""
from PIL import Image

from papertty.drivers.drivers_base import SpecialDriver

WIDTH, HEIGHT = 80, 48


class Panel(SpecialDriver):
    """Takes partial updates, so it covers the path of the drivers with partial refresh."""

    def __init__(self):
        super().__init__("Panel", WIDTH, HEIGHT)
        self.supports_partial = True
        # What stood there before the program started: all black.
        self.picture = Image.new("1", (WIDTH, HEIGHT), self.black)
        self.boxes = []

    def init(self, **kwargs):
        pass

    def draw(self, x, y, image):
        box = (x, y, x + image.width, y + image.height)
        assert 0 <= box[0] < box[2] <= WIDTH and 0 <= box[1] < box[3] <= HEIGHT, box
        assert x % 8 == 0 and image.width % 8 == 0, box

        self.picture.paste(image, (x, y))
        self.boxes.append(box)
