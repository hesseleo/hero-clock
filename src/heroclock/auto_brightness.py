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

import logging
import time

import numpy as np

from heroclock.config import ledstrip_config
from heroclock.hal.light import LightSensor
from heroclock.wordclock import WordClock


class AutoBrightness():

    UPDATE_INTERVAL_S = 0.05

    LIGHT_DIV = 10000
    LIGHT_MAX = 2500
    LIGHT_MIN = 1

    MAX_CHANGE_STEPS_PER_CALL = 2

    FILTER_SIZE = 15

    def __init__(self, wordClock: WordClock, sensor: LightSensor) -> None:
        self._sensor = sensor
        self._curLux = 0
        self._curVisibleLightFilter = np.array([0]*self.FILTER_SIZE)
        self._curFilterIndex = 0
        self._wordClock = wordClock
        self._curAutoBrightness = 0
        self._curAutoBrightnessTarget = 0
        
    def run(self) -> None:
        # run forever
        while True:

            time.sleep(self.UPDATE_INTERVAL_S)

            if (self._wordClock.autoBrightnessIsActive()):

                # Read and calculate the visible light
                try:
                    self._curVisibleLight = round(self._sensor.visible / self.LIGHT_DIV)

                except:
                    logging.error("AUTOBRIGHTNESS: error reading light sensor")

                else:
                    # check for min max sensor values
                    if (self._curVisibleLight < self.LIGHT_MIN):
                        self._curVisibleLight = self.LIGHT_MIN
                    elif (self._curVisibleLight > self.LIGHT_MAX):
                        self._curVisibleLight = self.LIGHT_MAX

                    # filter sensor values
                    self._curVisibleLightFilter[self._curFilterIndex] = self._curVisibleLight
                    self._curFilterIndex += 1
                    if (self._curFilterIndex >= self.FILTER_SIZE): 
                        self._curFilterIndex = 0

                    # calculate and adjust brightness if values in filter are equal
                    filterd = all(elem == self._curVisibleLightFilter[0] for elem in self._curVisibleLightFilter)
                    if (filterd):

                        if (self._curVisibleLight <= self.LIGHT_MIN):
                            self._curAutoBrightnessTarget = ledstrip_config.LED_BRIGHTNESS_MIN
                        elif (self._curVisibleLight < 90):
                            self._curAutoBrightnessTarget = round(((-0.0047 * self._curVisibleLight ** 2) + (1.23 * self._curVisibleLight) + 8.1667))
                        else:
                            self._curAutoBrightnessTarget = round(((-0.000022 * self._curVisibleLight ** 2) + (0.1298 * self._curVisibleLight) + 72.9975))

                    # try to reache brightness target
                    if (self._curAutoBrightness != self._curAutoBrightnessTarget):
                        # only do small steps
                        if (abs(self._curAutoBrightness - self._curAutoBrightnessTarget) >= self.MAX_CHANGE_STEPS_PER_CALL):
                            if(self._curAutoBrightness > self._curAutoBrightnessTarget):
                                self._curAutoBrightness -= self.MAX_CHANGE_STEPS_PER_CALL
                            else:
                                self._curAutoBrightness += self.MAX_CHANGE_STEPS_PER_CALL
                        else:
                            self._curAutoBrightness = self._curAutoBrightnessTarget

                        self._wordClock.setAutoBrightness(self._curAutoBrightness, "FRONT")
                        self._wordClock.setAutoBrightness(self._curAutoBrightness, "BACK")

                    # DEBUG
                    # if (filterd):
                    #     print("###############################################")
                    #     print("Visible light: {0}".format(self._curVisibleLight))
                    #     print("-----------------------------------------------")
                    #     print("User offset FRONT: ", self._wordClock.getBrightnessUserOffset("FRONT"))
                    #     print("Current Brightness FRONT: ", self._wordClock.getCurBrightness("FRONT"))
                    #     print("-----------------------------------------------")
                    #     print("User offset BACK: ", self._wordClock.getBrightnessUserOffset("BACK"))
                    #     print("Current Brightness BACK: ", self._wordClock.getCurBrightness("BACK"))
                    #     print("-----------------------------------------------")
                    #     print("Auto Brightess Target: ", self._curAutoBrightnessTarget)
                    #     print("Current Auto Brightness: ", self._curAutoBrightness)