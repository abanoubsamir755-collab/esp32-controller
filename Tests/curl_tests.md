# Test commands

Run from a laptop joined to the ESP32 network. The laptop's MAC must be in `ALLOWED_MACS`.
On Windows use **Command Prompt** (not PowerShell) and escape the quotes as shown.

## Windows Command Prompt

```
curl -i http://192.168.4.1/api/status
curl -i -X POST -H "Content-Type: application/json" -d "{\"state\":\"on\"}" http://192.168.4.1/api/led
curl -i -X POST -H "Content-Type: application/json" -d "{\"state\":\"off\"}" http://192.168.4.1/api/led
curl -i -X POST -H "Content-Type: application/json" -d "hello" http://192.168.4.1/api/led
curl -i -X POST -H "Content-Type: application/json" -d "{\"state\":\"blue\"}" http://192.168.4.1/api/led
curl -i http://192.168.4.1/nothing-here
curl -i -X DELETE http://192.168.4.1/api/status
curl -i http://192.168.4.1/api/clients
```

## Linux / macOS

```
curl -i -X POST -H "Content-Type: application/json" -d '{"state":"on"}' http://192.168.4.1/api/led
curl -i -X POST -H "Content-Type: application/json" -d 'hello' http://192.168.4.1/api/led
```

## Disconnect test (real nc, Linux/macOS or Windows with nc installed)

```
nc 192.168.4.1 80
GET /          <- type this, then press Ctrl+C before finishing the request
```
Afterwards `curl -i http://192.168.4.1/api/status` must still answer 200.

## Expected results

| Command | Expected status | Result so far |
|---|---|---|
| GET /api/status (allowed device) | 200 `{"led":..,"touches":..}` | passed |
| POST /api/led `on` / `off` | 200 `{"led":"on"}` / `{"led":"off"}` | passed |
| POST /api/led body `hello` | 400 | passed |
| POST /api/led `{"state":"blue"}` | 400 | not run yet |
| GET /nothing-here | 404 | passed |
| DELETE /api/status | 404 | not run yet |
| GET /api/clients | 200, list with mac, ip, allowed | passed |
| GET /api/status from a device not on the allow-list | 403 | passed |
| GET / from a device not on the allow-list | 403 page with MAC | passed (phone) |
| half request then disconnect (Python script) | server keeps running | passed |
| real `nc` test | server keeps running | not run yet |

## Manual tests

- Two phones and one laptop on the dashboard: a change on one shows on the others (passed with three devices).
- Touch the pin 5 times with the dashboard open: the counter shows +5 (touch counting tested over serial; repeat on the dashboard before the demo).
- Add the TA's MAC to `config.py`, press EN, reload: dashboard appears (procedure written, to be rehearsed).
