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

"""Time -> words on the front, read back from the real letters."""

import datetime

import pytest

from conftest import frontText


def text(clock, hour, minute):
    return frontText(clock._WordClock__getMatrixFromTime(datetime.time(hour, minute)))


@pytest.fixture
def clock(bareWordClock):
    """Default user config: ES IST, GENAU and ZWANZIG enabled."""
    return bareWordClock(customItIs=True, customExact=True, customTwenty=True)


@pytest.mark.parametrize("hour, minute, expected", [
    (1, 0, "GENAU EIN UHR"),
    (1, 5, "GENAU FÜNF NACH EINS"),
    (2, 10, "GENAU ZEHN NACH ZWEI"),
    (3, 15, "GENAU VIERTEL NACH DREI"),
    (4, 20, "GENAU ZWANZIG NACH VIER"),
    (5, 25, "GENAU FÜNF VOR HALB SECHS"),
    (6, 30, "GENAU HALB SIEBEN"),
    (7, 35, "GENAU FÜNF NACH HALB ACHT"),
    (8, 40, "GENAU ZWANZIG VOR NEUN"),
    (9, 45, "GENAU DREIVIERTEL ZEHN"),
    (10, 50, "GENAU ZEHN VOR ELF"),
    (11, 55, "GENAU FÜNF VOR ZWÖLF"),
    (12, 0, "GENAU ZWÖLF UHR"),
    (0, 0, "GENAU ZWÖLF UHR"),
    (13, 2, "ES IST FÜNF NACH EINS"),      # rounded up to the next five minutes
    (18, 37, "ES IST ZWANZIG VOR SIEBEN"),
    (23, 58, "ES IST ZWÖLF UHR"),
])
def test_default_config(clock, hour, minute, expected):
    assert text(clock, hour, minute) == expected


def test_without_twenty(bareWordClock):
    clock = bareWordClock(customItIs=True, customExact=False, customTwenty=False)
    assert text(clock, 4, 20) == "ES IST ZEHN VOR HALB FÜNF"
    assert text(clock, 8, 40) == "ES IST ZEHN NACH HALB NEUN"


def test_without_addons(bareWordClock):
    clock = bareWordClock(customItIs=False, customExact=False, customTwenty=True)
    assert text(clock, 6, 30) == "HALB SIEBEN"


def test_every_minute_shows_an_hour(clock):
    hours = {"EIN", "EINS", "ZWEI", "DREI", "VIER", "FÜNF", "SECHS", "SIEBEN",
             "ACHT", "NEUN", "ZEHN", "ELF", "ZWÖLF"}
    for hour in range(24):
        for minute in range(60):
            words = text(clock, hour, minute).split()
            assert words[-1] in hours or words[-1] == "UHR", (hour, minute, words)
