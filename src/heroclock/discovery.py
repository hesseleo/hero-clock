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

"""Announce the clock in the local network via mDNS / DNS-SD (Zeroconf).

The app finds clocks by browsing for the service type _heroclock._tcp, so it
does not depend on the DNS of the router. See docs/discovery.md.
"""

import atexit
import ipaddress
import logging
import threading
import uuid

SERVICE_TYPE = "_heroclock._tcp.local."
API_VERSION = "1"
MAC_INTERFACE = "wlan0"
ADDRESS_CHECK_INTERVAL_S = 15


def macAddress(interface: str = MAC_INTERFACE) -> str:
    """MAC address of the Wi-Fi client interface as 12 lower case hex digits.

    Falls back to a MAC address of the host (uuid.getnode), e.g. on a
    development machine running the simulation.
    """
    try:
        with open("/sys/class/net/%s/address" % interface) as file:
            mac = file.read().strip().replace(":", "").lower()
        if len(mac) == 12 and mac != "000000000000":
            return mac
    except OSError:
        pass
    return "%012x" % uuid.getnode()


def ipv4Addresses() -> list:
    """IPv4 addresses of all interfaces, without loopback and link-local."""
    import ifaddr

    addresses = set()
    for adapter in ifaddr.get_adapters():
        for ip in adapter.ips:
            if not isinstance(ip.ip, str):          # IPv6 entries are tuples
                continue
            address = ipaddress.IPv4Address(ip.ip)
            if not (address.is_loopback or address.is_link_local):
                addresses.add(ip.ip)
    return sorted(addresses)


class Announcer:
    """Registers the clock as _heroclock._tcp service and keeps it up to date.

    The addresses are checked periodically: after a change (DHCP, access point
    on wlan1 started or stopped) the service is registered again on a new
    Zeroconf instance, because Zeroconf only joins the multicast group on the
    interfaces that exist when it is created.
    """

    def __init__(self, port: int, simulated: bool, mac: str = None) -> None:
        mac = mac or macAddress()
        suffix = mac[-4:].upper()
        self.name = "HeRoClock-" + suffix
        self.server = "heroclock-%s.local." % suffix.lower()
        self.port = port
        self.properties = {"api": API_VERSION, "id": mac, "sim": "1" if simulated else "0"}
        self._zeroconf = None
        self._info = None
        self._addresses: list = []
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def start(self) -> None:
        try:
            import zeroconf  # noqa: F401
        except ImportError:
            logging.warning("DISCOVERY: python zeroconf is not installed, the clock is not announced")
            return
        threading.Thread(target=self._run, name="discovery", daemon=True).start()
        atexit.register(self.stop)

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            self._unregister()

    def _run(self) -> None:
        while not self._stop.is_set():
            self.checkAddresses()
            self._stop.wait(ADDRESS_CHECK_INTERVAL_S)

    def checkAddresses(self) -> None:
        """(Re-)register the service when the addresses of the host have changed."""
        addresses = ipv4Addresses()
        with self._lock:
            if addresses != self._addresses and not self._stop.is_set():
                self._unregister()
                self._addresses = addresses
                if addresses:
                    self._register(addresses)

    def _register(self, addresses: list) -> None:
        from zeroconf import IPVersion, ServiceInfo, Zeroconf

        self._zeroconf = Zeroconf(ip_version=IPVersion.V4Only)
        self._info = ServiceInfo(SERVICE_TYPE, "%s.%s" % (self.name, SERVICE_TYPE), port=self.port,
                                 properties=self.properties, server=self.server,
                                 parsed_addresses=addresses)
        # another device with the same name: Zeroconf appends a number
        self._zeroconf.register_service(self._info, allow_name_change=True)
        logging.info("DISCOVERY: announced %s on %s port %d", self._info.name, ", ".join(addresses), self.port)

    def _unregister(self) -> None:
        if self._zeroconf is None:
            return
        try:
            self._zeroconf.unregister_service(self._info)
        finally:
            self._zeroconf.close()
            self._zeroconf = self._info = None
