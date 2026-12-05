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
import logging
import math
import os
from heroclock import wifi_screen
import threading
import time
from heroclock import time_words
import queue

import numpy as np
from heroclock.config import default_user_config
from heroclock.config import ledstrip_config
from heroclock.config import wordclock_config

from heroclock.alarm import AlarmSleepWake
from collections import OrderedDict
from configparser import ConfigParser
from datetime import datetime, time as dTime
from heroclock.enums import WifiMode, ColorMode
from heroclock.hal.color import Color
from heroclock.hal.leds import LedStrip
from heroclock.repeatable_timer import RepeatableTimer
from threading import Lock
from typing import Callable


CONFIG_FILE_NAME = "saved_user_config.ini"

class UserConfigSetting:
    def __init__(self, section: str, setting: str, value: str) -> None:
        self.section = section
        self.setting = setting
        self.value = value

def roundTimeUpDown(x, base=5):
    return base * round(x/base)

def roundTimeUp(x, base=5):
    return base * int(math.ceil(x/base))

class WordClock:
    def __init__(self, frontStrip: LedStrip, backStrip: LedStrip, stateDir: str) -> None:
        # user configuration, persisted in the state directory
        os.makedirs(stateDir, exist_ok=True)
        self.__configFilePath = os.path.join(stateDir, CONFIG_FILE_NAME)

        # create thread synchronization locks
        self.__lock_brightness = Lock()
        self.__lock_updateFront = Lock()
        self.__lock_updateBack = Lock()
        self.__lock_AccessConfig = Lock()

        # read saved user configuration
        self.__saved_userConfig = ConfigParser()
        self.__saved_userConfig.read(self.__configFilePath)
        # when user config is empty load default values
        if (not self.__saved_userConfig.has_section("SETTINGS")): self.__restoreDefaultConfig()

        # create queue to process saving data to file without blocking main thread
        self.__saveInUserConfigQueue = queue.Queue(wordclock_config.QUEUE_SIZE)

        # create timer for update led matrix within fix interval
        self.__timer_updateClock = RepeatableTimer(wordclock_config.UPDATE_INTERVAL_S, self.__timer_updateTime)

        # current wifi mode
        self.__curWifiMode = WifiMode.UNKNOWN
        # timer for updating wifi screen
        self.__timerWifiScreen: RepeatableTimer = NotImplemented
        # Encoder HMI manipulator callback
        self.__userMenuManipulaterCallback: Callable

        # LED counter for current party mode step
        self.__curPartyStep = 0
        # timer for updating color in party mode
        self.__timerColorParty: RepeatableTimer = NotImplemented

        # LED matrix cache
        self.__curPixelMatrix = time_words.default
        # LED current auto brightness value
        self.__curAutoBrightness: int = 0

        # LED brightness synchronisation 
        self.__syncBrightness: bool = self.__saved_userConfig.getboolean('SETTINGS', 'SyncBrightness')
        # LED color synchronisation
        self.__syncColor: bool = self.__saved_userConfig.getboolean('SETTINGS', 'SyncColor')

        # LED current front status
        self.__curFrontStatus: bool = self.__saved_userConfig.getboolean('FRONT', 'Status')
        # LED current front brightness
        self.__curFrontBrightness: int = self.__saved_userConfig.getint('FRONT', 'Brightness')
        # LED current front auto brightness offset
        self.__curFrontBrightnessOffset: int = self.__saved_userConfig.getint('FRONT', 'BrightOffset')
        # LED current front autobrightness status
        self.__frontAutoBrightStatus: bool = self.__saved_userConfig.getboolean('FRONT','ActiveAutoBright')
        # LED current front color
        self.__curFrontColor: int = self.__saved_userConfig.getint('FRONT', 'Color')
        # LED front color mode
        self.__curFrontColorMode: ColorMode = ColorMode(self.__saved_userConfig.getint('FRONT', 'ColorMode'))

        # LED current back status
        self.__curBackStatus: bool = self.__saved_userConfig.getboolean('BACK', 'Status')
        # LED current back brightness
        self.__curBackBrightness: int = self.__saved_userConfig.getint('BACK', 'Brightness')
        # LED current back auto brightness offset
        self.__curBackBrightnessOffset: int = self.__saved_userConfig.getint('FRONT', 'BrightOffset')
        # LED current back autobrightness status
        self.__backAutoBrightStatus: bool = self.__saved_userConfig.getboolean('BACK','ActiveAutoBright')
        # LED current back color
        self.__curBackColor: int = self.__saved_userConfig.getint('BACK', 'Color')
        # LED back color mode
        self.__curBackColorMode: ColorMode = ColorMode(self.__saved_userConfig.getint('BACK', 'ColorMode'))

        # LED front customization "ES IST"
        self.__customItIs: bool = self.__saved_userConfig.getboolean('CUSTOM', 'ItIs')
        # LED front customization "GENAU"
        self.__customExact: bool = self.__saved_userConfig.getboolean('CUSTOM', 'Exact')
        # LED front customization "ZWANZIG NACH" oder "ZEHN VOR"
        self.__customTwenty: bool = self.__saved_userConfig.getboolean('CUSTOM', 'Twenty')

        # LED strips (real or simulated, see hal/)
        self.__frontStrip = frontStrip
        self.__backStrip = backStrip
        self.__frontStrip.setBrightness(self.__curFrontBrightness)
        self.__backStrip.setBrightness(self.__curBackBrightness)
        self.__frontStrip.begin()
        self.__backStrip.begin()

        # create sleep wakeup alarm
        self.alarmSleepWake: AlarmSleepWake = AlarmSleepWake(self)

        # load saved alarm if enabled
        if(self.__saved_userConfig.getboolean('ALARM', 'Status')):
            wakeTime: dTime = dTime(hour = self.__saved_userConfig.getint('ALARM', 'WakeHour'), minute = self.__saved_userConfig.getint('ALARM', 'WakeMin'))
            sleepTime: dTime = dTime(hour = self.__saved_userConfig.getint('ALARM', 'SleepHour'), minute = self.__saved_userConfig.getint('ALARM', 'SleepMin'))
            parts: str = self.__saved_userConfig.get('ALARM', 'Parts')
            self.alarmSleepWake.setAlarm(wakeTime, sleepTime, parts)

        # update back and front once get synchron startup
        self.__timer_updateTime
        self.updateBack()

        # start timer to update front led matrix on time change
        self.__timer_updateClock.start()

        # start the queue worker for saving config to file
        threading.Thread(target=self.__saveInUserConfigQueue_worker, daemon=True).start()

    def __restoreDefaultConfig(self):
        self.__saved_userConfig.add_section("SETTINGS")
        self.__saved_userConfig.set('SETTINGS', 'SyncBrightness', str(default_user_config.CONFIG_DEFAULT_SYNC_BRIGHTNESS))
        self.__saved_userConfig.set('SETTINGS', 'SyncColor', str(default_user_config.CONFIG_DEFAULT_SYNC_COLOR))

        self.__saved_userConfig.add_section("FRONT")
        self.__saved_userConfig.set('FRONT', 'Status', str(default_user_config.CONFIG_DEFAULT_LED_FRONT_STATUS))
        self.__saved_userConfig.set('FRONT', 'ActiveAutoBright', str(default_user_config.CONFIG_DEFAULT_FRONT_AUTO_BRIGHTNESS))
        self.__saved_userConfig.set('FRONT', 'Brightness', str(default_user_config.CONFIG_DEFAULT_LED_BRIGHTNESS))
        self.__saved_userConfig.set('FRONT', 'BrightOffset', str(default_user_config.CONFIG_DEFAULT_FRONT_BRIGHTNESS_OFFSETT))
        self.__saved_userConfig.set('FRONT', 'Color', str(default_user_config.CONFIG_DEFAULT_LED_FRONT_COLOR))
        self.__saved_userConfig.set('FRONT', 'ColorMode', str(default_user_config.CONFIG_DEFAULT_COLOR_MODE.value))

        self.__saved_userConfig.add_section("BACK")
        self.__saved_userConfig.set('BACK', 'Status', str(default_user_config.CONFIG_DEFAULT_LED_BACK_STATUS))
        self.__saved_userConfig.set('BACK', 'ActiveAutoBright', str(default_user_config.CONFIG_DEFAULT_BACK_AUTO_BRIGHTNESS))
        self.__saved_userConfig.set('BACK', 'Brightness', str(default_user_config.CONFIG_DEFAULT_LED_BRIGHTNESS))
        self.__saved_userConfig.set('BACK', 'BrightOffset', str(default_user_config.CONFIG_DEFAULT_BACK_BRIGHTNESS_OFFSETT))
        self.__saved_userConfig.set('BACK', 'Color', str(default_user_config.CONFIG_DEFAULT_LED_BACK_COLOR))
        self.__saved_userConfig.set('BACK', 'ColorMode', str(default_user_config.CONFIG_DEFAULT_COLOR_MODE.value))

        self.__saved_userConfig.add_section("ALARM")
        self.__saved_userConfig.set('ALARM', 'Status', str(default_user_config.CONFIG_DEFAULT_ALARM_STATUS))
        self.__saved_userConfig.set('ALARM', 'Parts', str(default_user_config.CONFIG_DEFAULT_ALARM_PARTS))
        self.__saved_userConfig.set('ALARM', 'WakeHour', str(default_user_config.CONFIG_DEFAULT_ALARM_WAKE_HOUR))
        self.__saved_userConfig.set('ALARM', 'WakeMin', str(default_user_config.CONFIG_DEFAULT_ALARM_WAKE_MINUTE))
        self.__saved_userConfig.set('ALARM', 'SleepHour', str(default_user_config.CONFIG_DEFAULT_ALARM_SLEEP_HOUR))
        self.__saved_userConfig.set('ALARM', 'SleepMin', str(default_user_config.CONFIG_DEFAULT_ALARM_SLEEP_MINUTE))

        self.__saved_userConfig.add_section("CUSTOM")
        self.__saved_userConfig.set('CUSTOM', 'ItIs', str(default_user_config.CONFIG_DEFAULT_CUSTOM_ITIS))
        self.__saved_userConfig.set('CUSTOM', 'Exact', str(default_user_config.CONFIG_DEFAULT_CUSTOM_EXACT))
        self.__saved_userConfig.set('CUSTOM', 'Twenty', str(default_user_config.CONFIG_DEFAULT_CUSTOM_TWENTY))

        # update config file
        self.__updateConfigFile()
        
    def __updateConfigFile(self):
        self.__lock_AccessConfig.acquire()

        with open(self.__configFilePath, 'w') as file:
            self.__saved_userConfig.write(file)

        self.__lock_AccessConfig.release()


    #############################################################################################################################
    ## TIMER/QUEUE FUNCTIONS ####################################################################################################
    #############################################################################################################################

    # timer callback for updating front led matrix when time changes
    def __timer_updateTime(self) -> None:
        if (self.__curWifiMode == WifiMode.CLIENT):
            timeMatrix = self.__getMatrixFromTime(datetime.now())
            if (not np.array_equal(self.__curPixelMatrix, timeMatrix)):
                self.__curPixelMatrix = timeMatrix
                self.updateFront() 

    # timer callback for animated wifi screen
    def __timer_updateWifiScreen(self):
        self.__curPixelMatrix = wifi_screen.getNextScreen()
        self.updateFront()

    # timer callback for animated color mode
    def __timer_animatedColor(self):
        # update front / back depending on if there using party mode
        if (self.__curFrontColorMode == ColorMode.PARTY): self.updateFront()
        if (self.__curBackColorMode == ColorMode.PARTY): self.updateBack()

    # queue worker to save setting permanently in the userConfig file
    def __saveInUserConfigQueue_worker(self):
        while True:
            item: UserConfigSetting = self.__saveInUserConfigQueue.get()
            self.__saved_userConfig.set(item.section, item.setting, item.value)
            self.__updateConfigFile()
            self.__saveInUserConfigQueue.task_done()


    #############################################################################################################################
    ## WORDCLOCK BASICS #########################################################################################################
    #############################################################################################################################

    def __getMatrixFromTime(self, time) -> np.ndarray:
        myHour = int(time.hour % 12)
        myMinutes = int(roundTimeUp(time.minute) / 5)
        minsExact = time.minute % 5
        if (myMinutes >= 5): myHour = (myHour + 1) % 12
        if (myMinutes == 12): myMinutes = 0

        # set array for minutes
        timeArrayMinutes: np.ndarray = time_words.lst_timeMinutes[myMinutes]

        # Front customication
        # twenty past hour -> ten before half hour+
        if (myMinutes == 4 and not self.__customTwenty): 
            timeArrayMinutes = time_words.tenBeforeHalfHour
            myHour = (myHour + 1) % 12
        # tewnty before hour -> ten past half hour+
        if (myMinutes == 8 and not self.__customTwenty): 
            timeArrayMinutes = time_words.tenPastHalfHour
        # addons "ES IST" and "GENAU"
        timeArrayAddon: np.ndarray = time_words.default
        if (minsExact == 0 and self.__customExact): timeArrayAddon = time_words.exact
        elif (self.__customItIs): timeArrayAddon = time_words.itIs

        # set array for hour
        timeArrayHour: np.ndarray = time_words.default
        # special case "EIN UHR"
        if (myHour == 1 and myMinutes == 0): timeArrayHour = time_words.oneOclockFull
        else: timeArrayHour = time_words.lst_timeHours[myHour]

        return time_words.m_combine(timeArrayHour, timeArrayMinutes, timeArrayAddon)
    
    def getCurrentWifiMode(self) -> WifiMode:
        return self.__curWifiMode

    def getCurrentConfig(self) -> OrderedDict:

        self.__lock_AccessConfig.acquire()

        dataDict: OrderedDict = OrderedDict()

        # SETTINGS
        dataDict["SyncBright"] = str(self.__syncBrightness)
        dataDict["SyncColor"] = str(self.__syncColor)
        # FRONT
        dataDict["FrontStatus"] = str(self.__curFrontStatus)
        dataDict["FrontAutoBright"] = str(self.__frontAutoBrightStatus)
        dataDict["FrontBright"] = str(self.__curFrontBrightness)
        dataDict["FrontBrightOffset"] = str(self.__curFrontBrightnessOffset)
        dataDict["FrontColor"] = str(self.__getHueFromColor(self.__curFrontColor))
        dataDict["FrontColorMode"] = self.__curFrontColorMode.name
        # BACK
        dataDict["BackStatus"] = str(self.__curBackStatus)
        dataDict["BackAutoBright"] = str(self.__backAutoBrightStatus)
        dataDict["BackBright"] = str(self.__curBackBrightness)
        dataDict["BackBrightOffset"] = str(self.__curBackBrightnessOffset)
        dataDict["BackColor"] = str(self.__getHueFromColor(self.__curBackColor))
        dataDict["BackColorMode"] = self.__curBackColorMode.name
        # ALARM
        dataDict["AlarmStatus"] = str(self.__saved_userConfig.getboolean('ALARM', 'Status'))
        dataDict["AlarmParts"] = str(self.__saved_userConfig.get('ALARM', 'Parts'))
        dataDict["AlarmWakeHour"] = str(self.__saved_userConfig.getint('ALARM', 'WakeHour'))
        dataDict["AlarmWakeMin"] = str(self.__saved_userConfig.getint('ALARM', 'WakeMin'))
        dataDict["AlarmSleepHour"] = str(self.__saved_userConfig.getint('ALARM', 'SleepHour'))
        dataDict["AlarmSleepMin"] = str(self.__saved_userConfig.getint('ALARM', 'SleepMin'))
        # CUSTOM
        dataDict['CustomItIs'] = str(self.__customItIs)
        dataDict['CustomExact'] = str(self.__customExact)
        dataDict['CustomTwenty'] = str(self.__customTwenty)

        self.__lock_AccessConfig.release()

        return dataDict

    def initUserMenu(self, manipulatorCalback) -> None:
        self.__userMenuManipulaterCallback = manipulatorCalback

    def updateFront(self) -> None:
        self.__lock_updateFront.acquire()

        if (self.__curFrontStatus and self.__curWifiMode is not WifiMode.UNKNOWN):
            ## convert pixel matrix to one dimentional array ##
            rows = 10
            columns = 11

            # create pixel array
            pixelArray = np.array([0]*rows*columns)
            # run column by column through the matrix
            k = 0
            for i in range( 0, columns, 1 ):
                if (i % 2) == 0: # column number is even
                    for j in range( rows - 1, -1, -1):
                        pixelArray[k] = self.__curPixelMatrix[j][i]
                        k += 1
                else: # column number is odd
                    for j in range( 0, rows, 1):
                        pixelArray[k] = self.__curPixelMatrix[j][i]
                        k += 1

            # set pixels color
            for i in range( 0, pixelArray.size, 1 ):
                if ( pixelArray[i] ):
                    self.__frontStrip.setPixelColor(i, self.__getNextPixelColor("FRONT", i))
                else:
                    self.__frontStrip.setPixelColor(i, Color(0,0,0,0))

            # set brightness
            self.__frontStrip.setBrightness(self.__curFrontBrightness)
        
        # Front LED is switched off or we are in WifiMode.UNKNOWN
        else:
            # switch leds off
            self.__frontStrip.setBrightness(0)

        # write data to led strip
        self.__frontStrip.show()

        # DEBUG
        # logging.debug("DEBUGGING SETTING BRIGHTNESS USER OFFSET - FRONT")
        # logging.debug(' '.join(['Caller :', inspect.stack()[1].function]))
        # logging.debug(' '.join(["Brightness :", str(self.__curFrontBrightness)]))
        # logging.debug(' '.join(["AutoBrightness :", str(self.__curAutoBrightness)]))
        # logging.debug(' '.join(["Useroffset :", str(self.__curFrontBrightnessOffset)]))

        self.__lock_updateFront.release()

    def clearFront(self):
        self.__curPixelMatrix = time_words.default
        self.updateFront()

    def updateBack(self) -> None:
        self.__lock_updateBack.acquire() 

        if (self.__curBackStatus and self.__curWifiMode is not WifiMode.UNKNOWN):
            # set pixels color
            # reset next color to first color
            for i in range( 0, ledstrip_config.LED_BACK_COUNT, 1):
                self.__backStrip.setPixelColor(i, self.__getNextPixelColor("BACK", i))
            # set brightness
            self.__backStrip.setBrightness(self.__curBackBrightness)
        # Back LED is switched off or we are in WifiMode.UNKNOWN
        else:
            # switch leds off
            self.__backStrip.setBrightness(0)

        # write data to led strip
        self.__backStrip.show()

        self.__lock_updateBack.release()

    def setBrightness(self, userInput, frontBack: str) -> None:
        self.__lock_brightness.acquire()
        # activate front/back if disabled
        if (self.__syncBrightness): self.power("BOTH", True)
        else: self.power(frontBack, True)

        # auto brightness and sync on
        if (self.__frontAutoBrightStatus and self.__syncBrightness):
            userBrightness = self.__curAutoBrightness + userInput
            self.__curFrontBrightnessOffset = userInput
            self.__curBackBrightnessOffset = userInput
            self.__curFrontBrightness = self.__brightnessToRange(userBrightness)
            self.__curBackBrightness = self.__brightnessToRange(userBrightness)
            self.updateFront()
            self.updateBack()
            # save to config file
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'BrightOffset', str(userInput)))
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'BrightOffset', str(userInput)))
        
        # no auto brightness and sync on
        elif (not self.__frontAutoBrightStatus and self.__syncBrightness):
            userInput = self.__brightnessToRange(userInput)
            self.__curFrontBrightness = userInput
            self.__curBackBrightness = userInput
            self.updateFront()
            self.updateBack()
            # save to config file
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Brightness', str(userInput)))
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Brightness', str(userInput)))

        # auto brightness on/off and no sync
        elif (not self.__syncBrightness):
            if (frontBack == "FRONT"): 
                if (self.__frontAutoBrightStatus):
                    userBrightness = self.__curAutoBrightness + userInput
                    self.__curFrontBrightnessOffset = userInput
                    self.__curFrontBrightness = self.__brightnessToRange(userBrightness)
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'BrightOffset', str(userInput)))

                else:
                    userInput = self.__brightnessToRange(userInput)
                    self.__curFrontBrightness = userInput
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Brightness', str(userInput)))
                
                self.updateFront()

            # BACK
            else:
                if (self.__backAutoBrightStatus):
                    userBrightness = self.__curAutoBrightness + userInput
                    self.__curBackBrightnessOffset = userInput
                    self.__curBackBrightness = self.__brightnessToRange(userBrightness)
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'BrightOffset', str(userInput)))

                else:
                    userInput = self.__brightnessToRange(userInput)
                    self.__curBackBrightness = userInput
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Brightness', str(userInput)))

                self.updateBack()

        self.__lock_brightness.release()
    
    def setAutoBrightness(self, autoBrightness, frontBack: str) -> None:
        self.__lock_brightness.acquire()

        if (frontBack == "FRONT"):
            if (self.__frontAutoBrightStatus):
                self.__curAutoBrightness = autoBrightness
                userBrightness = self.__curAutoBrightness + self.__curFrontBrightnessOffset
                self.__curFrontBrightness = self.__brightnessToRange(userBrightness)
                self.updateFront()

        else:
            if (self.__backAutoBrightStatus):
                userBrightness = self.__curAutoBrightness + self.__curBackBrightnessOffset
                self.__curBackBrightness = self.__brightnessToRange(userBrightness)
                self.updateBack()

        self.__lock_brightness.release()

    def adjustBrightness(self, adjustValue: int, frontBack: str) -> None:
        self.__lock_brightness.acquire()

        # auto brightness and sync on
        if (self.__frontAutoBrightStatus and self.__syncBrightness):
            # check if offset is in rage
            if ((self.__curFrontBrightnessOffset + adjustValue)  <= 128 and (self.__curFrontBrightnessOffset + adjustValue)  >= -128):
                self.__curFrontBrightnessOffset += adjustValue
                self.__curBackBrightnessOffset = self.__curFrontBrightnessOffset
                userBrightness = self.__curAutoBrightness + self.__curFrontBrightnessOffset
                self.__curFrontBrightness = self.__brightnessToRange(userBrightness)
                self.__curBackBrightness = self.__brightnessToRange(userBrightness)
                # save to config file
                self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'BrightOffset', str(self.__curFrontBrightnessOffset)))
                self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'BrightOffset', str(self.__curBackBrightnessOffset)))
        
        # no auto brightness and sync on
        elif (not self.__frontAutoBrightStatus and self.__syncBrightness):
            brightness = self.__curFrontBrightness + adjustValue
            self.__curFrontBrightness = self.__brightnessToRange(brightness)
            self.__curBackBrightness = self.__brightnessToRange(brightness)
            # save to config file
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Brightness', str(brightness)))
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Brightness', str(brightness)))

        # auto brightness on/off and no sync
        elif (not self.__syncBrightness):
            if (frontBack == "FRONT"):
                # auto brightness
                if (self.__frontAutoBrightStatus):
                    if ((self.__curFrontBrightnessOffset + adjustValue) <= 128 and (self.__curFrontBrightnessOffset + adjustValue) >= -128):
                        self.__curFrontBrightnessOffset += adjustValue
                        userBrightness = self.__curAutoBrightness + self.__curFrontBrightnessOffset
                        self.__curFrontBrightness = self.__brightnessToRange(userBrightness)
                        # save to config file
                        self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'BrightOffset', str(self.__curFrontBrightnessOffset)))

                # no auto brightness
                else:
                    brightness = self.__curFrontBrightness + adjustValue
                    self.__curFrontBrightness = self.__brightnessToRange(brightness)
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Brightness', str(brightness)))
                
            # BACK
            else:
                # auto brightness
                if (self.__backAutoBrightStatus):
                    if ((self.__curBackBrightnessOffset + adjustValue) <= 128 and (self.__curBackBrightnessOffset + adjustValue) >= -128):
                        self.__curBackBrightnessOffset += adjustValue
                        userBrightness = self.__curAutoBrightness + self.__curBackBrightnessOffset
                        self.__curBackBrightness = self.__brightnessToRange(userBrightness)
                        # save to config file
                        self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'BrightOffset', str(self.__curBackBrightnessOffset)))

                # no auto brightness
                else:
                    brightness = self.__curBackBrightness + adjustValue
                    self.__curBackBrightness = self.__brightnessToRange(brightness)
                    # save to config file
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Brightness', str(brightness)))
                
        self.updateFront()
        self.updateBack()

        self.__lock_brightness.release()

    def getBrightnessUserOffset(self, frontBack: str) -> int:
        if (frontBack == "FRONT"):
            return self.__curFrontBrightnessOffset
        else:
            return self.__curBackBrightnessOffset

    def getCurBrightness(self, frontBack: str) -> int:
        if (frontBack == "FRONT"):
            return self.__curFrontBrightness
        else:
            return self.__curBackBrightness

    def autoBrightnessIsActive(self) -> bool:
        if (self.__frontAutoBrightStatus or self.__backAutoBrightStatus): return True
        else: return False

    def setColor(self, part: str, color: int, wwKeep: bool, storeColor: bool = True) -> None:
        # color sync is on
        if (self.__syncColor):
            curColor = 0
            if (part == "FRONT"): curColor = self.__curFrontColor
            elif (part == "BACK"): curColor = self.__curBackColor
            if (wwKeep): color = self.__setColorOnly(curColor, color)
            self.__curFrontColor = color
            self.__curBackColor = color
            if (storeColor):
                self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Color', str(color)))
                self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Color', str(color)))
            self.updateFront()
            self.updateBack()

        elif (part == "FRONT"):
            if (wwKeep): color = self.__setColorOnly(self.__curFrontColor, color)
            self.__curFrontColor = color
            if (storeColor): self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Color', str(color)))
            self.updateFront()

        elif (part == "BACK"):
            if (wwKeep): color = self.__setColorOnly(self.__curBackColor, color)
            self.__curBackColor = color
            if (storeColor): self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Color', str(color)))
            self.updateBack()

    def getColor(self, part: str) -> int:
        if (part == 'FRONT'): return self.__curFrontColor 
        elif (part == "BACK"): return self.__curBackColor
        else: return NotImplemented


    def setColorMode(self, specialColor: ColorMode, part: str = "NONE"):
        # check for color sync
        if (self.__syncColor):
            # switch on front and back
            self.power("BOTH", True)
            # set color mode
            self.__curFrontColorMode = specialColor
            self.__curBackColorMode = specialColor
            # refresh LEDs
            self.updateFront()
            self.updateBack()
            # save settings remanent
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'ColorMode', str(specialColor.value)))
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'ColorMode', str(specialColor.value)))  

        elif (part == 'FRONT'):
            # switch on front
            self.power("FRONT", True)
            # set color mode
            self.__curFrontColorMode = specialColor
            # refresh LEDs
            self.updateFront()
            # save settings remanent
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'ColorMode', str(specialColor.value)))

        elif (part == "BACK"):
            # switch on back
            self.power("BACK", True)
            # set color mode
            self.__curBackColorMode = specialColor
            # refresh LEDs
            self.updateBack()
            # save settings remanent
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'ColorMode', str(specialColor.value)))  

    def getColorMode(self, part: str) -> ColorMode:
        if (part == 'FRONT'): return self.__curFrontColorMode
        elif (part == "BACK"): return self.__curBackColorMode
        else: return NotImplemented
        

    def menuBlink(self, part: str, setting: str) -> None:
        self.__lock_brightness.acquire()

        if (part == "FRONT"):
            storeColor = self.__curFrontColor
            storeBrightness = self.__curFrontBrightness
            self.__curFrontBrightness = 0
            self.updateFront()
            time.sleep(0.2)
            self.__curFrontBrightness = storeBrightness
            self.__curFrontColor = storeColor
            self.updateFront()
        elif (part == "BACK"):
            storeBrightness = self.__curBackBrightness
            self.__curBackBrightness = 0
            self.updateBack()
            time.sleep(0.2)
            self.__curBackBrightness = storeBrightness
            self.updateBack()

        self.__lock_brightness.release()


    #############################################################################################################################
    ## SETTINGS #################################################################################################################
    #############################################################################################################################

    def getWifiMode(self) -> WifiMode:
        return self.__curWifiMode

    def setWifiMode(self, mode: WifiMode):
        # only update on change
        if (self.__curWifiMode != mode):
            # DEBUG
            logging.debug("WORDCLOCK: Wifi Mode Changed")
            self.__curWifiMode = mode
            if (mode == WifiMode.CLIENT):
                # stop wifi screen
                if (self.__timerWifiScreen is not NotImplemented): self.__timerWifiScreen.cancel()
                # cleare front
                self.clearFront()
                # restore last led state and color
                self.__curFrontStatus = self.__saved_userConfig.getboolean('FRONT', 'Status')
                self.__curBackStatus = self.__saved_userConfig.getboolean('BACK', 'Status')
                self.setColor("FRONT", self.__saved_userConfig.getint('FRONT', 'Color'), False)
                self.setColor("BACK", self.__saved_userConfig.getint('BACK', 'Color'), False)
                self.__curFrontColorMode = ColorMode(self.__saved_userConfig.getint('FRONT', 'ColorMode'))
                self.__curBackColorMode = ColorMode(self.__saved_userConfig.getint('BACK', 'ColorMode'))

            elif (mode == WifiMode.ACCESS_POINT):
                # start wifi screen
                if (self.__timerWifiScreen is NotImplemented or (self.__timerWifiScreen is not NotImplemented and not self.__timerWifiScreen.is_alive())):
                    # save current led state, mode and color
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Status', str(self.__curFrontStatus)))
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Status', str(self.__curBackStatus)))
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'ColorMode', str(self.__curFrontColorMode.value)))
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'ColorMode', str(self.__curBackColorMode.value)))
                    self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Color', str(self.__curFrontColor)))
                    self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Color', str(self.__curBackColor)))
                    # cleare front
                    self.clearFront()
                    # set wifi screen specific color
                    self.setColor("FRONT", Color(0, 255, 0, 255), False, False)
                    self.__curFrontColorMode = ColorMode.SELECTION
                    self.power("FRONT", True, False)
                    self.power("BACK", False, False)
                    # start new timer
                    self.__timerWifiScreen = RepeatableTimer(0.65, self.__timer_updateWifiScreen)
                    self.__timerWifiScreen.start()

    def setWifiScreenFinished(self):
        # stop wifi screen
        if (self.__timerWifiScreen is not NotImplemented): self.__timerWifiScreen.cancel()
        # set front to complete wifi symbol
        self.__curPixelMatrix = wifi_screen.wifi3
        self.updateFront()

    def power(self, part: str, powerOn: bool, storeState: bool = True):
        if (part == "FRONT" and self.__curFrontStatus != powerOn):
            self.__curFrontStatus = powerOn
            self.updateFront()
            # save current led state
            if (storeState): self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Status', str(self.__curFrontStatus)))
            
        elif (part == "BACK" and self.__curBackStatus != powerOn):
            self.__curBackStatus = powerOn
            self.updateBack()
            # save current led state
            if (storeState): self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Status', str(self.__curBackStatus)))

        elif (part == "BOTH" and (self.__curFrontStatus != powerOn or self.__curBackStatus != powerOn)):
            self.__curFrontStatus = powerOn
            self.__curBackStatus = powerOn
            self.updateFront()
            self.updateBack()
            # save current led state
            if (storeState): self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Status', str(self.__curFrontStatus)))
            if (storeState): self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Status', str(self.__curBackStatus)))

        self.__userMenuManipulaterCallback()

    def getCurPowerState(self, part: str) -> bool:
        if (part == "FRONT"): return self.__curFrontStatus
        else: return self.__curBackStatus

    def sleepClock(self):
        # only used from encoder to set clock to "sleep"
        # special: save current LED state befor changing to make it possible to restore them on wakeup
        self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'Status', str(self.__curFrontStatus)))
        self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'Status', str(self.__curBackStatus)))
        # switch off leds front and back -> "SLEEP"
        self.__curFrontStatus = False
        self.__curBackStatus = False
        self.updateFront()
        self.updateBack()
    
    def wakeupClock(self):
        if (self.clockIsSleeping()):
            # restore last led state
            self.__curFrontStatus = self.__saved_userConfig.getboolean('FRONT', 'Status')
            self.__curBackStatus = self.__saved_userConfig.getboolean('BACK', 'Status')
            # if clock is still sleeping force front and back activation
            if (self.clockIsSleeping()): self.power("BOTH", True)
            # update LEDs
            self.updateFront()
            self.updateBack()

    def clockIsSleeping(self) -> bool:
        if (not self.__curFrontStatus and not self.__curBackStatus): return True
        else: return False

    def changeSettings(self, setting: str, value: bool):
        if (setting == "SyncBright"):
            self.__syncBrightness = value
            # update LEDs
            self.adjustBrightness(0, "FRONT")
            self.adjustBrightness(0, "BACK")
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('SETTINGS', 'SyncBrightness', str(value)))
        elif (setting == "SyncColor"):
            self.__syncColor = value
            # sync color mode
            self.setColorMode(self.__curFrontColorMode)
            # update LEDs
            self.setColor("FRONT", self.__curFrontColor, True)
            self.setColor("BACK", self.__curFrontColor, True)
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('SETTINGS', 'SyncColor', str(value)))
        elif (setting == "FrontStatus"):
            # update LEDs
            self.power("FRONT", value)
        elif (setting == "BackStatus"):
            # update LEDs
            self.power("BACK", value)
        elif (setting == "FrontAutoBright"):
            self.__frontAutoBrightStatus = value
            # update LEDs
            self.adjustBrightness(0, "FRONT")
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('FRONT', 'ActiveAutoBright', str(value)))
        elif (setting == "BackAutoBright"):
            self.__backAutoBrightStatus = value
            # update LEDs
            self.adjustBrightness(0, "BACK")
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('BACK', 'ActiveAutoBright', str(value)))
        elif (setting == "CustomItIs"):
            # update LEDs
            self.__customItIs = value
            # update LEDs
            self.__timer_updateTime()
            # update config file   
            self.__saveToUserConfigAsync(UserConfigSetting('CUSTOM', 'ItIs', str(value)))
        elif (setting == "CustomExact"):
            # update LEDs
            self.__customExact = value 
            self.__timer_updateTime()
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('CUSTOM', 'Exact', str(value)))
        elif (setting == "CustomTwenty"):
            # update LEDs
            self.__customTwenty = value
            self.__timer_updateTime()
            # update config file
            self.__saveToUserConfigAsync(UserConfigSetting('CUSTOM', 'Twenty', str(value)))

    def saveAlarmTime(self, status: bool, wakeTime: dTime = NotImplemented, sleepTime: dTime = NotImplemented, consideredParts: str = NotImplemented):
        # save alarm to config file
        self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'Status', str(status)))
        if(consideredParts != NotImplemented):
            self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'Parts', consideredParts))
        if(wakeTime != NotImplemented):
            self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'WakeHour', str(wakeTime.hour)))
            self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'WakeMin', str(wakeTime.minute)))
        if(sleepTime != NotImplemented):
            self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'SleepHour', str(sleepTime.hour)))
            self.__saveToUserConfigAsync(UserConfigSetting('ALARM', 'SleepMin', str(sleepTime.minute)))


    #############################################################################################################################
    ## HELPER ###################################################################################################################
    #############################################################################################################################

    def __brightnessToRange(self, brightness: int) -> int:
        if (brightness < ledstrip_config.LED_BRIGHTNESS_MIN): return ledstrip_config.LED_BRIGHTNESS_MIN
        elif (brightness > ledstrip_config.LED_BRIGHTNESS_MAX): return ledstrip_config.LED_BRIGHTNESS_MAX
        else: return brightness

    def __getColorOnly(self, color: int) -> int:
        return color & 0xffffff

    def __getWwOnly(self, color: int) -> int:
        return color & (0xff << 24)

    def __setColorOnly(self, oldColor: int, color: int) -> int:
        newColor = self.__getWwOnly(oldColor)
        newColor |= (color & 0xffffff)
        return newColor
    
    def __getHueFromColor(self, color: int) -> float:
        (hue, sat, val) = colorsys.rgb_to_hsv((color >> 16 & 0xff), (color >> 8 & 0xff), (color & 0xff))
        return hue * 360

    def __saveToUserConfigAsync(self, userConfigSetting: UserConfigSetting):
        try:
            self.__saveInUserConfigQueue.put_nowait(userConfigSetting)
        except queue.Full:
            logging.error("Error on saving to config file. The queue is full!")

    def __getNextPixelColor(self, part: str, pixelNum: int) -> int:
        colorForPixel: int = Color(0, 0, 0, 0)
        colorIter: int = 0
        colorSteps: int = 0

        ## NORMAL MODE ##################################################################################################
        if (part == "FRONT" and self.__curFrontColorMode == ColorMode.SELECTION): colorForPixel = self.__curFrontColor
        elif (part == "BACK" and self.__curBackColorMode == ColorMode.SELECTION): colorForPixel = self.__curBackColor

        ## WARMWHITE MODE ###############################################################################################
        elif (part == "FRONT" and self.__curFrontColorMode == ColorMode.WARMWHITE): colorForPixel = Color(0, 0, 0, 255)
        elif (part == "BACK" and self.__curBackColorMode == ColorMode.WARMWHITE): colorForPixel = Color(0, 0, 0, 255)

        ## COLDWHITE MODE ###############################################################################################
        elif (part == "FRONT" and self.__curFrontColorMode == ColorMode.COLDWHITE): colorForPixel = Color(255, 255, 255)
        elif (part == "BACK" and self.__curBackColorMode == ColorMode.COLDWHITE): colorForPixel = Color(255, 255, 255)

        ## BAVARIA MODE #################################################################################################
        elif (part == "FRONT" and self.__curFrontColorMode == ColorMode.BAVARIA):
            # alternately blue and warm white
            if ((pixelNum % 2) == 0): colorForPixel = Color(255, 255, 255) # cold white
            else: colorForPixel = Color(0, 153, 213) # blue
        
        elif (part == "BACK" and self.__curBackColorMode == ColorMode.BAVARIA):
            # set color blue and warm white alternately
            if ((int(pixelNum/2) % 2) == 0): colorForPixel = Color(255, 255, 255) # cold white
            else: colorForPixel = Color(0, 153, 213) # blue

        ## RAINBOW ######################################################################################################
        elif (part == "FRONT" and self.__curFrontColorMode == ColorMode.RAINBOW): 
            # rainbow from left to right
            colorIter = (int(pixelNum / 10))
            colorSteps = 11
            hue = (colorIter * (1.0 / colorSteps))
            (r, g, b) = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            R, G, B = int(255 * r), int(255 * g), int(255 * b)
            colorForPixel = Color(R, G, B)

        elif (part == "BACK" and self.__curBackColorMode == ColorMode.RAINBOW): 
            # mirrow left side
            if (pixelNum < int(ledstrip_config.LED_BACK_COUNT / 2)): pixelNum = (int(ledstrip_config.LED_BACK_COUNT / 2) - 1) - pixelNum
            # rainbow from top to bottom
            colorIter = (int(pixelNum % (ledstrip_config.LED_BACK_COUNT / 2)))
            colorSteps = ledstrip_config.LED_BACK_COUNT 
            hue = (colorIter * (1.0 / colorSteps))
            (r, g, b) = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            R, G, B = int(255 * r), int(255 * g), int(255 * b)
            colorForPixel = Color(R, G, B)

        ## PARTY #########################################################################################################
        # front party color mode is activated
        elif ((part == "FRONT" and self.__curFrontColorMode == ColorMode.PARTY) or (part == "BACK" and self.__curBackColorMode == ColorMode.PARTY)):
            # check if party timer is not running
            if (self.__timerColorParty is NotImplemented):   
                # create timer for flow color mode and start it
                self.__timerColorParty = RepeatableTimer(ledstrip_config.LED_ANIMATION_TIMER_INTERVAL, self.__timer_animatedColor)
                self.__timerColorParty.start()

            hue: float = (1.0 * self.__curPartyStep / ledstrip_config.LED_COLOR_PARTY_STEPS)
            (r, g, b) = colorsys.hsv_to_rgb(hue, 1.0, 1.0)
            R, G, B = round(255 * r), round(255 * g), round(255 * b)
            colorForPixel = Color(R, G, B)

            # prepare for next pixel color
            if (self.__curPartyStep == ledstrip_config.LED_COLOR_PARTY_STEPS): self.__curPartyStep = 0
            else: self.__curPartyStep += 1

        # PARTY color mode is not used
        if (self.__curFrontColorMode != ColorMode.PARTY and self.__curBackColorMode != ColorMode.PARTY):
            if (self.__timerColorParty is not NotImplemented):
                # delete party mode timer
                self.__timerColorParty.cancel()
                self.__timerColorParty = NotImplemented

        return colorForPixel
