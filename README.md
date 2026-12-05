# HeRoClock

Firmware of the HeRo word clock: a German word clock with 110 front LEDs behind a letter
grid, 26 back light LEDs, an ambient light sensor and a rotary encoder, running on a
Raspberry Pi Zero W. The clock is controlled with the encoder on the device and with the
Android app over a REST API.

![HeRoClock on the wall: "ES IST ZEHN VOR ZEHN", back light in rainbow colours](docs/images/heroclock.jpg)

The firmware runs on the clock as part of a Yocto image built with
[meta-heroclock](https://github.com/hesseleo/meta-heroclock). Without the clock hardware it
runs simulated, on a bare Raspberry Pi or on a development machine.

## Hardware

| Part | Connection |
|---|---|
| Front: 110 SK6812 RGBW LEDs (10 × 11 letter grid) | GPIO12, PWM channel 0 |
| Back light: 26 SK6812 RGBW LEDs | GPIO19, PWM channel 1 |
| Light sensor TSL2591 | I2C |
| Rotary encoder KY-040 | CLK GPIO5, DT GPIO6, SW GPIO13 ([hero-ky040](https://github.com/hesseleo/hero-ky040)) |
| Wi-Fi | `wlan0` client, `wlan1` (USB dongle) access point `HeRoClock` |

Pins and timings: `src/heroclock/config/`.

CAD model of the clock (all parts): [Onshape](https://cad.onshape.com/documents/c447c665e2eaf77071d7a30d/w/fa0f040503a86a0733d8b368/e/b9f23a9df2d17928965fc1f4)

## On the clock

The image installs the package, the command `/usr/bin/heroclock` and the systemd units
`heroclock.service` (started at boot) and `herohotspot.service` (started by the firmware).

```sh
systemctl status heroclock
journalctl -u heroclock -f           # log, live
```

- User settings: `/var/lib/heroclock/saved_user_config.ini`
- Web page and REST API: `http://<clock>:5080/`
- No known Wi-Fi in range: the clock opens the access point `HeRoClock` and is reachable at
  `http://10.42.0.1:5080/`

### Debug logging

`HEROCLOCK_DEBUG=1` enables DEBUG logging, including every web API request (client, method,
path, JSON body, status, duration; Wi-Fi passwords masked):

```sh
mkdir -p /etc/systemd/system/heroclock.service.d
printf '[Service]\nEnvironment=HEROCLOCK_DEBUG=1\n' > /etc/systemd/system/heroclock.service.d/debug.conf
systemctl daemon-reload && systemctl restart heroclock
# off again: remove debug.conf, daemon-reload, restart
```

Or in the foreground with the console menu: `systemctl stop heroclock`, then `heroclock -d`
(`-d` also switches to the Flask development server).

## Finding the clock

The clock announces itself via mDNS / DNS-SD as `_heroclock._tcp` (instance
`HeRoClock-<MAC suffix>`, port 5080), so the app finds it without the DNS of the router.
Details for the app: [docs/discovery.md](docs/discovery.md)

## Development

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
heroclock --sim                  # open http://localhost:5080/sim
python3 -m pytest                # tests, no hardware needed
```

`--sim` simulates everything, `--sim=leds,light,encoder,wifi` only the listed devices. The
page `/sim` shows the front and the back light and has controls for the encoder, the light
sensor and the Wi-Fi. Details: [docs/simulation.md](docs/simulation.md)

On a Raspberry Pi with the clock hardware, `pip install -e ".[hardware]"` adds the hardware
libraries.

### Options

| Option / variable | Meaning |
|---|---|
| `-d`, `--debug` | DEBUG logging, Flask development server |
| `--sim[=DEVICES]`, `HEROCLOCK_SIM`, `/etc/heroclock/hardware.ini` | simulated devices (the first one set decides) |
| `HEROCLOCK_DEBUG=1` | DEBUG logging, keeps waitress |
| `HEROCLOCK_STATE_DIR` | directory for `saved_user_config.ini`. Default: `~/.local/state/heroclock` when simulating, else `$STATE_DIRECTORY` (systemd) or `/var/lib/heroclock` |

### Layout

```
src/heroclock/
  __main__.py       entry point (heroclock command): command line, startup, encoder, autohotspot
  web.py            REST API and web pages (Flask)
  wordclock.py      LEDs, brightness, colours, colour modes, power, user settings
  time_words.py     time -> letter mask of the front
  menu.py           menu on the clock, operated with the encoder
  alarm.py, auto_brightness.py, discovery.py, wifi_screen.py, ...
  config/           LED strips, pins, timings, defaults of the user settings
  hal/              hardware access, real or simulated (hal/sim/: simulation and /sim page)
  templates/        web pages
systemd/            heroclock.service, herohotspot.service
scripts/herohotspot switches between a known Wi-Fi and the access point
tests/  tools/  docs/
```

## REST API

| Method | Path | Body / result |
|---|---|---|
| GET | `/` | web page (client or access point mode) |
| GET | `/getCurConfig` | current settings (JSON) |
| GET | `/getWifiList` | Wi-Fi networks in range |
| POST | `/setSettings` | `setting`, `value` |
| POST | `/setBrightness` | `part`, `value` |
| POST | `/setColor` | `part`, `value` (hue 0–360) |
| POST | `/setColorMode` | `part`, `colorMode` |
| POST | `/setAlarm` | `status`, `part`, `wakeHour`, `wakeMin`, `sleepHour`, `sleepMin` |
| POST | `/addWifi` | `ssid`, `password` |

The old installation on Raspberry Pi OS (hostapd / dnsmasq) is described in the README of the
tag `raspbian-final`.

## License

Copyright (c) 2022-2026 HeRo Developers, Leonhard Hesse

GPL-2.0-or-later, see [LICENSE](LICENSE). Versions up to and including `v0.1.0` were released
under the MIT license.
