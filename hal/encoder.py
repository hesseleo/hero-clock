# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Rotary encoder with push button (KY-040 on the real clock)."""

from typing import Callable, Protocol

import config.wordclock_config as wordclock_config

RotaryCallback = Callable[[bool], None]   # clockwise: bool
ButtonCallback = Callable[[bool], None]   # pressed: bool


class Encoder(Protocol):

    def close(self) -> None: ...


class RealEncoder:
    """KY-040 on the GPIOs from config/wordclock_config.py, via hero_ky040 (libgpiod)."""

    def __init__(self, rotaryCallback: RotaryCallback, buttonCallback: ButtonCallback) -> None:
        from hero_ky040 import Encoder as KY040

        self._encoder = KY040(wordclock_config.PIN_CLK, wordclock_config.PIN_DT,
                              wordclock_config.PIN_BUTTON, rotaryCallback, buttonCallback, "BCM")

    def close(self) -> None:
        self._encoder.close()
