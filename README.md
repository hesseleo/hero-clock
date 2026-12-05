# WordClock_Test

## Finding the clock
The clock announces itself via mDNS / DNS-SD as `_heroclock._tcp` (instance `HeRoClock-<MAC suffix>`,
port 5080), so the app finds it without the DNS of the router. Details for the app:
[docs/discovery.md](docs/discovery.md)

## Simulation mode
The firmware can run without the clock hardware, on a bare Raspberry Pi or directly on a
development machine. Simulated devices are shown and controlled on the web page `/sim`.

    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements-sim.txt
    python3 main.py --sim     # open http://localhost:5080/sim

- `--sim` simulates everything, `--sim=leds,light,encoder,wifi` only the listed devices
  (also via `HEROCLOCK_SIM` or `/etc/heroclock/hardware.ini`)
- `HEROCLOCK_STATE_DIR`: where `saved_user_config.ini` is kept; when simulating the default
  is `~/.local/state/heroclock`, so the repository stays unchanged

Tests (no hardware needed): `pip install pytest && python3 -m pytest`

Details: [docs/simulation.md](docs/simulation.md)

## Debug logging
`-d` enables DEBUG logging and runs the Flask development server instead of waitress.
`HEROCLOCK_DEBUG=1` only enables DEBUG logging, so it suits the systemd service. At DEBUG level
every web API request is logged (client, method, path, JSON body, status, duration; Wi-Fi
passwords masked, `/sim/state` left out). On the clock:

    mkdir -p /etc/systemd/system/heroclock.service.d
    printf '[Service]\nEnvironment=HEROCLOCK_DEBUG=1\n' > /etc/systemd/system/heroclock.service.d/debug.conf
    systemctl daemon-reload && systemctl restart heroclock
    journalctl -u heroclock -f
    # off again: rm .../debug.conf, daemon-reload, restart

## Start HeRoClock on system boot
Service is automatically installd on first use
## Vorbereitungen
### Raspberry
```
sudo apt-get update
sudo apt-get upgrade
```
### Zusammenfassung Installation aller Bibliotheken
```
sudo apt-get install git && sudo apt-get install build-essential python3-dev python3-pip unzip wget scons swig && wget https://github.com/jgarff/rpi_ws281x/archive/master.zip && unzip master.zip && cd rpi_ws281x-master && sudo scons && sudo pip install rpi_ws281x && sudo pip install flask && sudo apt-get install python3-numpy && sudo pip install datetime && sudo pip3 install adafruit-circuitpython-tsl2591 && sudo pip install git+https://github.com/hesseleo/hero-ky040.git && sudo apt-get install hostapd && sudo apt-get install dnsmasq && sudo systemctl unmask hostapd && sudo systemctl disable hostapd && sudo systemctl disable dnsmasq
```
### Installation git
```
sudo apt-get install git
```
### Bibliothek für Ansteuerung der LEDs
#### Installation notwendiger Packages
```
sudo apt-get install build-essential python3-dev python3-pip unzip wget scons swig
```
#### Download und Erstellung der ws281 Bibliothek
```
wget https://github.com/jgarff/rpi_ws281x/archive/master.zip && unzip master.zip && cd rpi_ws281x-master && sudo scons && sudo pip install rpi_ws281x
```
### Bibliothek für Webserver
```
sudo pip install flask
sudo pip install waitress
```
### Bibliothek für n-Dimensinale Arrays
```
sudo apt-get install python3-numpy
```
### Bibliothek für Helligkeitssensor
```
sudo pip3 install adafruit-circuitpython-tsl2591
```
Enable I2C using raspi-config
## Programstart (WIP)
```
sudo python3 main.py 
```
## Wifi Ap <-> Wifi Client
1. Installation hostapd
```
sudo apt-get install hostapd
```
2. Installation dnsmasq
```
sudo apt-get install dnsmasq
```
3. Unmask hotapd and disable autostart
```
sudo systemctl unmask hostapd
sudo systemctl disable hostapd
sudo systemctl disable dnsmasq
```
4. Hotspot Konfiguration erstellen
```
sudo nano /etc/hostapd/hostapd.conf
```
```
#2.4GHz setup wifi 80211 b,g,n
interface=wlan0
driver=nl80211
ssid=HeRoClock
hw_mode=g
channel=8
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid=0

#80211n - WiFi country code
country_code=DE
ieee80211n=1
ieee80211d=1
```
5. Set hostapd default config file
```
sudo nano /etc/default/hostapd
```
Change:
#DAEMON_CONF=""
to
DAEMON_CONF="/etc/hostapd/hostapd.conf"

6. DNSmasq Konfiguration
```
sudo nano /etc/dnsmasq.conf
```
Am Ende hinzufügen:
```
#AutoHotspot Config
#stop DNSmasq from using resolv.conf
no-resolv
#Interface to use
interface=wlan0
bind-interfaces
dhcp-range=10.0.0.50,10.0.0.150,12h
```
7. Raspberry network config prüfen.
Datei darf nur source-directory /etc/network/interfaces.d enthalten
```
sudo nano /etc/network/interfaces
```

## License

Copyright (c) 2022-2026 HeRo Developers, Leonhard Hesse

GPL-2.0-or-later, see [LICENSE](LICENSE). Versions up to and including `v0.1.0` were released under the MIT license.
