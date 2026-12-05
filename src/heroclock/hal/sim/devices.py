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

"""Simulated LED strips, light sensor, encoder and network."""

import logging

from heroclock.hal.sim.state import FAKE_NETWORKS, WIFI_ACCESS_POINT, WIFI_CLIENT, state


class SimLedStrip:
    """Keeps the pixels in memory; show() publishes what a real strip would display."""

    def __init__(self, name: str, count: int) -> None:
        self._name = name
        self._pixels = [0] * count
        self._brightness = 255

    def begin(self) -> None:
        self.show()

    def numPixels(self) -> int:
        return len(self._pixels)

    def setBrightness(self, brightness: int) -> None:
        self._brightness = brightness

    def setPixelColor(self, n: int, color: int) -> None:
        self._pixels[n] = color

    def show(self) -> None:
        state.publishStrip(self._name, self._pixels, self._brightness)


class SimLightSensor:

    @property
    def visible(self) -> int:
        return state.visible


class SimEncoder:
    """Rotation and button events come from the /sim web view."""

    def __init__(self, rotaryCallback, buttonCallback) -> None:
        state.registerEncoder(rotaryCallback, buttonCallback)

    def close(self) -> None:
        state.unregisterEncoder()


class SimNetwork:
    """Wi-Fi client / access point without NetworkManager."""

    def hotspotIsActive(self) -> bool:
        return state.wifiMode == WIFI_ACCESS_POINT

    def restartHotspotService(self) -> None:
        # like herohotspot: without a known network in range the clock opens the access point
        known = set(state.snapshot()["knownNetworks"]) & set(FAKE_NETWORKS)
        if not known and state.wifiMode == WIFI_CLIENT:
            logging.info("SIM NETWORK: no known network in range, starting access point")
            state.setWifiMode(WIFI_ACCESS_POINT)

    def getAvailableWifiNetworks(self, wifiList: list) -> bool:
        for ssid, bars in FAKE_NETWORKS.items():
            wifiList.append(ssid)
            wifiList.append(bars)
        return False

    def connectNewWifi(self, ssid: str, password: str) -> int:
        return state.connectWifi(ssid, password)

    def setToDefault(self) -> None:
        state.forgetNetworks()
