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

import os
import sys

import pytest

# firmware modules are imported as top-level modules (like main.py does)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hal.sim.front import COLUMNS, FRONT_LETTERS, ROWS  # noqa: E402


def frontText(matrix) -> str:
    """Words lit by a 10 x 11 matrix, row by row (gaps separate words)."""
    words = []
    for r in range(ROWS):
        current = ""
        for c in range(COLUMNS):
            if matrix[r][c]:
                current += FRONT_LETTERS[r][c]
            elif current:
                words.append(current)
                current = ""
        if current:
            words.append(current)
    return " ".join(words)


@pytest.fixture
def bareWordClock():
    """WordClock without __init__: no timers, threads, config file or strips.

    Tests set the (name mangled) attributes the method under test needs.
    """
    from wordclock import WordClock

    def make(**attributes):
        clock = object.__new__(WordClock)
        for name, value in attributes.items():
            setattr(clock, "_WordClock__" + name, value)
        return clock
    return make
