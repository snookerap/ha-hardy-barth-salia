"""Constants for the Hardy Barth Salia integration."""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "hardy_barth_salia"

CONF_DEVICE_TYPE = "device_type"
DEVICE_WALLBOX = "wallbox"
DEVICE_ECB1 = "ecb1"
DEVICE_TYPES = [DEVICE_WALLBOX, DEVICE_ECB1]

# The wallbox answers slowly under load, the eCB1 UI itself polls once a second.
SCAN_INTERVAL = {
    DEVICE_WALLBOX: timedelta(seconds=15),
    DEVICE_ECB1: timedelta(seconds=5),
}

REQUEST_TIMEOUT = 8

CONF_ALLOW_CONTROL = "allow_control"
CONTROL_VERIFY_DELAY = 2  # seconds between a write and the read-back
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
