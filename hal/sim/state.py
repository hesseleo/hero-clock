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

"""Shared state of the simulated devices, read and changed by the /sim web view."""

import threading
import time
from typing import Callable, Optional

import config.wordclock_config as wordclock_config

WIFI_CLIENT = "client"
WIFI_ACCESS_POINT = "ap"

# fake Wi-Fi networks in range: ssid -> signal bars
FAKE_NETWORKS = {"MyWifi": 4, "Nachbar": 2, "FRITZ!Box 7590": 3, "Gast": 1}
MIN_PASSWORD_LENGTH = 8


class SimState:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._strips: dict = {}
        self._visible = 5_000_000           # raw TSL2591 value, medium room light
        self._wifiMode = WIFI_CLIENT
        self._knownNetworks = {"MyWifi"}
        self._rotaryCallback: Optional[Callable[[bool], None]] = None
        self._buttonCallback: Optional[Callable[[bool], None]] = None
        self._version = 0

    # LEDs --------------------------------------------------------------------
    def publishStrip(self, name: str, pixels: list, brightness: int) -> None:
        with self._lock:
            self._strips[name] = {"pixels": list(pixels), "brightness": brightness}
            self._version += 1

    # light sensor ------------------------------------------------------------
    @property
    def visible(self) -> int:
        with self._lock:
            return self._visible

    def setVisible(self, value: int) -> None:
        with self._lock:
            self._visible = max(0, int(value))
            self._version += 1

    # encoder -----------------------------------------------------------------
    def registerEncoder(self, rotaryCallback, buttonCallback) -> None:
        with self._lock:
            self._rotaryCallback, self._buttonCallback = rotaryCallback, buttonCallback

    def unregisterEncoder(self) -> None:
        with self._lock:
            self._rotaryCallback = self._buttonCallback = None

    def encoderAction(self, action: str) -> None:
        """cw, ccw, press, release or hold (press + release after the hold delay)."""
        with self._lock:
            rotary, button = self._rotaryCallback, self._buttonCallback
        if rotary is None or button is None:
            raise RuntimeError("encoder is not simulated")
        if action == "cw":
            rotary(True)
        elif action == "ccw":
            rotary(False)
        elif action == "press":
            button(True)
        elif action == "release":
            button(False)
        elif action == "hold":
            button(True)
            threading.Timer(wordclock_config.BUTTON_HOLD_DELAY_S + 0.3, button, (False,)).start()
        else:
            raise ValueError("unknown encoder action: %s" % action)

    # Wi-Fi -------------------------------------------------------------------
    @property
    def wifiMode(self) -> str:
        with self._lock:
            return self._wifiMode

    def setWifiMode(self, mode: str) -> None:
        if mode not in (WIFI_CLIENT, WIFI_ACCESS_POINT):
            raise ValueError("unknown Wi-Fi mode: %s" % mode)
        with self._lock:
            self._wifiMode = mode
            self._version += 1

    def connectWifi(self, ssid: str, password: str) -> int:
        """Same error codes as RealNetwork.connectNewWifi()."""
        time.sleep(1)                                   # connecting takes a moment
        if ssid not in FAKE_NETWORKS:
            return 10                                   # nmcli: no network with this SSID
        if len(password) < MIN_PASSWORD_LENGTH:
            return 99                                   # password too short
        with self._lock:
            self._knownNetworks.add(ssid)
            self._wifiMode = WIFI_CLIENT
            self._version += 1
        return 0

    def forgetNetworks(self) -> None:
        with self._lock:
            self._knownNetworks.clear()
            self._version += 1

    # snapshot for the web view -----------------------------------------------
    def snapshot(self) -> dict:
        with self._lock:
            return {
                "version": self._version,
                "strips": {k: dict(v) for k, v in self._strips.items()},
                "visible": self._visible,
                "wifiMode": self._wifiMode,
                "knownNetworks": sorted(self._knownNetworks),
                "encoder": self._rotaryCallback is not None,
            }


state = SimState()
