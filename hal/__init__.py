# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Hardware abstraction layer of the HeRoClock firmware.

The rest of the firmware talks to the hardware only through this package.
Hardware libraries are imported lazily by the real implementations, so the
firmware can run fully simulated without them (see docs/simulation.md).
"""

import config.ledstrip_config as ledstrip_config
from hal.config import DEVICES
from hal.encoder import ButtonCallback, Encoder, RotaryCallback
from hal.leds import LedStrip
from hal.light import LightSensor
from hal.network import Network


class Hardware:
    """Creates the devices of the clock, real or simulated (see hal.config)."""

    def __init__(self, simulated: frozenset = frozenset()) -> None:
        self.simulated = simulated

    def describe(self) -> str:
        return " ".join("%s=%s" % (d, "simulated" if d in self.simulated else "real") for d in DEVICES)

    def _checkReal(self, device: str) -> None:
        if device in self.simulated:
            raise NotImplementedError("simulation of '%s' is not implemented yet" % device)

    def createLedStrips(self) -> tuple[LedStrip, LedStrip]:
        """Return the (front, back) LED strips."""
        self._checkReal("leds")
        from hal.leds import RealLedStrip
        front = RealLedStrip(ledstrip_config.LED_FRONT_COUNT, ledstrip_config.LED_FRONT_PIN,
                             ledstrip_config.LED_FRONT_PWM_CHANNEL)
        back = RealLedStrip(ledstrip_config.LED_BACK_COUNT, ledstrip_config.LED_BACK_PIN,
                            ledstrip_config.LED_BACK_PWM_CHANNEL)
        return front, back

    def createLightSensor(self) -> LightSensor:
        self._checkReal("light")
        from hal.light import RealLightSensor
        return RealLightSensor()

    def createEncoder(self, rotaryCallback: RotaryCallback, buttonCallback: ButtonCallback) -> Encoder:
        self._checkReal("encoder")
        from hal.encoder import RealEncoder
        return RealEncoder(rotaryCallback, buttonCallback)

    def createNetwork(self) -> Network:
        self._checkReal("wifi")
        from hal.network import RealNetwork
        return RealNetwork()
