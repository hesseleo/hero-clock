# Copyright (c) 2026 HeRo Developers
# Author: Leonhard Hesse
# Created: December 2026

"""Hardware abstraction layer of the HeRoClock firmware.

The rest of the firmware talks to the hardware only through this package.
Hardware libraries are imported lazily by the real implementations, so the
firmware can run fully simulated without them (see docs/simulation.md).
"""
