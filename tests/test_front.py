# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Letters of the front and the LED wiring used by the simulator."""

import re
import threading
from pathlib import Path

import numpy as np

import time2Word
from hal.sim.devices import SimLedStrip
from hal.sim.front import (BACK_SIDE_LENGTH, COLUMNS, FRONT_LETTERS, ROWS,
                           backPixelToPosition, frontPixelToCell)
from wordclock import WordClock

import config.ledstrip_config as ledstrip_config


def headerGrid():
    """Letter grid from the header comment of time2Word.py ('.' = filler letter)."""
    text = Path(time2Word.__file__).read_text(encoding="utf-8")
    rows = re.findall(r"^# ((?:\S ){10}\S)\s*$", text, re.MULTILINE)[:ROWS]
    return [row.replace(" ", "") for row in rows]


def allMasks():
    return [(name, value) for name, value in vars(time2Word).items()
            if isinstance(value, np.ndarray) and value.shape == (ROWS, COLUMNS)]


def test_front_letters_shape():
    assert len(FRONT_LETTERS) == ROWS
    assert all(len(row) == COLUMNS for row in FRONT_LETTERS)


def test_front_letters_match_time2word_header():
    header = headerGrid()
    assert len(header) == ROWS
    for r in range(ROWS):
        for c in range(COLUMNS):
            if header[r][c] != ".":
                assert FRONT_LETTERS[r][c] == header[r][c], (r, c)


def test_masks_never_light_filler_letters():
    header = headerGrid()
    masks = allMasks()
    assert len(masks) > 20
    for name, mask in masks:
        for r, c in zip(*np.nonzero(mask)):
            assert header[r][c] != ".", "%s lights filler letter at row %d, column %d" % (name, r, c)


def test_front_pixel_mapping_is_a_bijection():
    cells = {frontPixelToCell(p) for p in range(ROWS * COLUMNS)}
    assert cells == {(r, c) for r in range(ROWS) for c in range(COLUMNS)}


def test_front_pixel_mapping_is_inverse_of_updateFront(bareWordClock, monkeypatch):
    """Light one cell at a time through WordClock.updateFront() and map the pixel back."""
    from heroEnums import WifiMode

    strip = SimLedStrip("test-front", ledstrip_config.LED_FRONT_COUNT)
    clock = bareWordClock(lock_updateFront=threading.Lock(), curFrontStatus=True,
                          curWifiMode=WifiMode.CLIENT, curFrontBrightness=100, frontStrip=strip)
    monkeypatch.setattr(WordClock, "_WordClock__getNextPixelColor", lambda self, part, n: 0xFF000000)

    for r in range(ROWS):
        for c in range(COLUMNS):
            matrix = np.zeros((ROWS, COLUMNS), dtype=np.bool_)
            matrix[r][c] = True
            clock._WordClock__curPixelMatrix = matrix
            clock.updateFront()
            lit = [n for n, color in enumerate(strip._pixels) if color]
            assert len(lit) == 1
            assert frontPixelToCell(lit[0]) == (r, c)


def test_back_pixel_mapping():
    assert ledstrip_config.LED_BACK_COUNT == 2 * BACK_SIDE_LENGTH
    positions = [backPixelToPosition(p) for p in range(ledstrip_config.LED_BACK_COUNT)]
    assert len(set(positions)) == ledstrip_config.LED_BACK_COUNT
    assert positions[0] == ("left", 0)
    assert positions[BACK_SIDE_LENGTH] == ("right", 0)
