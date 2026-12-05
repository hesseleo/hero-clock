# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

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
