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

"""Sleep / wake alarm (heroclock/alarm.py) with a fake clock, no timer thread."""

from datetime import datetime, time

import pytest

from heroclock import alarm as alarmModule
from heroclock.enums import WifiMode


class FakeWordClock:
    def __init__(self):
        self.calls = []

    def getCurrentWifiMode(self):
        return WifiMode.CLIENT

    def power(self, part, powerOn):
        self.calls.append((part, powerOn))

    def saveAlarmTime(self, *args):
        pass


@pytest.fixture
def alarm(monkeypatch):
    """AlarmSleepWake with a settable clock; returns (alarm, wordClock, setNow, check)."""
    now = {"value": datetime(2026, 12, 5, 6, 0, 0)}

    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now["value"]

    monkeypatch.setattr(alarmModule, "datetime", FakeDatetime)
    wordClock = FakeWordClock()
    instance = alarmModule.AlarmSleepWake(wordClock)

    def setNow(*args):
        now["value"] = datetime(*args)

    def check():
        instance._AlarmSleepWake__checkForAlarm()

    yield instance, wordClock, setNow, check
    instance.cancelAlarm()


def test_wake_one_minute_after_sleep(alarm):
    instance, wordClock, setNow, check = alarm
    instance.setAlarm(wakeTime=time(22, 31), sleepTime=time(22, 30), consideredParts="BOTH")

    for second in (0, 1, 59):                       # checked every second
        setNow(2026, 12, 5, 22, 30, second)
        check()
    for second in (0, 1, 59):
        setNow(2026, 12, 5, 22, 31, second)
        check()

    assert wordClock.calls == [("BOTH", False), ("BOTH", True)]


def test_sleep_one_minute_after_wake(alarm):
    instance, wordClock, setNow, check = alarm
    instance.setAlarm(wakeTime=time(7, 0), sleepTime=time(7, 1), consideredParts="FRONT")

    setNow(2026, 12, 5, 7, 0, 0); check()
    setNow(2026, 12, 5, 7, 1, 0); check()

    assert wordClock.calls == [("FRONT", True), ("FRONT", False)]


def test_once_per_minute_and_again_next_day(alarm):
    instance, wordClock, setNow, check = alarm
    instance.setAlarm(wakeTime=time(7, 0), sleepTime=time(22, 0), consideredParts="BOTH")

    for second in range(0, 60, 10):
        setNow(2026, 12, 5, 7, 0, second); check()
    setNow(2026, 12, 5, 12, 0, 0); check()
    setNow(2026, 12, 6, 7, 0, 5); check()

    assert wordClock.calls == [("BOTH", True), ("BOTH", True)]


def test_no_action_in_access_point_mode(alarm, monkeypatch):
    instance, wordClock, setNow, check = alarm
    monkeypatch.setattr(wordClock, "getCurrentWifiMode", lambda: WifiMode.ACCESS_POINT)
    instance.setAlarm(wakeTime=time(7, 0), sleepTime=time(22, 0), consideredParts="BOTH")

    setNow(2026, 12, 5, 7, 0, 0); check()

    assert wordClock.calls == []
