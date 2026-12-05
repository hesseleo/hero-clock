# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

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


def stateDir(simulated: frozenset, firmwareDir: str) -> str:
    """Directory for runtime state (saved_user_config.ini).

    HEROCLOCK_STATE_DIR if set. Otherwise config/ of the firmware, as before,
    unless something is simulated: then ~/.local/state/heroclock, so a
    simulation never changes the user config of the real clock or a git checkout.
    """
    env = os.environ.get("HEROCLOCK_STATE_DIR")
    if env:
        return env
    if simulated:
        return os.path.join(os.path.expanduser("~"), ".local", "state", "heroclock")
    return os.path.join(firmwareDir, "config")
