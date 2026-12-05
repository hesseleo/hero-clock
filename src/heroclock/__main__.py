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

"""Entry point of the firmware: python3 -m heroclock, or the heroclock command."""

import argparse
import logging
import os
import signal
import sys
import threading
import time
from typing import Optional

from waitress import serve

from heroclock.auto_brightness import AutoBrightness
from heroclock.config import wordclock_config
from heroclock.discovery import Announcer
from heroclock.enums import WifiMode
from heroclock.hal import Hardware
from heroclock.hal.color import Color
from heroclock.hal.config import loadSimulatedDevices, stateDir
from heroclock.menu import ClockMenu
from heroclock.repeatable_timer import RepeatableTimer
from heroclock.web import createApp
from heroclock.wordclock import WordClock


# LOGGING ########################################################################
# log to stderr: under systemd this ends up in the journal (journalctl -u heroclock),
# which adds timestamps and takes care of rotation. -d/--debug enables DEBUG.
def setupLogging(debug: bool) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    # HEROCLOCK_DEBUG=1 only enables DEBUG logging (incl. web API requests) and keeps
    # waitress, so it can be set for the systemd service with a drop-in
    if debug or os.environ.get("HEROCLOCK_DEBUG", "") not in ("", "0"):
        logging.getLogger().setLevel(logging.DEBUG)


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


def terminate(*_) -> None:
    """End the process like systemd does (SIGTERM), also from Ctrl-C and the console menu."""
    os.kill(os.getpid(), signal.SIGTERM)


# COMMAND LINE ###################################################################
def parseArgs(argv: Optional[list] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="heroclock", description="HeRoClock word clock firmware")
    parser.add_argument("-d", "--debug", "--Debug", action="store_true",
                        help="debug logging, Flask development server")
    parser.add_argument("--sim", nargs="?", const="all", metavar="DEVICES",
                        help="simulate devices: all (default) or a list of leds,light,encoder,wifi "
                             "(see docs/simulation.md)")
    return parser.parse_args(argv)


# FIRMWARE #######################################################################
class Firmware:
    """The running clock: hardware, word clock, menu, web server, autohotspot."""

    def __init__(self, simulatedDevices: frozenset, simulationSource: str, debug: bool) -> None:
        self.debug = debug
        self.simulatedDevices = simulatedDevices

        # HARDWARE
        self.hardware = Hardware(simulatedDevices)
        logging.info("HARDWARE: %s (from %s)", self.hardware.describe(), simulationSource)
        self.network = self.hardware.createNetwork()

        self.stateDir = stateDir(simulatedDevices)
        logging.info("STATE: %s", self.stateDir)
        self.wordClock = WordClock(*self.hardware.createLedStrips(), self.stateDir)

        # WEBSERVER
        self.app = createApp(self.wordClock, self.network, simulatedDevices)

        # ENCODER: user menu, a long press is detected with a timer
        self.userMenu = ClockMenu(self.wordClock)
        self._buttonHoldTimer: Optional[threading.Timer] = None
        self.encoder = self.hardware.createEncoder(self.onEncoderRotation, self.onEncoderButton)

        # HEROHOTSPOT
        self.autohotspotTimer = RepeatableTimer(wordclock_config.AUTOHOTSPOT_STARTUP_DELAY_S + 1,
                                                self.runAutohotspotService)

    # ENCODER ####################################################################
    def onEncoderRotation(self, clockwise: bool) -> None:
        self.userMenu.handleRotation(clockwise)

    def onEncoderButton(self, pressed: bool) -> None:
        if pressed:
            # create new timer for detecting button on hold
            self._buttonHoldTimer = threading.Timer(wordclock_config.BUTTON_HOLD_DELAY_S,
                                                    self.userMenu.handleButtonOnHold)
            self._buttonHoldTimer.start()
        # button was released before the timer has finished
        elif self._buttonHoldTimer is not None and not self._buttonHoldTimer.finished.is_set():
            self._buttonHoldTimer.cancel()
            self.userMenu.handleButtonPressed()

    # HEROHOTSPOT ################################################################
    def runAutohotspotService(self) -> None:
        # start autohotspot service
        self.network.restartHotspotService()

        # wait for autohotspot to finish
        time.sleep(wordclock_config.AUTOHOTSPOT_STARTUP_DELAY_S)

        # switch either we have a hotspot or wifi connection
        hotspotState = self.network.hotspotIsActive()
        logging.debug("AUTOHOTSPOT: active=" + str(hotspotState))

        if (hotspotState):
            self.wordClock.setWifiMode(WifiMode.ACCESS_POINT)
            logging.debug("AUTOHOTSPOT: Set AP Mode")

        else:
            self.wordClock.setWifiMode(WifiMode.CLIENT)
            logging.debug("AUTOHOTSPOT: Set Client Mode")

            # stop timer for autohotspot
            if (not wordclock_config.AUTOHOTSPOT_PERMANENT):
                self.autohotspotTimer.cancel()
                logging.info("AUTOHOTSPOT: Stop autohotspot")

    # STARTUP ####################################################################
    def start(self) -> None:
        # run autohotspot service
        self.runAutohotspotService()

        # start timer for autohotspot
        self.autohotspotTimer.start()

        # start auto brightness
        lightSensor = AutoBrightness(self.wordClock, self.hardware.createLightSensor())
        threading.Thread(target=lightSensor.run).start()

        # start webserver
        port = wordclock_config.WEBSERVER_PORT
        if (not self.debug):
            threading.Thread(target=lambda: serve(self.app, host="0.0.0.0", port=port)).start()
        else:
            threading.Thread(target=lambda: self.app.run(host="0.0.0.0", port=port, debug=True,
                                                         use_reloader=False)).start()
        # announce the clock in the local network (mDNS / DNS-SD), see docs/discovery.md
        Announcer(port, simulated=bool(self.simulatedDevices)).start()

    # CONSOLE MENU ###############################################################
    def consoleMenu(self) -> None:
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
                    self.wordClock.setBrightness(brightness, "FRONT")
                elif (inputStr.split(' ')[0] == 'fc'):
                    r, g, b, w = (int(v) for v in inputStr.split(' ')[1].split('-')[:4])
                    self.wordClock.setColor("FRONT", Color(r,g,b,w), False)
                elif (inputStr.split(' ')[0]== 'bc'):
                    r, g, b, w = (int(v) for v in inputStr.split(' ')[1].split('-')[:4])
                    self.wordClock.setColor("BACK", Color(r,g,b,w), False)
                elif (inputStr.split(' ')[0]== 'cw'):
                    self.network.connectNewWifi(inputStr.split(' ')[1], inputStr.split(' ')[2])
                elif (inputStr.split(' ')[0]== 'exit'):
                    terminate()
                else:
                    print('command not supported.')
            except (IndexError, ValueError) as e:
                print('invalid command: ' + str(e))

            time.sleep(1)


# MAIN PROGRAM ###################################################################
def main(argv: Optional[list] = None) -> None:
    args = parseArgs(argv)
    setupLogging(args.debug)
    sys.excepthook = fatalError
    threading.excepthook = threadExceptHook
    signal.signal(signal.SIGINT, terminate)

    simulatedDevices, simulationSource = loadSimulatedDevices(args.sim)
    firmware = Firmware(simulatedDevices, simulationSource, args.debug)

    logging.info("HEROCLOCK APPLICATION: STARTUP")
    firmware.start()
    logging.info("HEROCLOCK APPLICATION: RUNNING")

    # interactive console menu only when started from a terminal; as a
    # service there is no stdin (input() would raise EOFError right away)
    if sys.stdin.isatty():
        firmware.consoleMenu()
    else:
        threading.Event().wait()


if __name__ == '__main__':
    main()
