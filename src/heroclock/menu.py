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
from enum import Enum

from heroclock.hal.color import Color
from heroclock.enums import ColorMode
from heroclock.wordclock import WordClock


class ClockMenu():

    class MenuItem(Enum):
        FRONT_COLOR = 1
        FRONT_BRIGHT = 2
        BACK_COLOR = 3
        BACK_BRIGHT = 4


    NUMBER_OF_ITEMS = 4
    BRIGHTNESS_STEPS = 5
    COLOR_STEPS = 45
    NUMBER_OF_SPECIAL_COLORS = 5


    def __init__(self, WordClock: WordClock) -> None:
        self.wordClock = WordClock
        self.activeItem = self.MenuItem.FRONT_COLOR
        self.activeFrontColorStep = 0
        self.activeBackColorStep = 0

        self.wordClock.initUserMenu(self.adjustCurrentActiveMenu)


    def handleRotation(self, clockwise: bool) -> None:

        # FRONT_COLOR
        if (self.activeItem is self.MenuItem.FRONT_COLOR):

            # get colorstep from current color
            self.activeFrontColorStep = self.getCurrentColorStep("FRONT")

            if (not clockwise): # counterclockweise
                if ((self.activeFrontColorStep + 1) > self.COLOR_STEPS):
                    self.activeFrontColorStep = 0
                else:
                    self.activeFrontColorStep += 1
            else:   # clockweise
                if ((self.activeFrontColorStep - 1) < 0):
                    self.activeFrontColorStep = self.COLOR_STEPS
                else:
                    self.activeFrontColorStep -= 1

            if (self.activeFrontColorStep == 0):
                # set special color warm white
                self.wordClock.setColorMode(ColorMode.WARMWHITE, "FRONT")
            elif (self.activeFrontColorStep == 1):
                # set special color cold white
                self.wordClock.setColorMode(ColorMode.COLDWHITE, "FRONT")
            elif (self.activeFrontColorStep == 2):
                # set special color rainbow
                self.wordClock.setColorMode(ColorMode.RAINBOW, "FRONT") 
            elif (self.activeFrontColorStep == 3):
                # set special color bavaria
                self.wordClock.setColorMode(ColorMode.BAVARIA, "FRONT")    
            elif (self.activeFrontColorStep == 4):
                # set special color party
                self.wordClock.setColorMode(ColorMode.PARTY, "FRONT")
            else:
                # set next color
                self.wordClock.setColorMode(ColorMode.SELECTION, "FRONT")
                self.wordClock.setColor("FRONT", self.generateNextColor((self.activeFrontColorStep - self.NUMBER_OF_SPECIAL_COLORS) * (1.0 / self.COLOR_STEPS)), False)

        # FRONT_BRIGHT
        elif (self.activeItem is self.MenuItem.FRONT_BRIGHT):

            rotationValue = self.BRIGHTNESS_STEPS
            if clockwise: rotationValue *= -1

            self.wordClock.adjustBrightness(rotationValue, "FRONT")

        # BACK_COLOR
        elif (self.activeItem is self.MenuItem.BACK_COLOR):

            # get colorstep from current color
            self.activeBackColorStep = self.getCurrentColorStep("BACK")
            
            if (not clockwise): # counterclockweise
                if ((self.activeBackColorStep + 1) > self.COLOR_STEPS):
                    self.activeBackColorStep = 0
                else:
                    self.activeBackColorStep += 1
            else:   # clockweise
                if ((self.activeBackColorStep - 1) < 0):
                    self.activeBackColorStep = self.COLOR_STEPS
                else:
                    self.activeBackColorStep -= 1

            if (self.activeBackColorStep == 0):
                # set special color warm white
                self.wordClock.setColorMode(ColorMode.WARMWHITE, "BACK")
            elif (self.activeBackColorStep == 1):
                # set special color cold white
                self.wordClock.setColorMode(ColorMode.COLDWHITE, "BACK")
            elif (self.activeBackColorStep == 2):
                # set special color rainbow
                self.wordClock.setColorMode(ColorMode.RAINBOW, "BACK")  
            elif (self.activeBackColorStep == 3):
                # set special color bavaria
                self.wordClock.setColorMode(ColorMode.BAVARIA, "BACK")      
            elif (self.activeBackColorStep == 4):
                # set special color party
                self.wordClock.setColorMode(ColorMode.PARTY, "BACK")
            else:
                # set next color
                self.wordClock.setColorMode(ColorMode.SELECTION, "BACK")
                self.wordClock.setColor("BACK", self.generateNextColor((self.activeBackColorStep - self.NUMBER_OF_SPECIAL_COLORS) * (1.0 / self.COLOR_STEPS)), False)

        # BACK_BRIGHT
        elif (self.activeItem is self.MenuItem.BACK_BRIGHT):

            rotationValue = self.BRIGHTNESS_STEPS
            if clockwise: rotationValue *= -1

            self.wordClock.adjustBrightness(rotationValue, "BACK")

    def generateNextColor(self, hue) -> int:
        (r, g, b) = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
        R, G, B = int(255 * r), int(255 * g), int(255 * b)
        return Color(R, G, B, 0)
    

    def handleButtonPressed(self) -> None:
        # get current led state
        curFrontState = self.wordClock.getCurPowerState("FRONT")
        curBackState = self.wordClock.getCurPowerState("BACK")

        # wakeup clock if currently switched off
        if (self.wordClock.clockIsSleeping()): 
            self.wordClock.wakeupClock()
            self.adjustCurrentActiveMenu()
        else:
            # switch to next menu item
            # only front is active
            if (curFrontState and not curBackState):
                if (self.activeItem.value < self.MenuItem.FRONT_BRIGHT.value):
                    self.activeItem = self.MenuItem(self.activeItem.value + 1)
                else:
                    self.activeItem = self.MenuItem.FRONT_COLOR

            # only back is active
            elif (curBackState and not curFrontState):
                if (self.activeItem.value < self.MenuItem.BACK_BRIGHT.value):
                    self.activeItem = self.MenuItem(self.activeItem.value + 1)
                else:
                    self.activeItem = self.MenuItem.BACK_COLOR

            # front and back are active
            else:
                if (self.activeItem.value < self.NUMBER_OF_ITEMS):
                    self.activeItem = self.MenuItem(self.activeItem.value + 1)
                else:
                    self.activeItem = self.MenuItem.FRONT_COLOR

            # user feedback
            if (self.activeItem == self.MenuItem.FRONT_COLOR):
                self.wordClock.menuBlink("FRONT", "COLOR")
            elif (self.activeItem == self.MenuItem.FRONT_BRIGHT):
                self.wordClock.menuBlink("FRONT", "BRIGHT")
            elif (self.activeItem == self.MenuItem.BACK_COLOR):
                self.wordClock.menuBlink("BACK", "COLOR")
            elif (self.activeItem == self.MenuItem.BACK_BRIGHT):
                self.wordClock.menuBlink("BACK", "BRIGHT")
            

    def handleButtonOnHold(self) -> None:
        # wakeup clock if currently switched off
        if (self.wordClock.clockIsSleeping()): 
            self.wordClock.wakeupClock()
        # sleep clock
        else: self.wordClock.sleepClock()


    def adjustCurrentActiveMenu(self):
        # get current led state
        curFrontState = self.wordClock.getCurPowerState("FRONT")
        curBackState = self.wordClock.getCurPowerState("BACK")

        # if active menu item of disabled part is selected change avtive menu item to enabled part
        # back enabled and front disabled 
        if (curBackState and not curFrontState and (self.activeItem.value <= self.MenuItem.FRONT_BRIGHT.value)):
            self.activeItem = self.MenuItem.BACK_COLOR
        # front enabled and back disabled 
        elif (curFrontState and not curBackState and (self.activeItem.value >= self.MenuItem.BACK_COLOR.value)):
            self.activeItem = self.MenuItem.FRONT_COLOR


    def getCurrentColorStep(self, part: str) -> int:
        curColorMode: ColorMode = self.wordClock.getColorMode(part)

        # special color is set
        if (curColorMode != ColorMode.SELECTION): return self.colorMode2ColorStep(curColorMode)
        # color mode is selection
        else: 
            curColor = self.wordClock.getColor(part)
            return self.color2closestColorStep(curColor)


    def colorMode2ColorStep(self, colorMode: ColorMode) -> int:
        return (colorMode.value - 2)


    def color2closestColorStep(self, color: int) -> int:
        (hue, sat, val) = colorsys.rgb_to_hsv((color >> 16 & 0xff), (color >> 8 & 0xff), (color & 0xff))
        return round((hue / (1.0 / self.COLOR_STEPS)) + self.NUMBER_OF_SPECIAL_COLORS)
