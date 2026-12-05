# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Color values of the LED strips.

A color is a plain int packed like the rpi_ws281x library does it:
white << 24 | red << 16 | green << 8 | blue (each channel 0-255).
"""


def Color(red: int, green: int, blue: int, white: int = 0) -> int:
    """Pack the given channels into a 32-bit WRGB color value."""
    return (white << 24) | (red << 16) | (green << 8) | blue


def red(color: int) -> int:
    return (color >> 16) & 0xff


def green(color: int) -> int:
    return (color >> 8) & 0xff


def blue(color: int) -> int:
    return color & 0xff


def white(color: int) -> int:
    return (color >> 24) & 0xff
