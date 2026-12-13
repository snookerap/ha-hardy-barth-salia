# Hardy Barth Salia for Home Assistant

Read-only, local integration for **Hardy Barth / eCharge Salia wallboxes** and the **eCB1 smart meter**.
No cloud, no login, nothing is ever written to the devices.

> **Status: 0.1.0, early.** Developed against one Salia wallbox pair (Salia software 2.2.0) and one eCB1
> (firmware 1.72). The device interfaces are **undocumented** and may change with firmware updates.
> Other Hardy Barth models are untested. The Home Assistant part (config flow, entities) has not yet been
> run on a live Home Assistant; the parsing of the device responses is covered by tests with real,
> sanitised captures.

## Why

Wallboxes are normally controlled by an energy manager such as evcc. This integration only **observes**, so it
does not interfere. Its main use is diagnosing why a box charges slower than requested: the box's own overcurrent
protection (via the eCB1 mains meter) can limit the current independently of the energy manager.

## What you get

**Salia wallbox** (`GET /api/`, `GET /api/secc`, polled every 15 s)

| Entity | Meaning |
|---|---|
| Mains current L1-L3, mains power | What the box sees on the mains meter (negative power = grid import) |
| Internal current limit | The limit the **box itself** applies (`intctrl_limit`) |
| External current limit | The limit set from outside, e.g. by evcc (`extctrl_limit`) |
| Offered current, grid/physical current limit | Current offered to the vehicle and configured caps |
| Control pilot state, charging, vehicle connected | A-F state of the charging connection |
| Energy imported, voltages L1-L3 | From the built-in meter (voltages disabled by default) |
| Charge mode, uptime | Diagnostics |

**eCB1 meter** (`GET /?get=jdata`, polled every 5 s; the device's own web UI polls it every second)

Power (total and per phase, negative = grid import as reported by the device), current per phase,
meter reading, configured main fuse.

## Installation (HACS custom repository)

1. HACS > three dots > *Custom repositories* > add this repository, category *Integration*.
2. Install **Hardy Barth Salia**, restart Home Assistant.
3. *Settings > Devices & services > Add integration > Hardy Barth Salia*. Enter the device IP and choose
   *Salia wallbox* or *eCB1 meter*. Add each device separately.

## Notes

* The device IP should be fixed (DHCP reservation).
* The meter reading of the eCB1 is exposed as an increasing energy counter; whether it counts only imported
  energy is not confirmed by the manufacturer.
* Power sign: values are passed through as the devices report them.

## Tests

```
python -m pytest tests
```

The tests only exercise the response parser (`api.py`) and do not need Home Assistant.

## Deutsch

Lesende, lokale Integration für Hardy-Barth-/eCharge-**Salia-Wallboxen** und den **eCB1-Zähler**. Sie
schreibt nichts auf die Geräte. Sinn: nachvollziehen, warum eine Box langsamer lädt als vom
Energiemanager (z. B. evcc) vorgegeben, etwa wegen des eigenen Überstromschutzes der Box
(`Interne Strombegrenzung` vs. `Externe Strombegrenzung`). Die Schnittstellen der Geräte sind
undokumentiert; getestet nur mit den oben genannten Geräten. Installation per HACS als
benutzerdefiniertes Repository.

## License

MIT

## Extended sensors (0.2.0)

Charging meter (power per phase, frequency, power factor, energy export/total), box health
(temperature, CPU load, RCD state and last RCD test, emergency stop, plug lock, phase switching,
load management, firmware/Modbus status) and eCB1 diagnostics (last measurement time, set current,
free memory/disk, load). Only the most useful ones are enabled by default; the rest are diagnostic
entities that are disabled and can be enabled in the entity settings. Scaling of some raw values
(e.g. power factor, RCD state) is derived from observed values and not documented by the vendor.

## Control (0.3.0, opt-in, off by default)

Settings → Devices & Services → the wallbox → **Configure** → "Allow control". Only then are
two entities created per wallbox: a **pause charging** switch and a **charge mode** select
(`eco` / `power` / `manual`). Writes go to `POST /save_mqtt.php` on firmware ≥ 2.3.64 (as evcc does) and to `PUT /api/`
(vendor-documented Salia REST API) on older firmware; they are
verified by reading the value back; a mismatch raises an error because the device answers `ok`
even for ignored topics. There is deliberately **no current-limit entity**: keep that to your
charge controller (e.g. evcc) so two systems do not fight over it.

Warnings: firmware < 2.3.81 accepts writes without any login, so anyone on your LAN can control
the box. evcc requires charge mode `manual`; changing it can break evcc control. Resuming via
`pausecharging = "0"` is not in the vendor docs; it was verified on Salia software 2.2.0 (pause on/off with read-back, no car charging). The read-back
tells you if your box ignores it. The charge mode select has not been tested on real hardware yet.

## Credentials and firmware 2.5.x (0.4.0, write path 0.4.2)

On firmware 2.5.x writes **need the box's username/password**: enter the same credentials you use
for the box's web interface (and in evcc) in the integration options (sent as HTTP Basic auth on
every request). Since 0.4.2 writes go to `POST /save_mqtt.php` for firmware ≥ 2.3.64, like evcc;
2.5.1 answers **401 Unauthorized** to `PUT /api/` even with valid credentials. If the firmware
version is unknown, `/save_mqtt.php` is tried first and `PUT /api/` once on 404. Reading without credentials still worked on
2.5.1. Fields a box does not report (e.g. `extctrl_limit`/`pausecharging` right after a firmware
update) now show as *unknown* instead of *unavailable*. Charging meter currents per phase were added
(raw milliamps, converted to A; disabled by default).
