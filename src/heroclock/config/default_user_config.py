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

from heroclock.hal.color import Color
from heroclock.enums import ColorMode

# User Settings
CONFIG_DEFAULT_FRONT_AUTO_BRIGHTNESS = True
CONFIG_DEFAULT_FRONT_BRIGHTNESS_OFFSETT = 0
CONFIG_DEFAULT_BACK_AUTO_BRIGHTNESS = True
CONFIG_DEFAULT_BACK_BRIGHTNESS_OFFSETT = 0
CONFIG_DEFAULT_SYNC_BRIGHTNESS = False
CONFIG_DEFAULT_SYNC_COLOR = False
CONFIG_DEFAULT_COLOR_MODE = ColorMode.WARMWHITE

# Saved Settings
CONFIG_DEFAULT_LED_BRIGHTNESS = 0           # Set to 0 for darkest and 255 for brightest
CONFIG_DEFAULT_LED_FRONT_COLOR = Color(0, 135, 200) # front is blue
CONFIG_DEFAULT_LED_FRONT_RAINBOW = False    # front special color setting rainbow
CONFIG_DEFAULT_LED_BACK_COLOR = Color(125, 40, 0)  # back is orange
CONFIG_DEFAULT_LED_BACK_RAINBOW = False     # front special color setting rainbow
CONFIG_DEFAULT_LED_FRONT_STATUS = True      # switch front LED on and off
CONFIG_DEFAULT_LED_BACK_STATUS = True       # switch back LED on and off
CONFIG_DEFAULT_ALARM_STATUS = False         # no alarm for wakeup and sleep set
CONFIG_DEFAULT_ALARM_PARTS = "BOTH"
CONFIG_DEFAULT_ALARM_WAKE_HOUR = 0
CONFIG_DEFAULT_ALARM_WAKE_MINUTE = 0
CONFIG_DEFAULT_ALARM_SLEEP_HOUR = 0
CONFIG_DEFAULT_ALARM_SLEEP_MINUTE = 0

# Front customization
CONFIG_DEFAULT_CUSTOM_ITIS = True
CONFIG_DEFAULT_CUSTOM_EXACT = True
CONFIG_DEFAULT_CUSTOM_TWENTY = True