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

"""Ambient light sensor (TSL2591 on I2C on the real clock)."""

from typing import Protocol


class LightSensor(Protocol):

    @property
    def visible(self) -> int:
        """Raw visible light, same scale as adafruit_tsl2591.TSL2591.visible."""
        ...


class RealLightSensor:
    """TSL2591 on the default I2C bus, via Adafruit Blinka."""

    def __init__(self) -> None:
        import adafruit_tsl2591
        import board

        self._sensor = adafruit_tsl2591.TSL2591(board.I2C())

    @property
    def visible(self) -> int:
        return self._sensor.visible
