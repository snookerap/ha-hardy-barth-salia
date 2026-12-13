"""Minimal read-only client for Hardy Barth (eCharge) Salia wallboxes and eCB1 meters.

Both devices expose an undocumented, unauthenticated local HTTP interface:

* Salia wallbox:  ``GET /api/``      (device info)  and ``GET /api/secc`` (state)
* eCB1 meter:     ``GET /?get=jdata`` (the data the device's own web UI polls)

Reading is the default. The only write path is ``async_wallbox_write`` (``POST /save_mqtt.php``
from firmware 2.3.64, ``PUT /api/`` below), which is only used by the optional control entities that are disabled unless the user
explicitly enables "Allow control" in the integration options.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import aiohttp

from .const import REQUEST_TIMEOUT


class SaliaError(Exception):
    """Raised when a device cannot be reached or answers unexpectedly."""


async def _get_json(
    session: aiohttp.ClientSession, url: str, auth: aiohttp.BasicAuth | None = None
) -> Any:
    try:
        async with session.get(
            url, auth=auth, timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        ) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise SaliaError(str(err)) from err


# Firmware from which writes go to /save_mqtt.php (same threshold as evcc's Salia charger).
SAVE_MQTT_MIN_FIRMWARE = (2, 3, 64)


def parse_version(value: Any) -> tuple[int, ...] | None:
    """"2.5.1" -> (2, 5, 1); tolerates a leading "v" and suffixes ("2.3.64-rc1"). None if unknown."""
    if not isinstance(value, str):
        return None
    parts: list[int] = []
    for piece in value.strip().lstrip("vV").split("."):
        digits = ""
        for char in piece:
            if not char.isdigit():
                break
            digits += char
        if not digits:
            break
        parts.append(int(digits))
        if len(digits) != len(piece):
            break
    return tuple(parts) or None


def uses_save_mqtt(firmware: str | None) -> bool:
    """True for firmware >= 2.3.64 and for unknown firmware (then PUT /api/ is the 404 fallback)."""
    version = parse_version(firmware)
    if version is None:
        return True
    width = max(len(version), len(SAVE_MQTT_MIN_FIRMWARE))
    pad = lambda v: v + (0,) * (width - len(v))  # noqa: E731
    return pad(version) >= pad(SAVE_MQTT_MIN_FIRMWARE)


async def _send_write(
    session: aiohttp.ClientSession,
    method: str,
    url: str,
    payload: dict[str, str],
    auth: aiohttp.BasicAuth | None,
) -> Any:
    request = session.post if method == "POST" else session.put
    async with request(
        url,
        json=payload,
        auth=auth,
        timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
    ) as resp:
        resp.raise_for_status()
        return await resp.json(content_type=None)


async def async_wallbox_write(
    session: aiohttp.ClientSession,
    host: str,
    payload: dict[str, str],
    auth: aiohttp.BasicAuth | None = None,
    firmware: str | None = None,
) -> None:
    """Write topics (values are strings) like evcc does.

    * firmware >= 2.3.64: ``POST /save_mqtt.php`` (2.5.x rejects ``PUT /api/`` with 401, even
      with Basic auth)
    * older firmware: ``PUT /api/``
    * unknown firmware: ``POST /save_mqtt.php``, once falling back to ``PUT /api/`` on 404

    The device answers ``{"result": "ok"}`` even for ignored/unknown topics, so callers must
    read the value back to verify it took effect.
    """
    save_mqtt = uses_save_mqtt(firmware)
    fallback = save_mqtt and parse_version(firmware) is None
    try:
        if save_mqtt:
            try:
                answer = await _send_write(
                    session, "POST", f"http://{host}/save_mqtt.php", payload, auth
                )
            except aiohttp.ClientResponseError as err:
                if not (fallback and err.status == 404):
                    raise
                answer = await _send_write(session, "PUT", f"http://{host}/api/", payload, auth)
        else:
            answer = await _send_write(session, "PUT", f"http://{host}/api/", payload, auth)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise SaliaError(str(err)) from err
    if not isinstance(answer, dict) or answer.get("result") != "ok":
        raise SaliaError(f"device rejected write: {answer}")


async def async_wallbox_device(
    session: aiohttp.ClientSession, host: str, auth: aiohttp.BasicAuth | None = None
) -> dict[str, Any]:
    """Return the ``device`` block (model, serial, firmware) of a wallbox."""
    data = await _get_json(session, f"http://{host}/api/", auth)
    device = data.get("device") if isinstance(data, dict) else None
    if not isinstance(device, dict) or "serial" not in device:
        raise SaliaError("not a Salia wallbox")
    return device


async def async_wallbox_state(
    session: aiohttp.ClientSession, host: str, auth: aiohttp.BasicAuth | None = None
) -> dict[str, Any]:
    return parse_wallbox(await _get_json(session, f"http://{host}/api/secc", auth))


async def async_ecb1_state(
    session: aiohttp.ClientSession, host: str, auth: aiohttp.BasicAuth | None = None
) -> dict[str, Any]:
    return parse_ecb1(await _get_json(session, f"http://{host}/?get=jdata", auth))


def _num(value: Any, scale: float = 1.0) -> float | None:
    """Convert the device's string/number values; None when missing or invalid."""
    try:
        return round(float(value) * scale, 4)
    except (TypeError, ValueError):
        return None


def _flag(value: Any) -> bool | None:
    """"1" -> True, other value -> False, missing field -> None (unknown)."""
    return None if value is None else str(value) == "1"


def _ts(value: Any) -> datetime | None:
    """ISO string or unix seconds -> aware datetime; None when missing/invalid."""
    try:
        if isinstance(value, str) and not value.strip().lstrip("-").isdigit():
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        return datetime.fromtimestamp(float(value), tz=UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _dig(data: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def parse_wallbox(secc: dict[str, Any]) -> dict[str, Any]:
    """Flatten ``/api/secc`` into the values the integration exposes."""
    try:
        port = secc["port0"]
    except (KeyError, TypeError) as err:
        raise SaliaError("unexpected /api/secc payload") from err
    salia = port.get("salia", {})
    ci = port.get("ci", {})
    meter = port.get("metering") or {}
    return {
        # What the box sees on the mains meter (eCB1). Negative = grid import.
        "mains_power": _num(salia.get("mains")),
        "mains_l1_current": _num(salia.get("mains_l1_current")),
        "mains_l2_current": _num(salia.get("mains_l2_current")),
        "mains_l3_current": _num(salia.get("mains_l3_current")),
        "mains_l1_power": _num(salia.get("mains_l1_power")),
        "mains_l2_power": _num(salia.get("mains_l2_power")),
        "mains_l3_power": _num(salia.get("mains_l3_power")),
        # Current limits (A). intctrl = box internal, extctrl = external (e.g. evcc).
        "internal_limit": _num(salia.get("intctrl_limit")),
        "external_limit": _num(salia.get("extctrl_limit")),
        "grid_current_limit": _num(_dig(ci, "evse", "basic", "grid_current_limit", "actual")),
        "physical_current_limit": _num(_dig(ci, "evse", "basic", "physical_current_limit")),
        "offered_current": _num(_dig(ci, "evse", "basic", "current", "offered")),
        "charge_mode": salia.get("chargemode"),
        "cp_state": _dig(ci, "charge", "cp", "status"),
        "plug_state": _dig(ci, "charge", "plug", "status"),
        "contactor_state": _dig(ci, "charge", "contactor", "status"),
        "charging": port.get("charging") == "1",
        "vehicle_connected": port.get("ev_present") == "1",
        "phases": _num(_dig(ci, "evse", "basic", "phase_count")),
        "heartbeat": salia.get("heartbeat"),
        "uptime": salia.get("uptime"),
        # Wh -> kWh, 1/100 V -> V (values verified against the device's own display).
        "energy_import": _num(_dig(meter, "energy", "active_import", "actual"), 0.001),
        "voltage_l1": _num(_dig(meter, "voltage", "ac", "l1", "actual"), 0.01),
        "voltage_l2": _num(_dig(meter, "voltage", "ac", "l2", "actual"), 0.01),
        "voltage_l3": _num(_dig(meter, "voltage", "ac", "l3", "actual"), 0.01),
        # Charging meter (Eastron SDM72D): what the car actually draws.
        # Power is reported in 1/10 W (verified: 106726 raw = 10.67 kW at 3 x 16 A), current in mA.
        "charge_power": _num(_dig(meter, "power", "active_total", "actual"), 0.1),
        "charge_power_l1": _num(_dig(meter, "power", "active", "ac", "l1", "actual"), 0.1),
        "charge_power_l2": _num(_dig(meter, "power", "active", "ac", "l2", "actual"), 0.1),
        "charge_power_l3": _num(_dig(meter, "power", "active", "ac", "l3", "actual"), 0.1),
        "charge_current_l1": _num(_dig(meter, "current", "ac", "l1", "actual"), 0.001),
        "charge_current_l2": _num(_dig(meter, "current", "ac", "l2", "actual"), 0.001),
        "charge_current_l3": _num(_dig(meter, "current", "ac", "l3", "actual"), 0.001),
        "power_factor": _num(_dig(meter, "power_factor", "ac", "actual"), 0.001),
        "frequency": _num(_dig(meter, "mains_frequency", "actual"), 0.001),
        "energy_export": _num(_dig(meter, "energy", "active_export", "actual"), 0.001),
        "energy_total": _num(_dig(meter, "energy", "active_total", "actual"), 0.001),
        # Box health (thermal values are milli-degrees Celsius).
        "temperature": _num(salia.get("thermal"), 0.001),
        "temperature_min": _num(salia.get("thermalmin"), 0.001),
        "temperature_max": _num(salia.get("thermalmax"), 0.001),
        "cpu_load": _num(salia.get("load")),
        "rcd_state": _num(_dig(port, "rcd", "state", "actual")),
        "rcd_test_time": _ts(_dig(port, "rcd", "test", "timestamp")),
        "emergency_shutdown": _flag(port.get("emergency_shutdown")),
        "plug_locked": _dig(ci, "charge", "plug", "status") == "locked",
        "pause_charging": _flag(salia.get("pausecharging")),
        "phase_switching_status": _dig(salia, "phase_switching", "status"),
        "phases_actual": _num(_dig(salia, "phase_switching", "actual")),
        "lm_status": _dig(salia, "LM", "internal", "status"),
        "firmware_state": salia.get("firmwarestate"),
        "modbus_status": _dig(salia, "modbus", "status"),
        "status_text": salia.get("status"),
        "auth_mode": salia.get("authmode"),
    }


def parse_ecb1(jdata: dict[str, Any]) -> dict[str, Any]:
    """Flatten the eCB1 ``?get=jdata`` payload. Power sign as reported (negative = import)."""
    if not isinstance(jdata, dict) or "lgwb" not in jdata:
        raise SaliaError("not an eCB1 payload")
    return {
        "power": _num(jdata.get("lgwb")),
        "power_l1": _num(jdata.get("l1wb")),
        "power_l2": _num(jdata.get("l2wb")),
        "power_l3": _num(jdata.get("l3wb")),
        "current_l1": _num(jdata.get("l1am")),
        "current_l2": _num(jdata.get("l2am")),
        "current_l3": _num(jdata.get("l3am")),
        "energy": _num(jdata.get("lgwbc")),
        "max_current": _num(jdata.get("maxampsupply")),
        "last_update": _ts(jdata.get("tstmp_energy")),
        "device_time": _ts(jdata.get("time")),
        "set_current": _num(jdata.get("manamp")),
        "scale_current": _num(jdata.get("maxampscale")),
        "pv_mode": _num(jdata.get("pvmode")),
        "ecb_type": _num(jdata.get("ecbtype")),
        "load_average": _num(jdata.get("loadavg")),
        "memory_free": _num(jdata.get("memfree")),
        "disk_free": _num(jdata.get("diskfree")),
        "name": jdata.get("socket0_name"),
    }
