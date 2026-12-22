# main.py - runs automatically at boot: Wi-Fi access point, then the server

import network
import time
import config
import hardware

ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid=config.SSID, password=config.PASSWORD,
          authmode=network.AUTH_WPA2_PSK)
while not ap.active():
    time.sleep(0.1)
print("AP running:", config.SSID, ap.ifconfig())

print("Calibrating touch... do NOT touch the pin")
print("baseline:", hardware.calibrate())

import http_server
http_server.run()