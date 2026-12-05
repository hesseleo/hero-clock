# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, see <https://www.gnu.org/licenses/>.

"""Physical layout of the clock: letters of the front and LED wiring.

Single source of truth for the simulator. The letters are those of the real
front (V3, April 2022); time_words.py writes the filler letters as '.'.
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
# line: pixels 0-12 left strip from the bottom up, 13-25 right strip from the
# top down.
BACK_SIDE_LENGTH = 13


def backPixelToPosition(pixel: int) -> tuple[str, int]:
    """(side, position from the bottom) of a back pixel."""
    if pixel < BACK_SIDE_LENGTH:
        return "left", pixel
    return "right", 2 * BACK_SIDE_LENGTH - 1 - pixel
