# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2022

from datetime import datetime, time
from heroEnums import WifiMode
from repeatableTimer import RepeatableTimer

class AlarmSleepWake():

    def __init__(self, wordClock) -> None:
        self.__heroClock = wordClock
        self.__alarmIsUsed: bool = False
        self.__alarmAlreadyExecuted: bool = False
        self.__wakeTime_Bmin: time = NotImplemented
        self.__sleepTime_Bmin: time = NotImplemented
        self.__alarmTimer: RepeatableTimer = NotImplemented
        self.__consideredParts: str = "NONE"

    def __timeBaseMinute(self, timeBaseMicrosec: time) -> time:
        return timeBaseMicrosec.replace(second=0, microsecond=0)

    def __checkForAlarm(self) -> None:
        # DEBUG
        print("check for alarm")
                  
        # check if we are still using the alarm feature and if clock is in normal mode
        if (self.__alarmIsUsed and (self.__heroClock.getCurrentWifiMode() == WifiMode.CLIENT)):
            # get current time
            currentTime_Bmin: time = self.__timeBaseMinute(datetime.now().time())

            # DEBUG
            print("alarm now:", str(time.__eq__(currentTime_Bmin, self.__wakeTime_Bmin)))

            # check if current time is wake time
            if(time.__eq__(currentTime_Bmin, self.__wakeTime_Bmin)):
                # time to wakeup HeRoClock!
                if(not self.__alarmAlreadyExecuted):
                    self.__heroClock.power(self.__consideredParts, True)
                    self.__alarmAlreadyExecuted = True

            # check if current time is sleep time
            elif(time.__eq__(currentTime_Bmin, self.__sleepTime_Bmin)):
                # time to sleep HeRoClock!
                if(not self.__alarmAlreadyExecuted):
                    self.__heroClock.power(self.__consideredParts, False)
                    self.__alarmAlreadyExecuted = True

            # prepare for next alarm
            elif(self.__alarmAlreadyExecuted): self.__alarmAlreadyExecuted = False          

    def setAlarm(self, wakeTime: time, sleepTime: time, consideredParts: str):
        # save wake and sleep time and considered part
        self.__wakeTime_Bmin = self.__timeBaseMinute(wakeTime)
        self.__sleepTime_Bmin = self.__timeBaseMinute(sleepTime)
        self.__consideredParts = consideredParts
        # enable alarm timer and reset multible execution blocker
        self.__alarmIsUsed = True
        self.__alarmAlreadyExecuted: bool = False
        
        # cancel old timer if existing
        if (self.__alarmTimer != NotImplemented): self.__alarmTimer.cancel()
        # init and start new alarm timer. running once a second
        self.__alarmTimer = RepeatableTimer(1, self.__checkForAlarm)
        self.__alarmTimer.start()
        # save alarm remanent
        self.__heroClock.saveAlarmTime(self.__alarmIsUsed, self.__wakeTime_Bmin, self.__sleepTime_Bmin, self.__consideredParts)

    def cancelAlarm(self):
        # disable alarm and remove timer
        self.__alarmIsUsed = False
        if(self.__alarmTimer != NotImplemented):
            self.__alarmTimer.cancel()
            self.__alarmTimer = NotImplemented
        # save alarm remanent
        self.__heroClock.saveAlarmTime(self.__alarmIsUsed)





