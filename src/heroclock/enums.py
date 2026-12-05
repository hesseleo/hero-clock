# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (c) 2022 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2022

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

from enum import Enum

class WifiMode(Enum):
    ACCESS_POINT = 0
    CLIENT = 1
    UNKNOWN = 5

class ColorMode(Enum):
    SELECTION = 1
    WARMWHITE = 2
    COLDWHITE = 3
    RAINBOW = 4
    BAVARIA = 5
    PARTY = 6