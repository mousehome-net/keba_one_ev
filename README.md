# SolarEdge One EV Charger – Home Assistant Custom Integration

A Home Assistant custom integration for the **SolarEdge ONE EV Charger** and other chargers that speak the **KEBA UDP protocol**.
Communicates directly via the **KEBA UDP protocol** on the local network — no cloud, no SolarEdge account required.

---

## Features

| Platform | Entity | Default |
|----------|--------|---------|
| Binary Sensor | Plug — vehicle physically connected (`binary_sensor.*_vehicle_connected`) | ✅ enabled |
| Binary Sensor | Charging — actively delivering power (`binary_sensor.*_charging`) | ✅ enabled |
| Binary Sensor | Backend Connected — OCPP/backend link active (e.g. SolarEdge app/cloud) | ☑ disabled |
| Binary Sensor | COM Module Present | ☑ disabled |
| Sensor | Charging State | ✅ enabled |
| Sensor | Phase Mode (1-phase / 3-phase, read-only, follows the SolarEdge app; *unknown* on units without a phase switch) | ✅ enabled |
| Sensor | Charging Power (W) | ✅ enabled |
| Sensor | Session Energy (Wh) | ✅ enabled |
| Sensor | Total Energy (kWh) | ✅ enabled |
| Sensor | Current L1 / L2 / L3 (A) | ✅ enabled |
| Sensor | Current Limit User (A) | ✅ enabled |
| Sensor | Voltage L1 / L2 / L3 (V) | ☑ disabled |
| Sensor | Power Factor (%) | ☑ disabled |
| Sensor | Current Limit Hardware / Failsafe (A) | ☑ disabled |
| Sensor | Current Limit Effective (A) — what the charger actually offers the vehicle | ☑ disabled |
| Sensor | Plug Status | ☑ disabled |
| Sensor | Session Duration (s) | ☑ disabled |
| Sensor | Session Start (timestamp) | ☑ disabled |
| Sensor | Last Session Energy (kWh) / Start / End / Duration — the last finished session | ☑ disabled |
| Sensor | RFID Tag | ☑ disabled |
| Sensor | Firmware | ☑ disabled |
| Sensor | Error Code 1 / 2 | ☑ disabled |
| Number | Charging Current (slider from 6 A up to the hardware limit the charger reports, e.g. 16 or 32 A) | ✅ enabled |
| Switch | Charging Enabled (`ena`) — **KEBA KC-P30 only** (pre-release, see below) | ✅ enabled |
| Number | Charging Energy Target (kWh, `setenergy`, 0 = no limit) — **KEBA KC-P30 only** (pre-release) | ✅ enabled |
| Button | Unlock Cable | ✅ enabled |

Entities keep their last value over one or two failed polls in a row (for example on a
slow WiFi link) before they become unavailable.

Disabled entities can be enabled individually under
**Settings → Devices & Services → SolarEdge One EV Charger → device → (entity list)**.

### What you can automate

**Reading always works** and is safe to build automations on: vehicle connected,
charging, charging state, power, current and voltage per phase, session energy
and duration, total energy, error codes and whether a back office is attached.
Use these for notifications, statistics or cost tracking.

**Controlling the charger is more limited.** Verified on a SolarEdge ONE
(FW 04.00.70) with and without a vehicle in an active session, and for the
current also by a user on FW 04.00.42:

| Action | Verified | Notes |
|--------|----------|-------|
| Set charging current (6 A up to the hardware limit) | ✅ value stays, and in an active session the real current follows it | This is the control that works reliably, for example for PV surplus charging. |
| Pause charging with `curr 0` | ❌ does not pause an active session | Accepted without a car (`Curr user` becomes 0). In an active session the current dropped to ~0 A for about 3–10 s and then returned to full without any command, `Curr user` stayed unchanged (FW 04.00.70 and, in #12, FW 04.00.42). |
| Start / stop a session | ❌ not possible through this interface | `ena`, `curr 0`, `currtime 0 1` and the energy target (`setenergy`) were all tested and do not stop a session. The energy target only interrupts charging for 4–7 s (#12, FW 04.00.42). Stop it from the car or its app. |
| Change the phase mode | ❌ not possible over UDP | Reading works: the *Phase Mode* sensor follows the setting made in the SolarEdge app (it changed from 3 to 1 phase within a minute). Setting it over UDP has no effect, neither with `xswitchphase` (not in the KEBA guides) nor with the documented `x2src 4` and `x2 0|1` (they drive an *external* switch via contact X2), in a session or when idle. The SolarEdge app switches through the cloud back office. |
| Unlock cable | ⚠️ no effect during a session | Replies `TCH-OK`, but with a session running the cable stayed locked (`Plug` 7) and charging continued. Not tested while idle. |

Entities marked ⚠️ may change or be removed once their behaviour is confirmed.

**On a KEBA KC-P30** (`report 1` shows a `Product` starting with `KC-P30`, see
[Protocol Background](#protocol-background)) users verified more (#5, #12), so
from v1.10.0 (first as a pre-release) the integration adds two controls there,
and only there:

| Action | Verified | Notes |
|--------|----------|-------|
| Stop / allow charging (*Charging Enabled*, `ena 0` / `ena 1`) | ✅ `ena 0` stops the charge (P30 v3.10.53 in #5, x-series 2.1.1 / P30 v 3.11.84 in #12) | After `ena 1` some cars do not resume on their own: a Tesla outside its charging schedule treated `ena 0` like an unplug (#12). For a pause that keeps the session open, lower the charging current instead. |
| Energy target (`setenergy`) | ✅ ends the charge when the target is reached (P30 v3.10.53, #5) | Then `Enable user` is 0 and *Charging Enabled* shows off; `ena 1` allows charging again, `setenergy 0` alone does not. KEBA: set it during a session, it is reset when the plug is pulled. |

The two controls are not created on the `ONE_EV`, where both commands were
tested without effect.

To try a pre-release from the Marketplace: **Settings → Devices & Services →
Marketplace →** the *SolarEdge One EV Charger* device, enable its
*Pre-release* switch entity and turn it on.

### Automation tips

**Charging current from a target power.** The integration sets the current in
ampere. For a car that charges on three phases at about 230 V, the current for a
target power is `P / (3 × 230 V)`. Clamp it to the supported range, 6 A up to the
hardware limit (the *Current Limit (Hardware)* sensor, 16 A in this example):

```yaml
{{ [ [ (target_kw * 1000 / (3 * 230)) | round(0), 6 ] | max, 16 ] | min }}
```

Use `1` instead of `3` for a car that charges on one phase. The *Phase Mode*
sensor (`1_phase` / `3_phase`) tells the number of phases the charger is set to,
so a template can pick the factor from it. It does not tell how many phases the
car actually uses, so this is not done for you. On the
maintainer's unit (3 phases) 14.7 A gave 9.9 kW and 9.95 A gave 6.7 kW, about
0.67 kW per ampere. Things to know:

- 6 A is the lowest value (about 4 kW on three phases). The current can't be
  lowered further or paused (see above), so a smaller surplus is drawn from the
  battery or the grid.
- A change is applied after a few seconds (KEBA documents 6–7 s, about 3 s were
  measured). Adjust no faster than every 30 s and use some hysteresis.
- A `curr` value stays until the charger is rebooted, no periodic re-sending is
  needed (held for over 230 s without any command on FW 04.00.70).

**Session duration as hours:minutes:seconds** (for example in a Mushroom template
card; it updates with every poll, so about every 10 s):

```yaml
{% set s = states('sensor.<device>_session_duration') | int(0) %}
{{ '%02d:%02d:%02d' % (s // 3600, s % 3600 // 60, s % 60) }}
```


---

## Requirements

- Home Assistant 2024.1 or newer
- A charger that speaks the KEBA UDP protocol (for example the SolarEdge ONE EV Charger) reachable on the local network
- UDP port **7090** accessible from the Home Assistant host
- On a KEBA P30, DIP switch **DSW1.3 must be ON** ("Smart Home Interface is
  enabled"); that is what makes the charger answer UDP. Modbus TCP is a separate
  setting in the P30's web interface and is not needed
  ([#5](https://github.com/mousehome-net/keba_one_ev/issues/5)).

> **No additional Python packages required.** The integration uses only the Python standard library (`socket`, `json`).

---

## Installation

### Marketplace (recommended, Home Assistant 2026.11 or newer)

This integration is listed in the default repository that the Home Assistant
Marketplace uses.

1. Go to **Settings → Marketplace** and search for **SolarEdge One EV Charger**.
2. Download it and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and search for **SolarEdge One EV Charger**.

### HACS (Home Assistant 2026.10 or older)

On older Home Assistant versions the same listing is available through HACS.

1. In HACS, go to **Integrations** and search for **SolarEdge One EV Charger**.
2. Click **Download** and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and search for **SolarEdge One EV Charger**.

Installations made with HACS keep receiving updates after upgrading to 2026.11,
the Marketplace takes them over.

### Manual

1. Download or clone this repository.
2. Copy the `keba_one_ev` folder into your HA config directory:
   ```
   <config>/custom_components/keba_one_ev/
   ```
3. Restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration** and search for **SolarEdge One EV Charger**.

---

## Configuration

After installation, add the integration via the UI:

| Field | Default | Description |
|-------|---------|-------------|
| IP-Adresse | `xxx.xxx.xxx.xxx` | IP address of the charger |
| UDP Port | `7090` | KEBA UDP port (do not change unless your network requires it) |
| Abfrageintervall | `10` | Polling interval in seconds, at least 5 (KEBA requires 5 s between repetitions of the same command) |

During setup a live connection test is performed — the integration sends `report 1` to the charger and verifies the response before saving.

---

## Protocol Background

The integration speaks the proprietary **KEBA UDP protocol**. Which hardware is
behind it differs:

- The SolarEdge ONE EV Charger reports `Product: ONE_EV` with its own `04.00.xx`
  firmware and deviates from KEBA's documentation in several places (see
  [docs/hardware-tests.md](docs/hardware-tests.md)). Whether it is built on a KEBA
  P30 is not confirmed.
- One reported charger sold as SolarEdge Home EV Charger identifies itself as a KEBA
  `KC-P30-EC2404B2-E00-SL` with a `P30 v3.10.53` firmware
  ([#5](https://github.com/mousehome-net/keba_one_ev/issues/5)). That is one unit,
  it does not show that every Home EV Charger is a KEBA P30.

The protocol:

```
Transport:  UDP unicast
Port:       7090 (charger listens)
Request:    plain-text ASCII command  (e.g.  report 2)
Response:   JSON object
```

### Read commands

| Command | Content |
|---------|---------|
| `report 1` | Product name, serial number, firmware version |
| `report 2` | Charging state, enable flags, current limits, phase mode |
| `report 3` | Live measurements: voltage, current, power, energy |
| `report 100` | OCPP session data: RFID tag, session timestamps |

### Write commands

| Command | Effect | Status on tested firmware |
|---------|--------|---------------------------|
| `curr <mA>` | Set charging current limit (6000–16000) | ✅ works; `0` does not pause a session |
| `setenergy <0.1 Wh>` | Per-session energy target (0 = no limit); used on KC-P30 only | ❌ on `ONE_EV`: accepted, but a session is not stopped. ✅ on KC-P30 (#5): ends the charge at the target |
| `ena 1` / `ena 0` | Enable / disable charging; used on KC-P30 only | ❌ on `ONE_EV`: no effect. ✅ on KC-P30 (#5, #12): `ena 0` stops the charge |
| `xswitchphase 1` / `xswitchphase 3` | Switch to 1-phase / 3-phase mode | ❌ no effect (tested with an active session) |
| `unlock` | Release the cable lock | ⚠️ accepted, no effect during a session; not tested while idle |
| `currtime <mA> <s>` | Per the KEBA guide: apply the current after `<s>` seconds, not permanent (reset when the plug is pulled); `currtime 0 1` should stop charging. Not used by this integration | ❌ no lasting effect on FW 04.00.70: `currtime 12000 10` is acknowledged but ignored, `currtime 0 1` pauses for about 15 s and charging then resumes by itself |

Details and sources are in the next section.

### Which write commands actually work

The raw test data and the method are in [docs/hardware-tests.md](docs/hardware-tests.md).

Write support depends on the firmware. What has been observed so far (read-only
access always works):

| Command | SolarEdge ONE, FW 04.00.70 (maintainer, also in an active session) | SolarEdge ONE EV, FW 04.00.42 (#12, also in an active session) |
|---------|------------------------------|------------------------------|
| `curr` (6000–16000) | ✅ `TCH-OK`, current follows (14.7 → 9.95 A); 1–5999 is ignored; `0` pauses only ~10 s | ✅ value stays, the real current follows it; `0` pauses only for a few seconds |
| `setenergy` | ✅ `TCH-OK`, value stays | ❌ interrupts charging for 4–7 s, then it resumes |
| `ena` | ❌ empty reply, no effect | ❌ ignored, also in a session |
| `xswitchphase` | ❌ empty reply, phases unchanged in a session | not re-tested |
| `currtime <mA> <s>` | ❌ `currtime 12000 10`: `TCH-OK`, but `Curr timer` / `Tmo CT` / `Curr user` unchanged and no effect for 45 s; `currtime 0 1`: paused about 15 s, then charging resumed by itself | ❌ `currtime 0 1` paused for a few seconds, then full current returned |

A second user with the same firmware as the maintainer (04.00.70, #10) saw
`curr` between 6 and 16 A change the real current in an active session, while
`curr 0`, `ena`, `setenergy` and `xswitchphase` showed no visible effect. That
test may have been confounded by the car's own cloud control and is being
repeated. Not verified yet with a car connected: whether `xswitchphase`
switches the phases. A session cannot be stopped through this interface on
the firmware tested so far; stop it from the car or its app.

In #12 the user also saw that with the back office set to "Use Offline" the
charger stops answering UDP, and that "Other Backoffice" (own OCPP server) keeps
local settings. The `Backend Connected` diagnostic sensor shows whether a back
office is attached. See [issue #10](https://github.com/mousehome-net/keba_one_ev/issues/10)
and [issue #12](https://github.com/mousehome-net/keba_one_ev/issues/12).

### Unit conventions

| Field | Raw unit | Converted to |
|-------|----------|-------------|
| Currents | milliamperes (mA) | A (÷ 1000) |
| Power | milliwatts (mW) | W (÷ 1000) |
| Energy | 0.1 Wh | Wh (× 0.1) or kWh (× 0.0001) |
| Power factor | 0–1000 | % (÷ 10) |
| Voltage | V | V (no conversion) |

---

## Tested Hardware

| Device | Firmware | Status |
|--------|----------|--------|
| SolarEdge ONE EV Charger (`ONE_EV`), maintainer | 04.00.70 | ✅ Reading works; `curr` verified in an active session |
| SolarEdge ONE EV (EV Pro), user report in [#12](https://github.com/mousehome-net/keba_one_ev/issues/12) | 04.00.42 | ✅ Reading works; `curr` verified in an active session |
| SolarEdge ONE EV Charger (`ONE_EV`), user report in [#10](https://github.com/mousehome-net/keba_one_ev/issues/10) | 04.00.70 | ✅ Reading works; `curr` verified in an active session |
| SolarEdge ONE EV Charger — community confirmed (earlier README entry, source not documented) | 04.00.44 | ✅ Working |
| SolarEdge Home EV Charger `KC-P30-EC2404B2-E00-SL` (single-phase), user report in [#5](https://github.com/mousehome-net/keba_one_ev/issues/5) | P30 v3.10.53 | ✅ Setup works, entities have values (DSW1.3 ON, over WiFi); `setenergy` ends the charge, `ena 1` resumes |
| SolarEdge-branded KEBA `KC-P30-EC2404B2-E00-SL` x-series (three-phase, web interface), user report in [#12](https://github.com/mousehome-net/keba_one_ev/issues/12) | x-series 2.1.1, UDP `P30 v 3.11.84` | ✅ Reading works; `ena 0` stops the charge (car did not resume by itself after `ena 1`) |

Other chargers that speak the same UDP protocol may work too, but have not been tested.

---

## keba-charger-card

The [keba-charger-card](https://github.com/pail23/keba-charger-card) Lovelace card works with this integration.
Use the `vehicle_connected` binary sensor as the main entity and map the stats manually:

```yaml
type: custom:keba-charger-card
entity: binary_sensor.<device>_vehicle_connected
stats:
  - entity_id: sensor.<device>_power
    unit: W
    subtitle: Charging Power
  - entity_id: sensor.<device>_energy_session
    unit: Wh
    subtitle: Session Energy
  - entity_id: sensor.<device>_current_l1
    unit: A
    subtitle: Current L1
```

Replace `<device>` with your actual device name (visible in **Settings → Devices & Services**).

---

## Contributing Translations

The integration ships with English (`en`) and German (`de`). To add a new language:

1. Copy `custom_components/keba_one_ev/translations/en.json` to `translations/<lang>.json`  
   (use the [BCP 47 language tag](https://www.iana.org/assignments/language-subtag-registry), e.g. `fr`, `nl`, `pl`).
2. Translate all `name` and `state` values — keep all keys unchanged.
3. Open a pull request. No code changes required.

---

## Alternative: your own OCPP server

The charger talks to its back office over OCPP (on the maintainer's unit to the
SolarEdge subsidiary Wevo Energy, see [docs/hardware-tests.md](docs/hardware-tests.md)).
That is how the SolarEdge app reaches it, and it offers more than the local UDP
interface can: UDP can neither pause a session nor switch the phases here.

If the *Backoffice* setting of your charger can be changed to **Other
Backoffice** in the SolarEdge app, you can point it to an OCPP server of your own,
for example the community integration [ocpp](https://github.com/lbbrhzn/ocpp) for
Home Assistant. One user reported (#12) that a current limit set this way was
accepted and the power followed it. Be aware of the trade-offs:

- The SolarEdge guide says the Backoffice can only be reconfigured on C&I
  installations, so on a residential setup the option may not be available.
- The charger has one back office connection. With your own server the SolarEdge
  cloud, the app control and its excess-PV charging no longer reach the charger.
- This integration keeps working next to it for reading values over UDP, but the
  UDP commands it sends are limited as described above.

This is only a pointer, it has not been tested by the maintainer.

**A complete local setup on the KEBA variant.** nfaa183 documented a working
setup (#12) on a charger that is a KEBA KC-P30 x-series (firmware 2.1.1) with a
web interface: [solaredge-keba-local-ha](https://github.com/nfaa183/solaredge-keba-local-ha).
This integration reads the values over UDP, the [ocpp](https://github.com/lbbrhzn/ocpp)
integration takes over start/stop and the current limit, and evcc does PV-surplus
charging. The central system address is changed in the charger's web interface,
which the maintainer's `ONE_EV` unit does not have (no open TCP ports, and its
back office is a `*.wevo.energy` host instead of `csms.solaredge.com`). Trade-offs
named in that guide: no phase switching without the SolarEdge cloud (three-phase
only, at least about 4.1 kW), and sessions that started before the charger
connected to the local server cannot be stopped. The charger leaves the SolarEdge
cloud, but nfaa183's [ha-solaredge-ocpp-client](https://github.com/nfaa183/ha-solaredge-ocpp-client)
app can report it to SolarEdge from the Home Assistant data, so it stays visible
in the SolarEdge app; commands from the SolarEdge app do not reach the charger.
Both need the KEBA web interface (OCPP page, for the app also a root certificate),
so they apply to the KEBA variant only. You have it if `report 1` returns a
`Product` starting with `KC-P30` and a `Firmware` starting with `P30`; the
`ONE_EV` variant (firmware `04.00.xx`) has no web interface.
If OCPP sets the current, leave this integration's *Charging Current* slider
alone (or disable it), so that only one side sets a limit.

## Related Integrations

This integration covers the EV charger only.
For the SolarEdge inverter (Modbus TCP), use the excellent
[solaredge-modbus-multi](https://github.com/WillCodeForCats/solaredge-modbus-multi) HACS integration.

---

## License

MIT
