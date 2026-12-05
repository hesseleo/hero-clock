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

"""Selection of simulated devices and the state directory."""

import pytest

from heroclock.hal import Hardware
from heroclock.hal.config import DEVICES, loadSimulatedDevices, parseDeviceList, stateDir


@pytest.fixture(autouse=True)
def cleanEnvironment(monkeypatch, tmp_path):
    monkeypatch.delenv("HEROCLOCK_SIM", raising=False)
    monkeypatch.delenv("HEROCLOCK_STATE_DIR", raising=False)
    monkeypatch.delenv("STATE_DIRECTORY", raising=False)
    monkeypatch.setenv("HEROCLOCK_HARDWARE_CONFIG", str(tmp_path / "missing.ini"))


def test_default_is_real_hardware():
    assert loadSimulatedDevices() == (frozenset(), "default")


@pytest.mark.parametrize("value, expected", [
    ("all", set(DEVICES)), ("", set()), ("none", set()),
    ("leds", {"leds"}), (" leds , WIFI ", {"leds", "wifi"}),
])
def test_parse_device_list(value, expected):
    assert parseDeviceList(value) == expected


def test_unknown_device_is_an_error():
    with pytest.raises(ValueError, match="display"):
        parseDeviceList("leds,display")


def test_command_line_wins_over_environment(monkeypatch):
    monkeypatch.setenv("HEROCLOCK_SIM", "light")
    assert loadSimulatedDevices() == ({"light"}, "HEROCLOCK_SIM")
    assert loadSimulatedDevices("encoder") == ({"encoder"}, "command line")


def test_config_file(monkeypatch, tmp_path):
    ini = tmp_path / "hardware.ini"
    ini.write_text("[simulate]\nleds = yes\nlight = no\nwifi = true\n")
    monkeypatch.setenv("HEROCLOCK_HARDWARE_CONFIG", str(ini))
    assert loadSimulatedDevices() == ({"leds", "wifi"}, str(ini))


def test_state_dir(monkeypatch, tmp_path):
    assert stateDir(frozenset()) == "/var/lib/heroclock"
    assert stateDir(frozenset({"leds"})).endswith("/.local/state/heroclock")
    monkeypatch.setenv("STATE_DIRECTORY", "/var/lib/heroclock-systemd:/var/lib/other")
    assert stateDir(frozenset()) == "/var/lib/heroclock-systemd"
    assert stateDir(frozenset({"leds"})).endswith("/.local/state/heroclock")
    monkeypatch.setenv("HEROCLOCK_STATE_DIR", str(tmp_path))
    assert stateDir(frozenset()) == str(tmp_path)
    assert stateDir(frozenset({"leds"})) == str(tmp_path)


def test_hardware_creates_simulated_devices():
    from heroclock.hal.sim.devices import SimEncoder, SimLedStrip, SimLightSensor, SimNetwork

    hardware = Hardware(frozenset(DEVICES))
    front, back = hardware.createLedStrips()
    assert isinstance(front, SimLedStrip) and front.numPixels() == 110
    assert isinstance(back, SimLedStrip) and back.numPixels() == 26
    assert isinstance(hardware.createLightSensor(), SimLightSensor)
    encoder = hardware.createEncoder(lambda cw: None, lambda pressed: None)
    assert isinstance(encoder, SimEncoder)
    encoder.close()
    assert isinstance(hardware.createNetwork(), SimNetwork)
    assert "leds=simulated" in hardware.describe()
