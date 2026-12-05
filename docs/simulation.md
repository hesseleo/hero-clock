# Simulation mode

Status: **implemented on branch `scarthgap`**; Yocto integration (step 7) open

## Goal

Develop and test the firmware without the clock hardware:

- on a **bare Raspberry Pi Zero W** running the normal Yocto image (no LEDs, no light
  sensor, no encoder, no second Wi-Fi interface `wlan1`)
- directly on a **development machine** (Mac/Linux): `python3 main.py --sim` and a browser,
  for changes to display logic, menu and web API in seconds instead of a Yocto build + flash

Each device can be simulated on its own, so real parts can be added step by step
(e.g. a real KY-040 or a TSL2591 breakout on the bare Pi).

Non-goals: emulating the Pi itself (QEMU), timing-accurate LED signals, changing the
behaviour of the clock.

## Hardware touch points today

| Device | Library / tool | Used in |
|---|---|---|
| LED strips (front 110, back 26, SK6812 RGBW) | `rpi_ws281x` (`PixelStrip`, `Color`, `ws`) | `wordclock.py`, `hmiMenu.py`, `main.py`, `config/ledstrip_config.py`, `config/default_user_config.py` |
| Light sensor TSL2591 (I2C) | `board`, `adafruit_tsl2591` | `autoBrightness.py` |
| Rotary encoder KY-040 | `HeRo.KY040` (libgpiod) | `main.py` |
| Wi-Fi client `wlan0` / hotspot `wlan1` | `nmcli`, `systemctl` via `subprocess` | `connectWifi.py`, `main.py` (`hotspotIsActive`, `runAutohotspotService`) |

The firmware only uses a small part of each API:

- LEDs: `begin()`, `setBrightness()`, `setPixelColor()`, `show()`, plus `Color(r, g, b, w)`
  (a plain 32-bit packing `w<<24 | r<<16 | g<<8 | b`)
- light sensor: `sensor.visible`
- encoder: constructor with rotation and button callbacks
- network: scan, connect, reset to default, hotspot active?, restart hotspot service

## Architecture

A small hardware abstraction layer (HAL) in a new package `hal/`. The rest of the
firmware only talks to the HAL and never imports hardware libraries directly.

```
hal/
  __init__.py      Hardware(simulated): createLedStrips(), createLightSensor(), createEncoder(), createNetwork()
  config.py        which devices are simulated (CLI / env / config file)
  color.py         Color(), color helpers; replaces the rpi_ws281x import of Color
  leds.py          LedStrip interface, RealLedStrip (rpi_ws281x)
  light.py         LightSensor interface, RealLightSensor (TSL2591)
  encoder.py       Encoder interface, RealEncoder (HeRo.KY040)
  network.py       Network interface, RealNetwork (nmcli)
  sim/
    state.py       shared simulator state (pixels, lux, Wi-Fi mode), thread safe
    web.py         Flask blueprint /sim (page + JSON API), only registered in sim mode
    front.py       letters of the front, LED wiring (pixel -> letter, back pixel -> side)
    devices.py     SimLedStrip, SimLightSensor, SimEncoder, SimNetwork
    templates/sim.html
```

Rules:

- **Hardware libraries are imported lazily**, only inside the `Real*` classes. A pure
  simulation therefore runs without `rpi_ws281x`, `gpiod`, `board`, `nmcli`.
- The interfaces mirror what the firmware uses today (see above), so the first step is
  mostly replacing imports and constructor calls, not rewriting logic.
- `Color` moves to `hal/color.py`; `config/*.py` and `hmiMenu.py` import it from there.
  `ledstrip_config.LED_STRIP_TYPE` (`"SK6812_STRIP_RGBW"`) is only resolved in `RealLedStrip`.

### Interfaces

```python
class LedStrip(Protocol):
    def begin(self) -> None: ...
    def numPixels(self) -> int: ...
    def setBrightness(self, brightness: int) -> None: ...
    def setPixelColor(self, n: int, color: int) -> None: ...
    def show(self) -> None: ...

class LightSensor(Protocol):
    @property
    def visible(self) -> int: ...          # raw visible light, same scale as TSL2591.visible

class Encoder(Protocol):                    # constructed with (rotaryCallback, buttonCallback)
    def close(self) -> None: ...

class Network(Protocol):
    def hotspotIsActive(self) -> bool: ...
    def restartHotspotService(self) -> None: ...                 # systemctl restart herohotspot
    def getAvailableWifiNetworks(self, wifiList: list) -> bool: ...    # appends ssid, bars, ...; True = error
    def connectNewWifi(self, ssid: str, password: str) -> int: ...     # 0 = ok, error code otherwise
    def setToDefault(self) -> None: ...
```

`hal.Hardware` creates the devices: `createLedStrips()` returns (front, back),
`createLightSensor()`, `createEncoder(rotaryCallback, buttonCallback)`, `createNetwork()`.
The signatures keep those of the old code, so step 2 is a pure refactoring.

The existing functions in `connectWifi.py` and `hotspotIsActive()` in `main.py` move into
`RealNetwork` unchanged.

## Simulated devices

| Device | Simulation |
|---|---|
| LEDs | `SimLedStrip` keeps a pixel buffer and the brightness. `show()` copies a snapshot into the simulator state, which is exactly what a real strip would display. The web view maps the 110 front pixels back to the 10 × 11 letter grid **using the inverse of the serpentine wiring** from `WordClock.updateFront()` (column by column, even columns bottom-up, odd columns top-down), so wiring bugs show up in the simulation too. RGBW is rendered as RGB plus the white channel. |
| Light sensor | `SimLightSensor.visible` returns the value set in the simulator state (slider on the web page, default: medium room light). |
| Encoder | `SimEncoder` stores the callbacks. The web page sends *rotate left/right*, *press*, *release*; *long press* is press + release after `BUTTON_HOLD_DELAY_S`, so the hold detection in `main.py` stays in use. |
| Network | `SimNetwork` keeps the mode (client / access point), a fixed list of fake SSIDs and the "known" networks. Connect succeeds for a fake SSID and a password of at least 8 characters (error 99 otherwise, like nmcli). Without a known network in range the hotspot check switches to the access point, like `herohotspot`. The mode can be switched on the web page to test the AP and client screens. |

### Web view `/sim`

The page should look like the real clock (see the product photos in the project folder
`06_Produktbilder`):

- square black front panel with rounded corners, 700 × 700 mm; the letter grid
  (≈ 484 × 479 mm) is centred with ≈ 108 mm margin on each side
- stencil-style capital letters; unlit letters stay faintly visible, lit letters shine in
  their LED colour and brightness
- the back light is shown as a coloured glow on the **left and right** side of the panel
  (like on the wall), plus a small strip view of the 26 back pixels for debugging

Back light layout (from memory, to be verified on the real clock): two strips behind the
panel, one on the left and one on the right edge, chained on one data line, 13 pixels each.
Assumption: pixels 0–12 are the left strip, 13–25 the right strip, both starting at the
bottom. The mapping is one table in `hal/sim/front.py`, so it is easy to correct.

Letters of the real front (V3, April 2022, matches the clock on the wall; `time2Word.py`
writes the filler letters as `.`):

```
E S K I S T G E N A U
Z E H N Z W A N Z I G
D R E I V I E R T E L
F Ü N F T V O R J X A
G N A C H X H A L B R
Z W E I N S I E B E N
M Z W Ö L F K F Ü N F
V I E R D R E I E L F
Z E H N E U N A C H T
V S E C H S F N U H R
```

They live in one place in the code (`hal/sim/front.py`) and are checked by a test against
the word masks in `time2Word.py` (every lit pixel of every time must be a letter of the
expected word). The page has no external dependencies (no CDN, no web fonts from the
internet), because the clock may run as an access point without internet access. A bold
system font is used first; an SVG of the front exported from CAD (one path per letter)
can replace it later for the exact stencil look.


A Flask blueprint registered on the existing web server (port 5080) **only in sim mode**:

- `GET /sim`: page showing the front as the real letter grid (letters from `time2Word.py`),
  lit letters in their colour and brightness, the back light as a strip of 26 pixels,
  plus controls: encoder buttons, light slider, Wi-Fi mode switch
- `GET /sim/state`: JSON snapshot (pixels, brightness, lux, Wi-Fi mode), polled by the page
  every 200 ms (no websockets, no extra dependencies)
- `POST /sim/encoder` (`{"action": "cw" | "ccw" | "press" | "release" | "hold"}`),
  `POST /sim/light` (`{"visible": int}`), `POST /sim/wifi` (`{"mode": "client" | "ap"}`)

The page also works from the phone, next to the Android app talking to the same firmware.

## Selecting the simulation

The first source that is set decides the whole selection (no merging between sources):

1. command line: `--sim` (everything) or `--sim=leds,light,wifi`
2. environment: `HEROCLOCK_SIM=all` or `HEROCLOCK_SIM=leds,light,wifi`
3. config file: `/etc/heroclock/hardware.ini` (path overridable via `HEROCLOCK_HARDWARE_CONFIG`), e.g.
   ```ini
   [simulate]
   leds = yes
   light = yes
   encoder = no
   wifi = yes
   ```
4. default: real hardware

Device names: `leds`, `light`, `encoder`, `wifi`. The old `-t/--Test` flag (skip the light
sensor) is removed, `--sim=light` replaces it. The startup log lists which devices are real
and which are simulated.

### Runtime state

`config/saved_user_config.ini` is tracked in git and written at runtime. The directory for
it is `HEROCLOCK_STATE_DIR` if set. Otherwise it is `config/` of the firmware as before, unless
any device is simulated: then it is `~/.local/state/heroclock`, so a simulation run never
modifies the repository or the user config of the real clock.

## Running it

**Development machine**

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-sim.txt
python3 main.py --sim     # then open http://localhost:5080/sim
```

The web server listens on port 5080 (`WEBSERVER_PORT` in `config/wordclock_config.py`), not on
5000 as before, because macOS uses 5000 for the AirPlay receiver.

**Bare Pi with the Yocto image**

- ad hoc: `systemctl edit heroclock` → `[Service]` / `Environment=HEROCLOCK_SIM=leds,light,wifi`
- built in: the recipe gets a package `heroclock-sim` that only installs the systemd drop-in
  `/etc/systemd/system/heroclock.service.d/simulation.conf`; a kas variant
  `kas/heroclock-sim.yml` adds it to the image. Same firmware, same image otherwise.

Then open `http://heroclock:5080/sim`.

## Tests

The HAL makes the firmware testable without hardware:

- unit tests (pytest) for `time2Word` / the pixel mapping (time → expected lit letters via
  `SimLedStrip`), the encoder → menu flow (`SimEncoder`) and auto brightness (`SimLightSensor`)
- run on the development machine (`python3 -m pytest`), later in CI
- tests that need a `WordClock` create it without `__init__` (no timers, threads or config
  file) and set only the attributes the method under test uses

## Implementation steps

Each step is one commit and keeps the real clock working:

1. `hal/color.py`, switch all `Color` / `ws` imports to it (no behaviour change)
2. HAL interfaces + `Real*` implementations, firmware uses the HAL (no behaviour change on the clock)
3. `hal/config.py`: selection via CLI / env / file, remove `-t/--Test`, startup log
4. `SimLedStrip`, `SimLightSensor`, `SimEncoder`, `SimNetwork` + simulator state
5. `/sim` web view
6. `HEROCLOCK_STATE_DIR`, web server port 5080, `requirements-sim.txt`, README section
7. layer: `heroclock-sim` package + `kas/heroclock-sim.yml`
8. first unit tests

## Decisions

- `-t/--Test` is removed, the simulation replaces it.
- `wlan1` on the real clock is a USB Wi-Fi dongle. `RealNetwork` does **not** try to survive
  a missing `wlan1`; on the real clock that is a hardware fault and may crash (systemd
  restarts the firmware, the error is in the journal).
- Polling `/sim/state` every 200 ms is good enough, also for the animated colour modes.

## Assets

The CAD project folder (`01_WordClock`, outside this repo) has the front drawings,
production files (`04_Fertigung`), product photos and the colour mode icons
(`05_Grafik/ColorMode`). Possible later additions to the web view: an SVG of the front
exported from CAD, the colour mode icons for the colour mode display.
