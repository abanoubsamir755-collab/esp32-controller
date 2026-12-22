# config.py - all settings in one place

SSID = "CN-Team34"
PASSWORD = "Lotfy321"       # WPA2 needs 8+ characters

# MAC allow-list: lowercase, colon-separated

ALLOWED_MACS = [
    "ee:51:ef:e9:e2:c0",    
    "78:be:81:e5:b6:6a",    # laptop
    "12:92:49:b2:ff:5b",
]
LED_PIN = 2                 # built-in LED
TOUCH_PIN = 4               # touch pad (GPIO 4)
TOUCH_RATIO = 0.70          # touch = reading below 70% of baseline (a 30% drop)
POLL_MS = 100               # read touch about 10 times per second