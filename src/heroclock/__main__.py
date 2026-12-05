# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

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

import colorsys
import argparse
import json
import logging
import os
import signal
import sys
import threading
import time

from datetime import time as dTime
from flask import Flask, abort, jsonify, render_template, request
from waitress import serve
from heroclock.hal.color import Color

from heroclock.config import wordclock_config
from heroclock.auto_brightness import AutoBrightness
from heroclock.discovery import Announcer
from heroclock.hal import Hardware
from heroclock.hal.config import loadSimulatedDevices, stateDir
from heroclock.enums import WifiMode, ColorMode
from heroclock.menu import ClockMenu
from heroclock.repeatable_timer import RepeatableTimer
from heroclock.wordclock import WordClock


# LOGGING ########################################################################
# log to stderr: under systemd this ends up in the journal (journalctl -u heroclock),
# which adds timestamps and takes care of rotation. -d/--debug enables DEBUG.
logging.basicConfig(
        level = logging.INFO,
        format = "%(levelname)s %(name)s: %(message)s")

# CRASH HANDLING #################################################################
# An unhandled exception must end the whole process, so systemd restarts it
# (Restart=on-failure). Otherwise only the crashing thread dies and the
# remaining non-daemon threads keep a half-dead clock alive.
def fatalError(excType, excValue, excTraceback, threadName: str = "MainThread") -> None:
    logging.critical("unhandled exception in thread %s, exiting", threadName,
                     exc_info=(excType, excValue, excTraceback))
    logging.shutdown()
    os._exit(1)

def threadExceptHook(args) -> None:
    if args.exc_type is SystemExit:
        return
    fatalError(args.exc_type, args.exc_value, args.exc_traceback,
               args.thread.name if args.thread else "unknown")

sys.excepthook = fatalError
threading.excepthook = threadExceptHook

# COMMAND LINE ###################################################################
argParser = argparse.ArgumentParser(description="HeRoClock word clock firmware")
argParser.add_argument("-d", "--debug", "--Debug", action="store_true",
                       help="debug logging, Flask development server")
argParser.add_argument("--sim", nargs="?", const="all", metavar="DEVICES",
                       help="simulate devices: all (default) or a list of leds,light,encoder,wifi "
                            "(see docs/simulation.md)")
args = argParser.parse_args()

DEBUG: bool = args.debug
# HEROCLOCK_DEBUG=1 only enables DEBUG logging (incl. web API requests) and keeps
# waitress, so it can be set for the systemd service with a drop-in
if DEBUG or os.environ.get("HEROCLOCK_DEBUG", "") not in ("", "0"):
    logging.getLogger().setLevel(logging.DEBUG)

# WORDCLOCK ######################################################################

# handler for caching Ctrl-c to terminate program
def handler(signum, frame):
    os.system('kill %d' % os.getpid())
 
signal.signal(signal.SIGINT, handler)

# HARDWARE #######################################################################
simulatedDevices, simulationSource = loadSimulatedDevices(args.sim)
hardware = Hardware(simulatedDevices)
logging.info("HARDWARE: %s (from %s)", hardware.describe(), simulationSource)
network = hardware.createNetwork()

STATE_DIR = stateDir(simulatedDevices)
logging.info("STATE: %s", STATE_DIR)
wordClock = WordClock(*hardware.createLedStrips(), STATE_DIR)

# WEBSERVER ######################################################################
app = Flask(__name__)

# web view of the simulated devices, only when something is simulated
if simulatedDevices:
    import heroclock.hal.sim.web as simWeb
    simWeb.simulatedDevices = simulatedDevices
    app.register_blueprint(simWeb.simBlueprint)

# log every API request at DEBUG level: client, method, path, body, status, duration
QUIET_PATHS = {"/sim/state"}            # polled every 200 ms by the /sim page
SECRET_KEYS = {"password"}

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

# ENCODER ########################################################################
# create user menu for HMI
userMenu = ClockMenu(wordClock)

# create variable to store timer for detecting button on hold
timer_buttonOnHold: threading.Timer

def encoderRotationCallback(clockwise: bool):
    userMenu.handleRotation(clockwise)

def encoderButtonPressedCallback(pressed: bool):
    global timer_buttonOnHold 
    if pressed:
        # create new timer for detecting button on hold
        timer_buttonOnHold = threading.Timer(wordclock_config.BUTTON_HOLD_DELAY_S, encoderButtonOnHold)
        timer_buttonOnHold.start()
        
    else:
        # button was released befor timer has finished
        if (not timer_buttonOnHold.finished.is_set()):
            timer_buttonOnHold.cancel()
            userMenu.handleButtonPressed()

def encoderButtonOnHold():
    userMenu.handleButtonOnHold()
        
encoder = hardware.createEncoder(encoderRotationCallback, encoderButtonPressedCallback)

# HEROHOTSPOT ########################################################################
def runAutohotspotService():
    # start autohotspot service
    network.restartHotspotService()

    # wait for autohotspot to finish
    time.sleep(wordclock_config.AUTOHOTSPOT_STARTUP_DELAY_S)

    # switch either we have a hotspot or wifi connection
    hotspotState = network.hotspotIsActive()
    # DEBUG
    logging.debug("AUTOHOTSPOT: active=" + str(hotspotState))

    if (hotspotState): 
        wordClock.setWifiMode(WifiMode.ACCESS_POINT)
        # DEBUG
        logging.debug("AUTOHOTSPOT: Set AP Mode")

    else: 
        wordClock.setWifiMode(WifiMode.CLIENT)
        # DEBUG
        logging.debug("AUTOHOTSPOT: Set Clinet Mode")

        # stop timer for autohotspot
        if (not wordclock_config.AUTOHOTSPOT_PERMANENT):
            timer_autohotspot.cancel()
            # DEBUG
            logging.info("AUTOHOTSPOT: Stop autohotspot")

# create timer for autohotspot
timer_autohotspot = RepeatableTimer(wordclock_config.AUTOHOTSPOT_STARTUP_DELAY_S + 1, runAutohotspotService)

# STARTUP ########################################################################
def startup():
    # run autohotspot service
    runAutohotspotService()

    # start timer for autohotspot
    timer_autohotspot.start()
    
    # LIGHTSENSOR ################################################################
    lightSensor = AutoBrightness(wordClock, hardware.createLightSensor())
    # start auto brightness
    threading.Thread(target=lambda: lightSensor.run()).start()
    # start webserver
    if (not DEBUG):
        threading.Thread(target=lambda: serve(app, host="0.0.0.0", port=wordclock_config.WEBSERVER_PORT)).start()
    else:
        threading.Thread(target=lambda: app.run(host="0.0.0.0", port=wordclock_config.WEBSERVER_PORT, debug=True, use_reloader=False)).start()
    # announce the clock in the local network (mDNS / DNS-SD), see docs/discovery.md
    Announcer(wordclock_config.WEBSERVER_PORT, simulated=bool(simulatedDevices)).start()

# CONSOLE MENU ###################################################################
def consoleMenu() -> None:
    # print "menu"
    print('Quit: exit')
    print('Set Brightness: b 0-255')
    print('Set FrontColor: fc 0-255-210-0')
    print('Set BackColor: bc 255-128-0-0')
    print('Connect Wifi: cw SSID PASWD')

    # run forever
    while True:
        inputStr = input(">>> ")

        try:
            if(inputStr.split(' ')[0]== 'b'):
                brightness = int(inputStr.split(' ')[1])
                wordClock.setBrightness(brightness, "FRONT")
            elif (inputStr.split(' ')[0] == 'fc'):
                rgbw = inputStr.split(' ')[1]
                r = int(rgbw.split('-')[0])
                g = int(rgbw.split('-')[1])
                b = int(rgbw.split('-')[2])
                w = int(rgbw.split('-')[3])
                wordClock.setColor("FRONT", Color(r,g,b,w), False)
            elif (inputStr.split(' ')[0]== 'bc'):
                rgbw = inputStr.split(' ')[1]
                r = int(rgbw.split('-')[0])
                g = int(rgbw.split('-')[1])
                b = int(rgbw.split('-')[2])
                w = int(rgbw.split('-')[3])
                wordClock.setColor("BACK", Color(r,g,b,w), False)
            elif (inputStr.split(' ')[0]== 'cw'):
                network.connectNewWifi(inputStr.split(' ')[1], inputStr.split(' ')[2])
            elif (inputStr.split(' ')[0]== 'exit'):
                os.system('kill %d' % os.getpid())
            else:
                print('command not supported.')
        except (IndexError, ValueError) as e:
            print('invalid command: ' + str(e))

        time.sleep(1)

# MAIN PROGRAM ########################################################################
if __name__ == '__main__':

    # log application start
    logging.info("HEROCLOCK APPLICATION: STARTUP")

    # runs startup procedure
    startup()

    # log application start
    logging.info("HEROCLOCK APPLICATION: RUNNING")
    
    # interactive console menu only when started from a terminal; as a
    # service there is no stdin (input() would raise EOFError right away)
    if sys.stdin.isatty():
        consoleMenu()
    else:
        threading.Event().wait()
