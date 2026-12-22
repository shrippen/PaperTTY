"""Paths that several modules share."""
import os

RESOURCE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources")
DEFAULT_FONT = os.path.join(RESOURCE_PATH, "tom-thumb.pil")
