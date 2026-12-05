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

"""Command line and encoder handling of heroclock.__main__ (no threads, no hardware)."""

import time

import pytest

from heroclock import __main__ as firmwareMain
from heroclock.config import wordclock_config


class FakeMenu:
    def __init__(self):
        self.calls = []

    def handleRotation(self, clockwise):
        self.calls.append("cw" if clockwise else "ccw")

    def handleButtonPressed(self):
        self.calls.append("press")

    def handleButtonOnHold(self):
        self.calls.append("hold")


@pytest.fixture
def firmware(monkeypatch):
    monkeypatch.setattr(wordclock_config, "BUTTON_HOLD_DELAY_S", 0.05)
    instance = object.__new__(firmwareMain.Firmware)
    instance.userMenu = FakeMenu()
    instance._buttonHoldTimer = None
    return instance


def test_rotation(firmware):
    firmware.onEncoderRotation(True)
    firmware.onEncoderRotation(False)
    assert firmware.userMenu.calls == ["cw", "ccw"]


def test_short_press(firmware):
    firmware.onEncoderButton(True)
    firmware.onEncoderButton(False)
    assert firmware.userMenu.calls == ["press"]


def test_long_press(firmware):
    firmware.onEncoderButton(True)
    time.sleep(0.2)
    firmware.onEncoderButton(False)
    assert firmware.userMenu.calls == ["hold"]


def test_release_without_press(firmware):
    firmware.onEncoderButton(False)
    assert firmware.userMenu.calls == []


def test_command_line():
    assert firmwareMain.parseArgs([]).sim is None
    assert firmwareMain.parseArgs(["--sim"]).sim == "all"
    args = firmwareMain.parseArgs(["-d", "--sim=leds,wifi"])
    assert args.debug and args.sim == "leds,wifi"
