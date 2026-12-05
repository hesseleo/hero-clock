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

"""mDNS / DNS-SD announcement of the clock, with a fake zeroconf module."""

import sys
import types

import pytest

from heroclock import discovery


class FakeZeroconf:
    instances = []

    def __init__(self, ip_version=None):
        self.registered, self.closed = [], False
        FakeZeroconf.instances.append(self)

    def register_service(self, info, allow_name_change=False):
        self.registered.append(info)

    def unregister_service(self, info):
        self.registered.remove(info)

    def close(self):
        self.closed = True


class FakeServiceInfo:
    def __init__(self, type_, name, port, properties, server, parsed_addresses):
        self.type, self.name, self.port = type_, name, port
        self.properties, self.server, self.addresses = properties, server, parsed_addresses


@pytest.fixture
def fakeZeroconf(monkeypatch):
    module = types.SimpleNamespace(Zeroconf=FakeZeroconf, ServiceInfo=FakeServiceInfo,
                                   IPVersion=types.SimpleNamespace(V4Only="v4"))
    monkeypatch.setitem(sys.modules, "zeroconf", module)
    FakeZeroconf.instances = []
    return FakeZeroconf


@pytest.fixture
def addresses(monkeypatch):
    current = []
    monkeypatch.setattr(discovery, "ipv4Addresses", lambda: list(current))
    return current


def test_name_and_txt_from_mac():
    announcer = discovery.Announcer(5080, simulated=False, mac="b827eb1a3f2a")
    assert announcer.name == "HeRoClock-3F2A"
    assert announcer.server == "heroclock-3f2a.local."
    assert announcer.properties == {"api": "1", "id": "b827eb1a3f2a", "sim": "0"}
    assert discovery.Announcer(5080, simulated=True, mac="b827eb1a3f2a").properties["sim"] == "1"


def test_mac_fallback_without_interface():
    mac = discovery.macAddress("no-such-interface")
    assert len(mac) == 12 and int(mac, 16) >= 0


def test_registers_only_with_an_address(fakeZeroconf, addresses):
    announcer = discovery.Announcer(5080, simulated=False, mac="b827eb1a3f2a")
    announcer.checkAddresses()
    assert fakeZeroconf.instances == []

    addresses.append("192.168.1.20")
    announcer.checkAddresses()
    (zc,) = fakeZeroconf.instances
    (info,) = zc.registered
    assert info.type == "_heroclock._tcp.local."
    assert info.name == "HeRoClock-3F2A._heroclock._tcp.local."
    assert (info.port, info.server, info.addresses) == (5080, "heroclock-3f2a.local.", ["192.168.1.20"])


def test_reregisters_after_address_change(fakeZeroconf, addresses):
    announcer = discovery.Announcer(5080, simulated=False, mac="b827eb1a3f2a")
    addresses.append("192.168.1.20")
    announcer.checkAddresses()
    announcer.checkAddresses()                      # unchanged: nothing happens
    assert len(fakeZeroconf.instances) == 1

    addresses[:] = ["10.42.0.1"]                    # access point started
    announcer.checkAddresses()
    first, second = fakeZeroconf.instances
    assert first.closed and first.registered == []
    assert second.registered[0].addresses == ["10.42.0.1"]

    announcer.stop()
    assert second.closed and second.registered == []
