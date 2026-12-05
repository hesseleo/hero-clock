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

"""Web view of the simulated clock: GET /sim, polled JSON state and controls."""

from flask import Blueprint, abort, jsonify, render_template, request

from heroclock.config import ledstrip_config
from heroclock.hal.color import blue, green, red, white
from heroclock.hal.sim.front import (BACK_SIDE_LENGTH, COLUMNS, ROWS, backPixelToPosition,
                           frontPixelToCell)
from heroclock.hal.sim.state import FAKE_NETWORKS, state

simBlueprint = Blueprint("sim", __name__, template_folder="templates")

# set by heroclock.__main__: which devices are simulated
simulatedDevices: frozenset = frozenset()


def _displayColor(color: int, brightness: int):
    """CSS rgb() of an LED as it appears, or None if the LED is off.

    RGB plus the white channel, scaled by the strip brightness. The square
    root keeps dim LEDs visible on screen, as they are in a dark room.
    """
    if not color or not brightness:
        return None
    factor = (brightness / 255) ** 0.5
    r, g, b, w = red(color), green(color), blue(color), white(color)
    # white channel of the SK6812 RGBW is a neutral/warm white
    r, g, b = r + w, g + int(w * 0.92), b + int(w * 0.8)
    return "rgb(%d,%d,%d)" % tuple(min(255, int(c * factor)) for c in (r, g, b))


@simBlueprint.route("/sim")
def simPage():
    return render_template("sim.html", backSideLength=BACK_SIDE_LENGTH,
                           simulated=sorted(simulatedDevices), lightDiv=10000)


@simBlueprint.route("/sim/state")
def simState():
    snap = state.snapshot()
    front = snap["strips"].get("front", {"pixels": [], "brightness": 0})
    back = snap["strips"].get("back", {"pixels": [], "brightness": 0})

    grid = [[None] * COLUMNS for _ in range(ROWS)]
    for i, c in enumerate(front["pixels"][:ROWS * COLUMNS]):
        row, column = frontPixelToCell(i)
        grid[row][column] = _displayColor(c, front["brightness"])

    sides = {"left": [None] * BACK_SIDE_LENGTH, "right": [None] * BACK_SIDE_LENGTH}
    for i, c in enumerate(back["pixels"][:ledstrip_config.LED_BACK_COUNT]):
        side, position = backPixelToPosition(i)
        sides[side][position] = _displayColor(c, back["brightness"])

    return jsonify({
        "version": snap["version"],
        "front": grid,
        "frontBrightness": front["brightness"],
        "back": sides,
        "backPixels": [_displayColor(c, back["brightness"]) for c in back["pixels"]],
        "backBrightness": back["brightness"],
        "visible": snap["visible"],
        "wifiMode": snap["wifiMode"],
        "knownNetworks": snap["knownNetworks"],
        "networksInRange": sorted(FAKE_NETWORKS),
        "simulated": sorted(simulatedDevices),
    })


def _jsonField(name: str):
    if not request.is_json or name not in request.json:
        abort(400)
    return request.json[name]


@simBlueprint.route("/sim/encoder", methods=["POST"])
def simEncoder():
    if "encoder" not in simulatedDevices:
        abort(409)
    try:
        state.encoderAction(str(_jsonField("action")))
    except ValueError:
        abort(400)
    return "", 204


@simBlueprint.route("/sim/light", methods=["POST"])
def simLight():
    if "light" not in simulatedDevices:
        abort(409)
    try:
        state.setVisible(int(_jsonField("visible")))
    except ValueError:
        abort(400)
    return "", 204


@simBlueprint.route("/sim/wifi", methods=["POST"])
def simWifi():
    if "wifi" not in simulatedDevices:
        abort(409)
    try:
        state.setWifiMode(str(_jsonField("mode")))
    except ValueError:
        abort(400)
    return "", 204
