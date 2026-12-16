"""Parser tests against sanitised responses captured from real devices.

Run from the repository root:  python -m pytest tests
(the parser module only needs aiohttp, not Home Assistant).
"""
import importlib.util
import json
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "hardy_barth_salia"
FIX = pathlib.Path(__file__).parent / "fixtures"

# Load api.py/const.py without importing the package __init__ (which needs Home Assistant).
pkg = types.ModuleType("hbs")
pkg.__path__ = [str(ROOT)]
sys.modules["hbs"] = pkg
for name in ("const", "api"):
    spec = importlib.util.spec_from_file_location(f"hbs.{name}", ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"hbs.{name}"] = mod
    spec.loader.exec_module(mod)
api = sys.modules["hbs.api"]


def load(name):
    return json.loads((FIX / name).read_text())


def test_wallbox():
    d = api.parse_wallbox(load("wallbox_secc.json"))
    assert d["mains_l1_current"] == 5.966
    assert d["mains_power"] == -1666.9
    assert d["internal_limit"] == 16
    assert d["external_limit"] == 0
    assert d["cp_state"] == "B"
    assert d["charging"] is False
    assert d["vehicle_connected"] is True
    assert d["energy_import"] == 12795.686
    assert d["voltage_l1"] == 235.19


def test_ecb1():
    d = api.parse_ecb1(load("ecb1_jdata.json"))
    assert d["current_l1"] == 5.951
    assert d["power"] == -1640.9
    assert d["max_current"] == 63
    assert d["energy"] > 24000


def test_bad_payloads():
    for fn, bad in ((api.parse_wallbox, {}), (api.parse_ecb1, {"x": 1})):
        try:
            fn(bad)
        except api.SaliaError:
            continue
        raise AssertionError("expected SaliaError")


def test_missing_values_are_none():
    d = api.parse_wallbox({"port0": {}})
    assert d["mains_power"] is None and d["charging"] is False


def test_wallbox_extended():
    d = api.parse_wallbox(load("wallbox_secc.json"))
    assert d["frequency"] == 49.99
    assert d["temperature"] == 39.138
    assert d["charge_power"] == 0
    assert d["plug_locked"] is True
    assert d["emergency_shutdown"] is False
    assert d["rcd_test_time"].year == 2026
    assert d["phases_actual"] == 3


def test_ecb1_extended():
    d = api.parse_ecb1(load("ecb1_jdata.json"))
    assert d["last_update"].year == 2026
    assert d["set_current"] == 16
    assert d["memory_free"] == 61


class _Resp:
    def __init__(self, answer, status=200):
        self.answer, self.status = answer, status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def raise_for_status(self):
        if self.status >= 400:
            import aiohttp

            raise aiohttp.ClientResponseError(None, (), status=self.status)

    async def json(self, content_type=None):
        return self.answer


class _Session:
    """Dummy aiohttp session: records (method, url, json); per-URL HTTP status."""

    def __init__(self, answer, status=None):
        self.answer, self.status, self.calls = answer, status or {}, []

    def _req(self, method, url, json):
        self.calls.append((method, url, json))
        return _Resp(self.answer, self.status.get(url, 200))

    def put(self, url, json=None, auth=None, timeout=None):
        return self._req("PUT", url, json)

    def post(self, url, json=None, auth=None, timeout=None):
        return self._req("POST", url, json)


def _write(session, firmware, payload=None):
    import asyncio

    asyncio.run(
        api.async_wallbox_write(
            session, "1.2.3.4", payload or {"salia/pausecharging": "1"}, firmware=firmware
        )
    )


PUT_API = ("PUT", "http://1.2.3.4/api/", {"salia/pausecharging": "1"})
POST_MQTT = ("POST", "http://1.2.3.4/save_mqtt.php", {"salia/pausecharging": "1"})


def test_write_payload_and_rejection():
    ok = _Session({"result": "ok"})
    _write(ok, "2.2.0")
    assert ok.calls == [PUT_API]
    bad = _Session({"error": 1, "result": "no valid JSON string"})
    try:
        _write(bad, "2.2.0", {})
    except api.SaliaError:
        pass
    else:
        raise AssertionError("rejection not raised")


def test_version_compare():
    assert api.parse_version("2.5.1") == (2, 5, 1)
    assert api.parse_version("v2.3.64-rc1") == (2, 3, 64)
    assert api.parse_version(None) is None
    assert api.parse_version("unknown") is None
    assert api.uses_save_mqtt("2.3.64")
    assert api.uses_save_mqtt("2.5.1")
    assert api.uses_save_mqtt("2.10.0")  # numeric, not string comparison
    assert api.uses_save_mqtt("3")
    assert not api.uses_save_mqtt("2.3.63")
    assert not api.uses_save_mqtt("2.2.0")
    assert not api.uses_save_mqtt("2.3.9")
    assert api.uses_save_mqtt(None)  # unknown -> new path (with 404 fallback)


def test_write_path_by_firmware():
    new = _Session({"result": "ok"})
    _write(new, "2.5.1")
    assert new.calls == [POST_MQTT]
    unknown = _Session({"result": "ok"})
    _write(unknown, None)
    assert unknown.calls == [POST_MQTT]


def test_write_unknown_firmware_falls_back_once_on_404():
    s = _Session({"result": "ok"}, {"http://1.2.3.4/save_mqtt.php": 404})
    _write(s, None)
    assert s.calls == [POST_MQTT, PUT_API]


def test_write_known_new_firmware_no_fallback():
    for status in (404, 401):
        s = _Session({"result": "ok"}, {"http://1.2.3.4/save_mqtt.php": status})
        try:
            _write(s, "2.5.1")
        except api.SaliaError:
            pass
        else:
            raise AssertionError("error not raised")
        assert s.calls == [POST_MQTT]
    s = _Session({"result": "ok"}, {"http://1.2.3.4/save_mqtt.php": 401})
    try:
        _write(s, None)
    except api.SaliaError:
        pass
    else:
        raise AssertionError("401 must not fall back")
    assert s.calls == [POST_MQTT]


def test_missing_fields_are_unknown_and_currents_in_amps():
    data = load("wallbox_secc.json")
    # Firmware 2.5.x omits these until something wrote them.
    data["port0"]["salia"].pop("pausecharging", None)
    data["port0"]["salia"].pop("extctrl_limit", None)
    data["port0"]["metering"]["current"]["ac"]["l1"]["actual"] = "43"  # milliamps
    d = api.parse_wallbox(data)
    assert d["pause_charging"] is None
    assert d["external_limit"] is None
    assert d["charge_current_l1"] == 0.043


def test_charge_power_is_tenth_of_watt():
    data = load("wallbox_secc.json")
    data["port0"]["metering"]["power"]["active_total"]["actual"] = "106726"
    assert api.parse_wallbox(data)["charge_power"] == 10672.6


def test_ecb1_meter():
    d = api.parse_ecb1_meter(load("ecb1_meter.json"))
    assert d["energy_import_total"] > 24000 and d["energy_export_total"] > 18000
    assert 200 < d["voltage_l1"] < 260 and 200 < d["voltage_l3"] < 260
    assert 0 <= d["meter_current_l1"] < 64
    for key in ("power_factor", "power_factor_l1", "power_factor_l2", "power_factor_l3"):
        assert d[key] is None or -1 <= d[key] <= 1, key
    assert d["meter_serial"] == "12345678" and d["meter_name"] == "Hausanschluss_eCB1"
    assert set(d) <= api.ECB1_METER_KEYS


def test_power_factor_overflow():
    assert api._power_factor(4294966.352) == -0.944
    assert api._power_factor(4294966.612) == -0.684
    assert api._power_factor(0.981) == 0.981
    assert api._power_factor(1.0) == 1.0
    assert api._power_factor(None) is None
    assert api._power_factor(1234.5) is None  # implausible


def test_ecb1_meter_bad_payload():
    for bad in ({}, {"meter": {}}, {"meter": {"data": []}}, []):
        try:
            api.parse_ecb1_meter(bad)
        except api.SaliaError:
            continue
        raise AssertionError("expected SaliaError")


class _GetSession:
    """Dummy session for GETs: per-URL answer, or an HTTP status >= 400."""

    def __init__(self, answers):
        self.answers = answers

    def get(self, url, auth=None, timeout=None):
        answer = self.answers[url]
        return _Resp(None, answer) if isinstance(answer, int) else _Resp(answer)


JDATA_URL = "http://1.2.3.4/?get=jdata"
METER_URL = "http://1.2.3.4/api/v1/meters/0"


def test_ecb1_state_combines_both_endpoints():
    import asyncio

    s = _GetSession({JDATA_URL: load("ecb1_jdata.json"), METER_URL: load("ecb1_meter.json")})
    d = asyncio.run(api.async_ecb1_state(s, "1.2.3.4"))
    assert d["meter_available"] is True and d["power"] == -1640.9
    assert d["energy_export_total"] > 18000


def test_ecb1_state_meter_failure_keeps_jdata():
    import asyncio

    for meter in (404, {"unexpected": 1}):
        s = _GetSession({JDATA_URL: load("ecb1_jdata.json"), METER_URL: meter})
        d = asyncio.run(api.async_ecb1_state(s, "1.2.3.4"))
        assert d["meter_available"] is False and d["meter_error"]
        assert d["power"] == -1640.9 and "voltage_l1" not in d


def test_ecb1_state_jdata_failure_raises():
    import asyncio

    s = _GetSession({JDATA_URL: 500, METER_URL: load("ecb1_meter.json")})
    try:
        asyncio.run(api.async_ecb1_state(s, "1.2.3.4"))
    except api.SaliaError:
        return
    raise AssertionError("expected SaliaError")
