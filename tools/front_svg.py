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

"""Convert the CAD export of the front into the SVG used by the /sim web view.

    python3 tools/front_svg.py "WordClock - Front.svg" src/heroclock/hal/sim/templates/front.svg

The CAD export (700 x 700 mm, 1 unit = 1 pt) contains every outline as loose
line and Bezier segments. This script chains them into closed outlines,
assigns each outline to its letter cell of the 10 x 11 grid (or to the logo
below the grid) and writes one filled path per cell with the id
"c<row>-<column>", which the web view lights up.
"""

import collections
import re
import sys

# run from the repository: the package is in src/
sys.path.insert(0, __file__.rsplit("/tools/", 1)[0] + "/src" if "/tools/" in __file__ else "src")

from heroclock.hal.sim.front import COLUMNS, FRONT_LETTERS, ROWS  # noqa: E402

Point = tuple


def parseSegments(svg: str) -> list:
    """Every <path> of the export is one segment: 'M x y L x y' or 'M x y C ...'."""
    segments = []
    for d in re.findall(r'<path d="([^"]+)"', svg):
        command = re.findall(r"[A-Za-z]", d)
        numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", d)]
        points = list(zip(numbers[0::2], numbers[1::2]))
        if command == ["M", "L"]:
            segments.append(("L", points))
        elif command[0] == "M" and set(command[1:]) == {"C"}:
            segments.append(("C", points))
        else:
            raise ValueError("unsupported path: " + d)
    return segments


def key(p: Point) -> Point:
    return (round(p[0], 1), round(p[1], 1))


def chainLoops(segments: list) -> list:
    """Closed outlines as lists of (command, points) in drawing order."""
    ends = collections.defaultdict(list)
    for i, (_, pts) in enumerate(segments):
        ends[key(pts[0])].append(i)
        ends[key(pts[-1])].append(i)
    used, loops = set(), []
    for first in range(len(segments)):
        if first in used:
            continue
        loop, current = [], None
        i = first
        while i is not None:
            used.add(i)
            command, pts = segments[i]
            if current is not None and key(pts[0]) != current:
                pts = pts[::-1]                     # reverse the segment to continue the chain
            loop.append((command, pts))
            current = key(pts[-1])
            i = next((j for j in ends[current] if j not in used), None)
        if key(loop[-1][1][-1]) != key(loop[0][1][0]):
            raise ValueError("open outline near %s" % (loop[0][1][0],))
        loops.append(loop)
    return loops


def bbox(loop: list) -> tuple:
    xs = [p[0] for _, pts in loop for p in pts]
    ys = [p[1] for _, pts in loop for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def pathData(loops: list) -> str:
    def f(v: float) -> str:
        return ("%.2f" % v).rstrip("0").rstrip(".")
    parts = []
    for loop in loops:
        start = loop[0][1][0]
        d = ["M%s %s" % (f(start[0]), f(start[1]))]
        for command, pts in loop:
            d.append(command + " ".join("%s %s" % (f(x), f(y)) for x, y in pts[1:]))
        parts.append("".join(d) + "Z")
    return "".join(parts)


def clusterCentres(values: list, count: int) -> list:
    """Centres of `count` clusters of 1D values (split at the largest gaps)."""
    values = sorted(values)
    gaps = sorted(range(1, len(values)), key=lambda i: values[i] - values[i - 1])[-(count - 1):]
    bounds = [0] + sorted(gaps) + [len(values)]
    return [sum(values[a:b]) / (b - a) for a, b in zip(bounds, bounds[1:])]


def convert(svg: str) -> str:
    viewBox = re.search(r'viewBox="([^"]+)"', svg).group(1)
    size = float(viewBox.split()[2])
    loops = chainLoops(parseSegments(svg))

    panel = [l for l in loops if bbox(l)[2] - bbox(l)[0] > size * 0.9]
    assert len(panel) == 1, "panel outline not found"
    rest = [l for l in loops if l is not panel[0]]

    # letters: tall outlines; dots of Ä/Ö/Ü and small parts are assigned to the nearest cell
    letters = [l for l in rest if bbox(l)[3] - bbox(l)[1] > 40]
    rowCentres = clusterCentres([(bbox(l)[1] + bbox(l)[3]) / 2 for l in letters], ROWS + 1)
    logoY = rowCentres.pop()                          # last cluster: logo below the grid
    columnCentres = clusterCentres(
        [(bbox(l)[0] + bbox(l)[2]) / 2 for l in letters if abs((bbox(l)[1] + bbox(l)[3]) / 2 - logoY) > 100],
        COLUMNS)
    rowPitch = rowCentres[1] - rowCentres[0]

    cells = collections.defaultdict(list)
    logo = []
    for loop in rest:
        x0, y0, x1, y1 = bbox(loop)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if cy > rowCentres[-1] + rowPitch * 0.75:
            logo.append(loop)
            continue
        row = min(range(ROWS), key=lambda r: abs(rowCentres[r] - cy))
        column = min(range(COLUMNS), key=lambda c: abs(columnCentres[c] - cx))
        cells[(row, column)].append(loop)

    # sanity checks: every cell has a letter, equal letters have the same number of outlines
    missing = [(r, c) for r in range(ROWS) for c in range(COLUMNS) if (r, c) not in cells]
    assert not missing, "cells without outline: %s" % missing
    outlines = collections.defaultdict(set)
    for (r, c), cellLoops in cells.items():
        outlines[FRONT_LETTERS[r][c]].add(len(cellLoops))
    inconsistent = {letter: n for letter, n in outlines.items() if len(n) > 1}
    assert not inconsistent, "letters with different outline counts: %s" % inconsistent

    lines = [
        '<!-- generated by tools/front_svg.py from the CAD export "WordClock - Front.svg", do not edit -->',
        '<svg class="front" xmlns="http://www.w3.org/2000/svg" viewBox="%s" role="img" aria-label="Front of the clock">' % viewBox,
        '  <defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        '<feGaussianBlur in="SourceGraphic" stdDeviation="9" result="b1"/>'
        '<feGaussianBlur in="SourceGraphic" stdDeviation="22" result="b2"/>'
        '<feMerge><feMergeNode in="b2"/><feMergeNode in="b1"/><feMergeNode in="SourceGraphic"/></feMerge>'
        '</filter></defs>',
        '  <path class="panel" d="%s"/>' % pathData(panel),
    ]
    for r in range(ROWS):
        for c in range(COLUMNS):
            lines.append('  <path class="letter" id="c%d-%d" d="%s"><title>%s</title></path>'
                         % (r, c, pathData(cells[(r, c)]), FRONT_LETTERS[r][c]))
    lines.append('  <path class="logo" d="%s"/>' % pathData(logo))
    lines.append("</svg>")
    print("cells: %d, outlines: %d, logo outlines: %d, outlines per letter: %s"
          % (len(cells), sum(len(v) for v in cells.values()), len(logo),
             " ".join("%s=%d" % (k, min(v)) for k, v in sorted(outlines.items()))), file=sys.stderr)
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as source:
        result = convert(source.read())
    with open(sys.argv[2], "w", encoding="utf-8") as target:
        target.write(result)
