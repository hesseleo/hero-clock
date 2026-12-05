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

"""Hardware abstraction layer of the HeRoClock firmware.

The rest of the firmware talks to the hardware only through this package.
Hardware libraries are imported lazily by the real implementations, so the
firmware can run fully simulated without them (see docs/simulation.md).
"""

from heroclock.config import ledstrip_config
from heroclock.hal.config import DEVICES
from heroclock.hal.encoder import ButtonCallback, Encoder, RotaryCallback
from heroclock.hal.leds import LedStrip
from heroclock.hal.light import LightSensor
from heroclock.hal.network import Network


class Hardware:
    """Creates the devices of the clock, real or simulated (see hal.config)."""

    def __init__(self, simulated: frozenset = frozenset()) -> None:
        self.simulated = simulated

    def describe(self) -> str:
        return " ".join("%s=%s" % (d, "simulated" if d in self.simulated else "real") for d in DEVICES)

    def createLedStrips(self) -> tuple[LedStrip, LedStrip]:
        """Return the (front, back) LED strips."""
        if "leds" in self.simulated:
            from heroclock.hal.sim.devices import SimLedStrip
            return (SimLedStrip("front", ledstrip_config.LED_FRONT_COUNT),
                    SimLedStrip("back", ledstrip_config.LED_BACK_COUNT))
        from heroclock.hal.leds import RealLedStrip
        front = RealLedStrip(ledstrip_config.LED_FRONT_COUNT, ledstrip_config.LED_FRONT_PIN,
                             ledstrip_config.LED_FRONT_PWM_CHANNEL)
        back = RealLedStrip(ledstrip_config.LED_BACK_COUNT, ledstrip_config.LED_BACK_PIN,
                            ledstrip_config.LED_BACK_PWM_CHANNEL)
        return front, back

    def createLightSensor(self) -> LightSensor:
        if "light" in self.simulated:
            from heroclock.hal.sim.devices import SimLightSensor
            return SimLightSensor()
        from heroclock.hal.light import RealLightSensor
        return RealLightSensor()

    def createEncoder(self, rotaryCallback: RotaryCallback, buttonCallback: ButtonCallback) -> Encoder:
        if "encoder" in self.simulated:
            from heroclock.hal.sim.devices import SimEncoder
            return SimEncoder(rotaryCallback, buttonCallback)
        from heroclock.hal.encoder import RealEncoder
        return RealEncoder(rotaryCallback, buttonCallback)

    def createNetwork(self) -> Network:
        if "wifi" in self.simulated:
            from heroclock.hal.sim.devices import SimNetwork
            return SimNetwork()
        from heroclock.hal.network import RealNetwork
        return RealNetwork()
