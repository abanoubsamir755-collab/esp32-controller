# access.py - MAC lookup and allow-list check

import network
import config

_ap = network.WLAN(network.AP_IF)


def _mac_str(b):
    """bytes -> '9c:da:a8:78:87:23'"""
    return ":".join("%02x" % x for x in b)


def clients():
    """Return a list of dicts: mac, ip, allowed, for every connected device."""
    result = []
    for mac, ip in _ap.status("stations"):
        m = _mac_str(mac)
        result.append({"mac": m, "ip": ip,
                       "allowed": m in config.ALLOWED_MACS})
    return result


def find_mac(ip):
    """Look up the MAC for a client IP. Returns None if not found.
    The caller MUST refuse the request when the result is None."""
    for c in clients():
        if c["ip"] == ip:
            return c["mac"]
    return None


def is_allowed(mac):
    return mac is not None and mac in config.ALLOWED_MACS