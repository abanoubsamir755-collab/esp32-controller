# ESP32 Wi-Fi Controller (CSEN B403 – Introduction to Communication Networks)

An ESP32 running MicroPython that creates its own WPA2 Wi-Fi network, serves a mobile dashboard over a hand-written TCP/HTTP server, switches its built-in LED, counts touches on a touch pin, and only lets registered devices (by MAC address) in.

**Wi-Fi network (SSID):** `CN-Team34`

**Team members:**
- MOSTAFA HISHAM, 22002512
- ABANOUB SAMIR, 22002447

## 1. Hardware and software

| Item | Details |
|---|---|
| Board | ESP32-D0WD-V3 (classic ESP32, CP2102 USB chip) |
| LED | Built-in LED on GPIO 2 |
| Touch pad | GPIO 4. We touch the bare pin (no jumper wire used) |
| Firmware | MicroPython v1.29.0 (2026-08-24), `ESP32_GENERIC` |
| Tools | Thonny, curl, a browser on phones and laptop |

MicroPython 1.29.0+ is required: older versions cannot tell the server which MAC address belongs to which client (`WLAN.status("stations")` returns MAC and IP).

## 2. Setup steps

1. Install the CP210x USB driver (Windows) so the board shows up as a COM port.
2. Flash MicroPython 1.29.0 or newer with Thonny (*Run → Configure interpreter → Install or update MicroPython*). If it says "Wrong boot mode", hold the **BOOT** button while it connects.
3. Check the version in the Shell: `import os; print(os.uname())`.
4. Copy everything from `src/` to the board (keep the `www/` folder). Before that, edit `src/config.py`:
   - `SSID` = `CN-Team34`
   - `PASSWORD` = a WPA2 password of at least 8 characters (the repository only contains a placeholder)
   - `ALLOWED_MACS` = MAC addresses of your phones and laptop
5. Press **EN**. The serial console should print `AP running`, the baseline touch value, and `Server listening on port 80`.
6. On the phone, join the network and open `http://192.168.4.1/`.
7. **Phone setting:** switch off MAC randomisation for this network (iPhone: *Private Wi-Fi Address* Off or Fixed; Android: *Use device MAC*). Otherwise the phone's MAC changes and the server locks it out. Turn mobile data off so the phone stays on the ESP32 network.

## 3. Repository layout

```
├── README.md
├── .gitignore
├── src/                 # files uploaded to the ESP32
│   ├── main.py          # boot: start access point, calibrate, start server
│   ├── config.py        # SSID, password, allow-list, pins, thresholds
│   ├── hardware.py      # LED control, touch sensing and counting
│   ├── access.py        # MAC lookup and allow-list check
│   ├── http_server.py   # TCP server, HTTP parser, router, status codes
│   └── www/             # dashboard stored on the ESP32
│       ├── index.html
│       ├── style.css
│       ├── app.js
│       ├── latency.html      # measurement page (latency)
│       └── touchdelay.html   # measurement page (touch delay)
├── tests/curl_tests.md
└── measurements/
    ├── latency.csv
    └── touch_delay.csv
```

## 4. System architecture

```
 iPhone / phone 2 / laptop                      ESP32
 ┌────────────────────┐   Wi-Fi (WPA2)   ┌───────────────────────────────┐
 │ browser (HTML/CSS/ │ ───────────────▶ │ AP 192.168.4.1  + DHCP server │
 │ JavaScript, polls  │   TCP port 80    │ TCP server (socket)           │
 │ the JSON API)      │ ◀─────────────── │ MAC check ─▶ router ─▶ LED /  │
 └────────────────────┘   HTTP + JSON    │ touch counter / client list   │
                                          └───────────────────────────────┘
```

One main loop does everything: it reads the touch pin about every 100 ms, waits up to 50 ms for a new TCP connection, handles that request completely, closes the connection, and repeats.

## 5. Design decisions, layer by layer

### Wi-Fi and WPA2 (link layer)
The ESP32 runs in access-point mode (`network.AP_IF`) with `AUTH_WPA2_PSK`, so it needs no university Wi-Fi or internet. WPA2 encrypts the radio traffic with a key derived from the password and rejects people who do not know it. We chose WPA2 because the project requires it and because open Wi-Fi would let anyone read the traffic.

### IP and DHCP (network layer)
The AP has the fixed address `192.168.4.1`, netmask `255.255.255.0`. The ESP32's built-in DHCP server hands out `192.168.4.x` addresses to the clients. Leases are not fixed: the same device can get a different IP after reconnecting (we observed this), so the server never stores IPs. It looks up the MAC from the current IP on every request.

### TCP and the server loop (transport layer)
We wrote the server directly on MicroPython's `socket` module: create a TCP socket, `bind` to port 80, `listen`, then `accept` in a loop.
- `accept()` has a 50 ms timeout, so the loop keeps polling the touch pin between requests.
- Each client socket has a 2 s timeout, so a silent or stalled client cannot freeze the server.
- The request handling is wrapped in `try/except/finally`. A client that disconnects mid-request raises an exception that is printed and ignored, and the socket is always closed.
- Requests are handled one at a time. Several devices are served "at the same time" because each request is short (tens of milliseconds) and the browsers reconnect for every request (`Connection: close`).

### HTTP and the JSON API (application layer)
The parser reads until the blank line that ends the headers, then reads `Content-Length` bytes of body. Responses always carry a status line, `Content-Type`, `Content-Length` and `Connection: close`.

| Request | Reply |
|---|---|
| `GET /` | dashboard (HTML), also `/style.css` and `/app.js` |
| `GET /api/status` | 200, `{"led": "on"\|"off", "touches": N}` |
| `POST /api/led` with `{"state":"on"}` or `{"state":"off"}` | 200, `{"led": "on"\|"off"}` |
| `GET /api/clients` | 200, list of `{"mac", "ip", "allowed"}` |
| `GET /api/timing` (extra) | 200, `{"touches", "age_ms"}` used by the touch-delay test |
| any other path or method | 404 |
| body is not JSON or the state is unknown | 400 |
| device not allowed or MAC unknown | 403 |

JSON was chosen because it is easy to produce and parse on both the ESP32 (`json` module) and in the browser (`fetch().json()`), and it works with curl.

### Real-time updates
The dashboard polls `/api/status` every 500 ms and `/api/clients` every 2 s. Every connected device polls the same state, so a change on one device appears on the others within about one polling interval. We chose polling because it needs no extra protocol and survives dropped connections.

### LED and touch sensing
- At start-up the ESP32 averages 20 readings with nobody touching the pin to get a baseline (about 800–820 on our board).
- Every 100 ms the pin is read. A touch is counted when the reading falls below 70 % of the baseline (a 30 % drop, as the project specification suggests). It cannot count again until the reading rises above 85 % of the baseline, so one long touch is counted once.
- A failed read (`ValueError: Touch pad error`) is skipped. Before this fix, one failed read crashed the whole server.

## 6. MAC-based access control

**How it works.** For every request the server takes the client's IP from the TCP connection, then searches `ap.status("stations")` for the MAC address that has that IP. The check runs before routing, so it protects pages and API alike:
- MAC in `ALLOWED_MACS` → request is processed.
- MAC not in the list → `403 Forbidden`. For pages, the 403 page shows the device's own MAC so it can be registered. For the API, the JSON body has the MAC.
- MAC could not be found (`None`) → also `403`.

Every request prints one line on the serial console: `ALLOW|DENY, IP, MAC, path, status`.

**Registering a new device (e.g. the TA's phone).** The device opens the dashboard and gets the 403 page with its MAC. Add that MAC (lowercase, colon-separated) to `ALLOWED_MACS` in `config.py` on the board and press **EN**. The touch counter restarts from 0 after the reboot.

**Limitations**
1. **MACs can be spoofed.** MAC addresses are sent unencrypted in the Wi-Fi frames of the client, and anyone can set their device to use a registered MAC. A MAC is an identifier, not a proof of identity, so this is weak authentication.
2. **MAC randomisation.** Phones hide their real MAC by default and may use a different one per network or over time. A phone that changes MAC is locked out until its new address is registered.
3. **Everyone shares one WPA2 password.** Access control by MAC only runs after a device has already joined the network; it does not stop a device from joining or from using the radio.
4. **The list is static.** Changing it means editing `config.py` and rebooting (about 10 s, and the touch counter resets).
5. **IP-to-MAC lookup can fail.** The lookup depends on the ESP32's station list. In testing, one phone with an old connection showed `None` and was (correctly) refused until it forgot the network and rejoined.
6. **No HTTPS.** HTTP traffic is protected only by WPA2 on the radio link.

## 7. Performance evaluation

All numbers below are real measurements from our board. Raw values are in `measurements/`.

### Latency (round trip of `GET /api/status` from a phone)
Method: `performance.now()` before and after `fetch()` in `www/latency.html`, 10 requests 1 s apart, one phone connected, no other device on the dashboard.

| Position | Measurements | Average | Min | Max |
|---|---|---|---|---|
| 1 m | 10 | **47.5 ms** | 40 ms | 54 ms |
| about 5 m (far end of the room, estimated) | 10 | **48.1 ms** | 44 ms | 51 ms |

Comparison: the two averages differ by about 0.6 ms, so we saw no effect of distance in this room. Only 5 m was tested, so we cannot say anything about longer distances.

Note: a first 1 m run contained a single 108 ms reading (average 53.5 ms, 47.4 ms without it). It did not appear again, so we repeated the run and report the repeat. The first run is kept in `measurements/latency.csv`.

### Touch delay
**Method used:** the ESP32 records when it detected the touch. After the count changes, the phone asks `/api/timing` and computes `delay = age_ms + round_trip / 2`. This measures **ESP32 detection until the phone receives the count**. It does **not** include the time from the finger touching the pin to the ESP32 detecting it, which is at most one 100 ms polling interval by design (not measured). The project specification suggests filming the pin and the phone; we also recorded a 240 fps video as supporting material.

10 measurements (ms): 217, 330, 522, 510, 425, 227, 326, 128, 118, 521

| Measurements | Average | Min | Max |
|---|---|---|---|
| 10 | **332.4 ms** | 118 ms | 522 ms |

Comparison with the polling intervals: the ESP32 reads the pin every 100 ms and the dashboard asks for the count every 500 ms. A new touch waits between about 0 and 500 ms for the next request, which matches the spread of our values (118–522 ms). The largest value is well below the 2 s limit. Polling dominates the delay; polling faster would reduce it but load the ESP32 more.

## 8. Testing status

See `tests/curl_tests.md` for all commands.

| Feature | Status |
|---|---|
| WPA2 AP, DHCP, MAC and IP lookup | tested on hardware |
| 200, 400, 403 (page and API), 404 | tested on hardware |
| LED on/off from dashboard and curl | tested on hardware |
| Touch counting (5 touches gave 5) | tested on hardware |
| Two phones and one laptop at once, real-time sync | tested on hardware |
| Client disconnect mid-request | tested with a Python socket script; real `nc` still to be tested |
| Filmed touch-to-screen delay | video recorded, not evaluated |

## 9. Known issues

- The Thonny shell often resets the board when commands are typed; we upload files and run scripts instead.
- The server handles one request at a time.

## 10. Use of LLMs

An LLM was used as a coding and documentation assistant. Every file was run on the board and tested by the team, and all members must be able to explain the code.
