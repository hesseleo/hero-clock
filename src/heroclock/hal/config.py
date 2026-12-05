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

"""Which devices of the clock are simulated.

Sources, the first one that is set decides the whole selection:
  1. command line:  --sim (everything) or --sim=leds,light,wifi
  2. environment:   HEROCLOCK_SIM=all or HEROCLOCK_SIM=leds,light,wifi
  3. config file:   /etc/heroclock/hardware.ini (or $HEROCLOCK_HARDWARE_CONFIG)
                    [simulate]
                    leds = yes
                    ...
  4. default:       real hardware
"""

import os
from configparser import ConfigParser
from typing import Optional

DEVICES = ("leds", "light", "encoder", "wifi")
DEFAULT_CONFIG_FILE = "/etc/heroclock/hardware.ini"


def parseDeviceList(value: str) -> frozenset:
    """Parse "all", "" or a comma separated list of device names."""
    value = value.strip().lower()
    if value in ("", "none"):
        return frozenset()
    if value == "all":
        return frozenset(DEVICES)
    devices = frozenset(d.strip() for d in value.split(",") if d.strip())
    unknown = devices - set(DEVICES)
    if unknown:
        raise ValueError("unknown device(s) to simulate: %s (known: %s)"
                         % (", ".join(sorted(unknown)), ", ".join(DEVICES)))
    return devices


def loadSimulatedDevices(cliValue: Optional[str] = None) -> tuple[frozenset, str]:
    """Return (simulated devices, name of the source that decided)."""
    if cliValue is not None:
        return parseDeviceList(cliValue), "command line"

    envValue = os.environ.get("HEROCLOCK_SIM")
    if envValue is not None:
        return parseDeviceList(envValue), "HEROCLOCK_SIM"

    configFile = os.environ.get("HEROCLOCK_HARDWARE_CONFIG", DEFAULT_CONFIG_FILE)
    if os.path.isfile(configFile):
        parser = ConfigParser()
        parser.read(configFile)
        if parser.has_section("simulate"):
            devices = frozenset(d for d in DEVICES if parser.getboolean("simulate", d, fallback=False))
            return devices, configFile

    return frozenset(), "default"


DEFAULT_STATE_DIR = "/var/lib/heroclock"


def stateDir(simulated: frozenset) -> str:
    """Directory for runtime state (saved_user_config.ini).

    1. HEROCLOCK_STATE_DIR if set
    2. something simulated: ~/.local/state/heroclock, so a simulation never
       changes the user settings of a real clock
    3. STATE_DIRECTORY, set by systemd for StateDirectory= (first entry)
    4. /var/lib/heroclock
    """
    env = os.environ.get("HEROCLOCK_STATE_DIR")
    if env:
        return env
    if simulated:
        return os.path.join(os.path.expanduser("~"), ".local", "state", "heroclock")
    systemdDirs = os.environ.get("STATE_DIRECTORY")
    if systemdDirs:
        return systemdDirs.split(":")[0]
    return DEFAULT_STATE_DIR
