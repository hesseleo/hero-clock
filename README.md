# WordClock_Test

## Vorbereitungen
### Raspberry
```
sudo apt-get update
sudo apt-get upgrade
```
### Zusammenfassung Installation aller Bibliotheken
```
sudo apt-get install git && sudo apt-get install build-essential python3-dev python3-pip unzip wget scons swig && wget https://github.com/jgarff/rpi_ws281x/archive/master.zip && unzip master.zip && cd rpi_ws281x-master && sudo scons && sudo pip install rpi_ws281x && sudo pip install flask && sudo apt-get install python3-numpy && sudo pip3 install adafruit-circuitpython-tsl2591 && sudo pip install git+https://github.com/LeoH1310/HeRo_KY-040.git && sudo apt-get install hostapd && sudo apt-get install dnsmasq && sudo systemctl unmask hostapd && sudo systemctl disable hostapd && sudo systemctl disable dnsmasq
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
```
### Bibliothek für n-Dimensinale Arrays
```
sudo apt-get install python3-numpy
```
### Bibliothek für Helligkeitssensor
```
sudo pip3 install adafruit-circuitpython-tsl2591
```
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
8. Service file erstellen
```
sudo nano /etc/systemd/system/autohotspot.service
```
9. Service konfigurieren
```
[Unit]
Description=Automatically generates an internet Hotspot when a valid ssid is not in range
After=multi-user.target
[Service]
Type=simple
RemainAfterExit=yes
ExecStart=/home/hero/autohotspot
[Install]
WantedBy=multi-user.target
```
10. Service aktivieren
```
sudo systemctl enable autohotspot.service
```
11. Testing
Service starten und output lesen
```
sudo systemctl start autohotspot.service; sudo systemctl status autohotspot.service
```
