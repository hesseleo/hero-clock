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

# Time Update Interval
UPDATE_INTERVAL_S = 1   # Update interval of the clock

# Save User Config Queue Size
QUEUE_SIZE = 50

# Pinning Encoder
PIN_CLK = 5
PIN_DT = 6
PIN_BUTTON = 13

# User Interface
BUTTON_HOLD_DELAY_S = 1.5

# run autohotspot permanently
AUTOHOTSPOT_PERMANENT = True
# wait for hotspot delay
AUTOHOTSPOT_STARTUP_DELAY_S = 10

# Web server (REST API for the app, web pages, /sim)
# not 5000: macOS uses it for the AirPlay receiver
WEBSERVER_PORT = 5080
