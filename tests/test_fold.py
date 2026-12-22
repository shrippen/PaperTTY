"""Folding text to the width of the display."""
import pytest

from papertty.papertty import PaperTTY


@pytest.mark.parametrize("text, folded", [
    ("one\ntwo", "one\ntwo"),
    ("one\n\ntwo\n", "one\n\ntwo"),
    ("abcdefg\nhi", "abcde\nfg\nhi"),
    ("abcde\nfghij", "abcde\nfghij"),
])
def test_fold_keeps_line_breaks(text, folded):
    assert PaperTTY.fold(text, width=5) == folded
