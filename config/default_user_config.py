# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: September 2022

from rpi_ws281x import Color

# User Settings
CONFIG_DEFAULT_FRONT_AUTO_BRIGHTNESS = True
CONFIG_DEFAULT_FRONT_BRIGHTNESS_OFFSETT = 0
CONFIG_DEFAULT_BACK_AUTO_BRIGHTNESS = True
CONFIG_DEFAULT_BACK_BRIGHTNESS_OFFSETT = 0
CONFIG_DEFAULT_SYNC_BRIGHTNESS = True
CONFIG_DEFAULT_SYNC_COLOR = True

# Saved Settings
CONFIG_DEFAULT_LED_BRIGHTNESS = 0    # Set to 0 for darkest and 255 for brightest
CONFIG_DEFAULT_LED_FRONT_COLOR = Color(0, 0, 0, 255) # warm white is default
CONFIG_DEFAULT_LED_BACK_COLOR = Color(0, 0, 0, 255)  # warm white is default
CONFIG_DEFAULT_LED_FRONT_STATUS = True  # switch front LED on and off
CONFIG_DEFAULT_LED_BACK_STATUS = True   # switch back LED on and off
# Front customization
CONFIG_DEFAULT_CUSTOM_ITIS = True
CONFIG_DEFAULT_CUSTOM_EXACT = True
CONFIG_DEFAULT_CUSTOM_TWENTY = True