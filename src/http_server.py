# http_server.py - TCP server on port 80, HTTP parser, router, MAC access control

import socket
import json
import config
import access
import hardware

REASONS = {200: "OK", 400: "Bad Request", 403: "Forbidden", 404: "Not Found"}

# Dashboard files stored on the ESP32 in the www folder
STATIC = {
    "/touchdelay.html": ("www/touchdelay.html", "text/html"),
    "/latency.html": ("www/latency.html", "text/html"),
    "/": ("www/index.html", "text/html"),
    "/style.css": ("www/style.css", "text/css"),
    "/app.js": ("www/app.js", "application/javascript"),
}


def _send(cl, code, ctype, body):
    """Build and send one HTTP response."""
    if isinstance(body, str):
        body = body.encode()
    head = ("HTTP/1.1 %d %s\r\nContent-Type: %s\r\n"
            "Content-Length: %d\r\nCache-Control: no-store\r\n"
            "Connection: close\r\n\r\n") % (code, REASONS[code], ctype, len(body))
    cl.send(head.encode() + body)


def _send_json(cl, code, obj):
    _send(cl, code, "application/json", json.dumps(obj))


def _send_file(cl, name, ctype):
    """Send a file stored on the board, in small pieces."""
    with open(name, "rb") as f:
        size = f.seek(0, 2)
        f.seek(0)
        head = ("HTTP/1.1 200 OK\r\nContent-Type: %s; charset=utf-8\r\n"
                "Content-Length: %d\r\nCache-Control: no-store\r\n"
                "Connection: close\r\n\r\n") % (ctype, size)
        cl.send(head.encode())
        while True:
            chunk = f.read(512)
            if not chunk:
                break
            cl.send(chunk)


def _read_request(cl):
    """Read one request. Returns (method, path, body) or None if the
    client sent nothing usable (incomplete request / disconnected)."""
    data = b""
    while b"\r\n\r\n" not in data:       # read until the headers end
        chunk = cl.recv(512)
        if not chunk:
            return None                  # client closed early
        data += chunk
        if len(data) > 4096:
            return None                  # too big, give up
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    parts = lines[0].split(" ")
    if len(parts) < 2:
        return None
    method, path = parts[0], parts[1].split("?")[0]
    length = 0                           # read the body if Content-Length says so
    for ln in lines[1:]:
        if ln.lower().startswith("content-length:"):
            length = int(ln.split(":")[1].strip())
    while len(body) < length:
        chunk = cl.recv(512)
        if not chunk:
            return None
        body += chunk
    return method, path, body


def _handle(cl, ip):
    req = _read_request(cl)
    if req is None:
        print("INCOMPLETE", ip)
        return
    method, path, body = req
    mac = access.find_mac(ip)

    # ---- access control: runs BEFORE anything else (pages AND API) ----
    if not access.is_allowed(mac):       # also refuses when mac is None
        if path.startswith("/api/"):
            _send_json(cl, 403, {"error": "forbidden", "mac": mac})
        else:
            _send(cl, 403, "text/html",
                  "<h1>403 Forbidden</h1><p>Your MAC address: <b>%s</b></p>"
                  "<p>Give this to the team to be registered.</p>" % mac)
        print("DENY", ip, mac, path, 403)
        return

    # ---- routing ----
    code = 200
    if method == "GET" and path in STATIC:
        name, ctype = STATIC[path]
        _send_file(cl, name, ctype)
    elif method == "GET" and path == "/api/status":
        _send_json(cl, 200, {"led": hardware.led_state(),
                             "touches": hardware.count()})
    elif method == "GET" and path == "/api/clients":
        _send_json(cl, 200, access.clients())
    elif method == "GET" and path == "/api/timing":
        _send_json(cl, 200, {"touches": hardware.count(),
                             "age_ms": hardware.touch_age_ms()})
    elif method == "POST" and path == "/api/led":
        try:
            state = json.loads(body)["state"]
        except Exception:                # not JSON, or no "state" key
            state = None
        if state in ("on", "off"):
            hardware.led_set(state == "on")
            _send_json(cl, 200, {"led": hardware.led_state()})
        else:
            code = 400
            _send_json(cl, 400, {"error": "bad request"})
    else:
        code = 404
        _send_json(cl, 404, {"error": "not found"})
    print("ALLOW", ip, mac, path, code)


def run():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 80))
    srv.listen(5)
    srv.settimeout(0.05)                 # accept() waits max 50 ms so the
    print("Server listening on port 80")  # loop keeps polling the touch pin
    while True:
        hardware.poll()                  # touch pin, about 10x per second
        try:
            cl, addr = srv.accept()
        except OSError:
            continue                     # no client right now
        try:
            cl.settimeout(2)             # a stalled client cannot freeze us
            _handle(cl, addr[0])
        except Exception as e:           # disconnect, bad data, timeout...
            print("client error:", e, addr[0])   # never stops the server
        finally:
            try:
                cl.close()
            except Exception:
                pass