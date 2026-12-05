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

"""Wi-Fi client (wlan0) and access point (wlan1, USB dongle) via NetworkManager."""

import logging
import subprocess
import time
from typing import Protocol

HOTSPOT_CONNECTION = "herohotspot"
HOTSPOT_SERVICE = HOTSPOT_CONNECTION + ".service"
HOTSPOT_SSID = "HeRoClock"
CLIENT_INTERFACE = "wlan0"
HOTSPOT_INTERFACE = "wlan1"


class Network(Protocol):

    def hotspotIsActive(self) -> bool: ...

    def restartHotspotService(self) -> None:
        """Let the hotspot service decide between known Wi-Fi and access point."""
        ...

    def getAvailableWifiNetworks(self, wifiList: list) -> bool:
        """Append ssid, signal bars, ssid, ... to wifiList. Returns True on error."""
        ...

    def connectNewWifi(self, ssid: str, password: str) -> int:
        """Connect to a new Wi-Fi. Returns 0 on success, an error code otherwise."""
        ...

    def setToDefault(self) -> None:
        """Delete all connections except the hotspot."""
        ...


class RealNetwork:
    """NetworkManager (nmcli) and the herohotspot systemd service."""

    def hotspotIsActive(self) -> bool:
        nmcli = subprocess.run(["nmcli", "-g", "general.state", "device", "show", HOTSPOT_INTERFACE],
                               capture_output=True, text=True)
        output: str = nmcli.stdout
        curConState = (int(output.split(" ", 2)[0]) == 100)
        logging.debug("AUTOHOTSPOT: curConState=" + str(curConState))
        return curConState

    def restartHotspotService(self) -> None:
        subprocess.run(["systemctl", "restart", HOTSPOT_SERVICE])

    def connectNewWifi(self, ssid: str, password: str) -> int:
        # remove connection if it already exists
        _ = subprocess.run(["nmcli", "con", "delete", ssid])
        # try to connect to wifi
        result = subprocess.run(["nmcli", "-t", "-w", "10", "dev", "wifi", "connect", ssid,
                                 "password", password, "ifname", CLIENT_INTERFACE],
                                capture_output=True, text=True)
        int_err = result.returncode

        if (int_err == 0):
            # ceck special case: password to short -> no error in result.returncode
            if (result.stdout.split(":", 2)[0] == "Error"):
                # connection failed password to short
                logging.debug("CONNECT WIFI: password to short")
                int_err = 99
                # remove created connection
                _ = subprocess.run(["nmcli", "con", "delete", ssid])
            else:
                # connection established correctly
                logging.debug("CONNECT WIFI: new wifi connection created")
        else:
            # connection failed e.g. password is wrong
            logging.debug("CONNECT WIFI: unknown connection error e.g. password wrong")
            # remove created connection
            _ = subprocess.run(["nmcli", "con", "delete", ssid])

        return int_err

    def setToDefault(self) -> None:
        # delete all connections exept from herohotspot
        nmcli = subprocess.run(["nmcli", "-t", "-f", "NAME", "con", "show"], capture_output=True, text=True)
        output: str = nmcli.stdout
        for elem in output.splitlines():
            if (elem != HOTSPOT_CONNECTION): _ = subprocess.run(["nmcli", "con", "delete", elem])

    def getAvailableWifiNetworks(self, wifiList: list) -> bool:
        maxRetry = 5
        output: str = NotImplemented

        for x in range(maxRetry):
            nmcli = subprocess.run(["nmcli", "-t", "-f", "SSID,BARS", "dev", "wifi", "list",
                                    "--rescan", "yes", "ifname", CLIENT_INTERFACE],
                                   capture_output=True, text=True)
            output = nmcli.stdout

            # scanning WiFi worked, leave retry loop
            if (nmcli.returncode == 0): break
            # return error = true if we reach maxRetry and still getting error on wifi scanning
            if (x == (maxRetry-1)): return True
            # if not wait 200 ms
            time.sleep(0.2)

        for elem in output.splitlines():
            ssid = elem.split(":", 2)[0]
            quality = elem.split(":", 2)[1].count('*')
            if (ssid != HOTSPOT_SSID):
                wifiList.append(ssid)
                wifiList.append(quality)

        return False
