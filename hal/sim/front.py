# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Physical layout of the clock: letters of the front and LED wiring.

Single source of truth for the simulator. The letters are those of the real
front (V3, April 2022); time2Word.py writes the filler letters as '.'.
"""

ROWS = 10
COLUMNS = 11

FRONT_LETTERS = (
    "ESKISTGENAU",
    "ZEHNZWANZIG",
    "DREIVIERTEL",
    "FÜNFTVORJXA",
    "GNACHXHALBR",
    "ZWEINSIEBEN",
    "MZWÖLFKFÜNF",
    "VIERDREIELF",
    "ZEHNEUNACHT",
    "VSECHSFNUHR",
)


def frontPixelToCell(pixel: int) -> tuple[int, int]:
    """(row, column) of a front pixel, row 0 = top.

    Inverse of the wiring in WordClock.updateFront(): the strip runs column by
    column, even columns bottom-up, odd columns top-down.
    """
    column, offset = divmod(pixel, ROWS)
    row = ROWS - 1 - offset if column % 2 == 0 else offset
    return row, column


# Back light: two strips behind the left and right edge, chained on one data
# line. ASSUMPTION (to be verified on the real clock): pixels 0-12 left,
# 13-25 right, both strips starting at the bottom.
BACK_SIDE_LENGTH = 13


def backPixelToPosition(pixel: int) -> tuple[str, int]:
    """(side, position from the bottom) of a back pixel."""
    side = "left" if pixel < BACK_SIDE_LENGTH else "right"
    return side, pixel % BACK_SIDE_LENGTH
