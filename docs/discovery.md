# Finding the clock in the network

The clock announces itself via **mDNS / DNS-SD** (Zeroconf, RFC 6762/6763). The app finds it
without depending on the DNS of the router (`heroclock`, `heroclock.hero.home`, ...).

Implemented in `discovery.py` (python-zeroconf), started together with the web server.

## What the clock announces

| | Value | Example |
|---|---|---|
| Service type | `_heroclock._tcp` (domain `local.`) | |
| Instance name | `HeRoClock-` + last 4 hex digits of the `wlan0` MAC, upper case | `HeRoClock-3F2A` |
| Host name | `heroclock-` + same 4 digits, lower case, `.local` | `heroclock-3f2a.local` |
| Port | port of the REST API | `5080` |
| Addresses | IPv4 addresses of the clock | `192.168.1.20` |

TXT record:

| Key | Meaning |
|---|---|
| `api` | version of the REST API, currently `1`. Changes only on incompatible API changes. |
| `id` | MAC address of `wlan0`, 12 lower case hex digits. Stable ID of the clock: use it to recognise a clock again after its IP or name changed. |
| `sim` | `1` if the firmware runs (partly) simulated, e.g. on a development machine (`python3 main.py --sim`) or a bare Raspberry Pi; `0` on a real clock. |

If two devices claim the same instance name (two clocks with the same MAC suffix), the second
one gets a number appended (`HeRoClock-3F2A (2)`). Identify clocks by `id`, not by name.

The announcement is renewed when the addresses of the clock change (DHCP, switch between
Wi-Fi client and access point). Without network the clock announces nothing.

## What the app needs to do (Android)

1. **Discover** with `NsdManager.discoverServices("_heroclock._tcp", NsdManager.PROTOCOL_DNS_SD, listener)`.
   Every clock in the network shows up in `onServiceFound`, clocks that disappear in `onServiceLost`.
   Stop discovery (`stopServiceDiscovery`) when the app does not need it, it costs battery.
2. **Resolve** every found service to address, port and TXT record:
   - API 34+: `registerServiceInfoCallback` (gives all addresses, keeps them up to date)
   - below API 34: `resolveService`. Only **one** resolve may run at a time on many Android
     versions (`FAILURE_ALREADY_ACTIVE`), so resolve found services one after another.
3. **Connect** to `http://<address>:<port>/` (the REST API, unchanged). Use the port from the
   service, do not hard-code it. Prefer an IPv4 address in the subnet of the phone; if the
   clock reports more than one address, try them in turn.
4. **Remember** the selected clock by its `id` (TXT). On the next start discover again and
   connect to the clock with that `id`; its IP may have changed.
5. **Several clocks**: show a list (instance name, maybe the `sim` flag for developers) and let
   the user choose.
6. Check `api`: if it is higher than the app knows, ask the user to update the app.

No extra permission is needed for `NsdManager` besides `INTERNET` (and
`ACCESS_NETWORK_STATE` if the app watches the Wi-Fi connection). The REST API is plain HTTP, so
cleartext traffic must stay allowed for the local network (`network_security_config`).

Android 12+ can also resolve `heroclock-3f2a.local` directly (`InetAddress`), but the app
supports Android 10 (minSdk 29), so service discovery is the way to go.

## Fallbacks

- **Access point mode** (no known Wi-Fi): the phone is connected to the Wi-Fi `HeRoClock` and
  the clock is always at `10.42.0.1:5080`. Discovery works there as well, but the app can use
  the fixed address directly when the phone is in that Wi-Fi.
- **Manual address**: networks that block multicast (guest networks with client isolation,
  some business Wi-Fi) prevent discovery. The app should offer to enter an IP address (port
  5080 by default).

## Testing without a clock

Run the simulation on a development machine in the same Wi-Fi as the phone:

```sh
pip install -r requirements-sim.txt
python3 main.py --sim
```

It announces itself like a real clock (with `sim=1`). On macOS check the announcement with:

```sh
dns-sd -B _heroclock._tcp                          # browse
dns-sd -L HeRoClock-XXXX _heroclock._tcp           # resolve: host, port, TXT
```

On Linux: `avahi-browse -rt _heroclock._tcp`.
