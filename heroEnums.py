# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2022

from enum import Enum

class WifiMode(Enum):
    ACCESS_POINT = 0
    CLIENT = 1
    UNKNOWN = 5

class ColorMode(Enum):
    SELECTION = 1
    WARMWHITE = 2
    COLDWHITE = 3
    BAVARIA = 4
    RAINBOW = 5
    PARTY = 6