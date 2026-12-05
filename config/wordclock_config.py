# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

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
