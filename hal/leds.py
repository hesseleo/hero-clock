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

"""LED strips (SK6812 RGBW, driven by rpi_ws281x on the real clock)."""

from typing import Protocol

import config.ledstrip_config as ledstrip_config


class LedStrip(Protocol):
    """The part of the rpi_ws281x PixelStrip API the firmware uses."""

    def begin(self) -> None: ...
    def numPixels(self) -> int: ...
    def setBrightness(self, brightness: int) -> None: ...
    def setPixelColor(self, n: int, color: int) -> None: ...
    def show(self) -> None: ...


class RealLedStrip:
    """LED strip on a PWM channel of the Raspberry Pi, via rpi_ws281x."""

    def __init__(self, count: int, pin: int, pwmChannel: int) -> None:
        from rpi_ws281x import PixelStrip, ws

        self._strip = PixelStrip(
            count, pin, ledstrip_config.LED_FREQ_HZ, ledstrip_config.LED_DMA,
            ledstrip_config.LED_INVERT, 0, pwmChannel,
            getattr(ws, ledstrip_config.LED_STRIP_TYPE))

    def begin(self) -> None:
        self._strip.begin()

    def numPixels(self) -> int:
        return self._strip.numPixels()

    def setBrightness(self, brightness: int) -> None:
        self._strip.setBrightness(brightness)

    def setPixelColor(self, n: int, color: int) -> None:
        self._strip.setPixelColor(n, color)

    def show(self) -> None:
        self._strip.show()
