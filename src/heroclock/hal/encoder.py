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

"""Rotary encoder with push button (KY-040 on the real clock)."""

from typing import Callable, Protocol

from heroclock.config import wordclock_config

RotaryCallback = Callable[[bool], None]   # clockwise: bool
ButtonCallback = Callable[[bool], None]   # pressed: bool


class Encoder(Protocol):

    def close(self) -> None: ...


class RealEncoder:
    """KY-040 on the GPIOs from heroclock/config/wordclock_config.py, via hero_ky040 (libgpiod)."""

    def __init__(self, rotaryCallback: RotaryCallback, buttonCallback: ButtonCallback) -> None:
        from hero_ky040 import Encoder as KY040

        self._encoder = KY040(wordclock_config.PIN_CLK, wordclock_config.PIN_DT,
                              wordclock_config.PIN_BUTTON, rotaryCallback, buttonCallback, "BCM")

    def close(self) -> None:
        self._encoder.close()
