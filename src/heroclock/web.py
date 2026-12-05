# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022 (split from __main__.py December 2026)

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

"""REST API and web pages of the clock (Flask). The Android app talks to these routes."""

import colorsys
import json
import logging
import time

from datetime import time as dTime
from flask import Flask, abort, jsonify, render_template, request

from heroclock.enums import ColorMode, WifiMode
from heroclock.hal.color import Color
from heroclock.hal.network import Network
from heroclock.wordclock import WordClock

# log every API request at DEBUG level: client, method, path, body, status, duration
QUIET_PATHS = {"/sim/state"}            # polled every 200 ms by the /sim page
SECRET_KEYS = {"password"}


def createApp(wordClock: WordClock, network: Network, simulatedDevices: frozenset) -> Flask:
    """Flask app with the REST API; plus the /sim pages when something is simulated."""
    app = Flask(__name__)

    # web view of the simulated devices, only when something is simulated
    if simulatedDevices:
        import heroclock.hal.sim.web as simWeb
        simWeb.simulatedDevices = simulatedDevices
        app.register_blueprint(simWeb.simBlueprint)

    @app.before_request
    def logRequestStart():
        request.startTime = time.monotonic()

    @app.after_request
    def logRequest(response):
        if logging.getLogger().isEnabledFor(logging.DEBUG) and request.path not in QUIET_PATHS:
            body = request.get_json(silent=True)
            if isinstance(body, dict):
                body = {k: ("***" if k in SECRET_KEYS else v) for k, v in body.items()}
            elif body is None and request.content_length:
                body = request.get_data(as_text=True)[:200]
            durationMs = (time.monotonic() - getattr(request, "startTime", time.monotonic())) * 1000
            logging.debug("WEBSERVER: %s %s %s%s -> %d (%.0f ms)", request.remote_addr, request.method,
                          request.full_path.rstrip("?"), " " + json.dumps(body) if body is not None else "",
                          response.status_code, durationMs)
        return response

    @app.route('/')
    def render_mainPage():
        curWifiMode = wordClock.getWifiMode()
        if (curWifiMode == WifiMode.CLIENT):
            return render_template('client.html')
        elif (curWifiMode == WifiMode.ACCESS_POINT):
            return render_template('accesspoint.html')
        else:
            return render_template('error.html')

    @app.route('/setSettings', methods=['POST'])
    def setSettings():
        if not request.json:
            abort(400)

        setting = str(request.json['setting'])
        value = bool(request.json['value'])

        wordClock.changeSettings(setting, value)

        # respond 201 CREATED
        return "", 201

    @app.route('/setBrightness', methods=['POST'])
    def setBrightness():
        if not request.json:
            abort(400)

        part = str(request.json['part'])
        brightness = int(request.json['value'])

        # logging.debug(' '.join(["RECEIVED OFFSET: ", str(brightness)]))

        wordClock.setBrightness(brightness, part)

        # respond 201 CREATED
        return "", 201

    @app.route('/setColor', methods=['POST'])
    def setColor():
        if not request.json:
            abort(400)

        part = str(request.json['part'])
        colorHue = float(request.json['value'])
        (r, g, b) = colorsys.hsv_to_rgb((colorHue/360), 1.0, 1.0)
        R, G, B = int(255 * r), int(255 * g), int(255 * b)

        frontColor = Color(R, G, B)

        wordClock.setColorMode(ColorMode.SELECTION, part)
        wordClock.setColor(part, frontColor, True)

        # respond 201 CREATED
        return "", 201

    @app.route('/setColorMode', methods=['POST'])
    def setColorMode():
        if not request.json:
            abort(400)

        colorMode = str(request.json['colorMode'])
        part = str(request.json['part'])

        wordClock.setColorMode(ColorMode[colorMode], part)

        # respond 201 CREATED
        return "", 201

    @app.route('/setAlarm', methods=['POST'])
    def setAlarm():
        if not request.json:
            abort(400)

        status = bool(request.json['status'])
        part = str(request.json['part'])
        wakeHour = int(request.json['wakeHour'])
        wakeMin = int(request.json['wakeMin'])
        sleepHour = int(request.json['sleepHour'])
        sleepMin = int(request.json['sleepMin'])


        # alarm will be activated
        if(status):
            # build wake and sleep time
            wakeTime: dTime = dTime(hour=wakeHour, minute=wakeMin)
            sleepTime: dTime = dTime(hour=sleepHour, minute=sleepMin)
            # activate alarm
            wordClock.alarmSleepWake.setAlarm(wakeTime, sleepTime, part)

        # alarm will be deactivated
        else: wordClock.alarmSleepWake.cancelAlarm()

        # respond 201 CREATED
        return "", 201


    @app.route('/getCurConfig', methods=['GET'])
    def getData():
        return jsonify(json.dumps(wordClock.getCurrentConfig())), 200

    @app.route('/getWifiList', methods=['GET'])
    def getWifiList():
        # get available networks
        availableWifiNetwork_list: list = list()
        error: bool = network.getAvailableWifiNetworks(availableWifiNetwork_list)

        if (error): abort(400)
        logging.debug("WEBSERVER: reachable wifi networks: %s", availableWifiNetwork_list)
        return jsonify(json.dumps(availableWifiNetwork_list)), 200

    @app.route('/addWifi', methods=['POST'])
    def addWifi():
        if not request.json:
            abort(400)

        ssid = str(request.json['ssid'])
        password = str(request.json['password'])

        # add the new wifi ond reboot the system delayd
        # to give time for api response and setting the front led
        errCode = network.connectNewWifi(ssid, password)

        logging.debug("WEBSERVER: addWifi %s -> error code %d", ssid, errCode)

        if (errCode == 0):
            # wifi connected successfull
            wordClock.setWifiScreenFinished()
            # respond 201 CREATED
            return "ConnectionSuccess", 201

        else:
            # connection failed
            # respond 406 NOT ACCEPTABLE
            return "", 406

    return app
