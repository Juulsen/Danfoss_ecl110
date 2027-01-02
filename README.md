<p align="center">
  <img src="https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/icon.png" alt="Juulsen smart home icon" width="180">
</p>

# Danfoss ECL110

[![Latest release](https://img.shields.io/github/v/release/Juulsen/Danfoss_ecl110)](https://github.com/Juulsen/Danfoss_ecl110/releases/latest)
[![Validation](https://img.shields.io/github/actions/workflow/status/Juulsen/Danfoss_ecl110/validate.yaml?branch=main&label=HACS%20%2B%20Hassfest%20%2B%20tests)](https://github.com/Juulsen/Danfoss_ecl110/actions/workflows/validate.yaml)
[![Home Assistant](https://img.shields.io/badge/Home_Assistant-2026.11.0%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5)](https://github.com/hacs/default)
[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Juulsen&repository=Danfoss_ecl110&category=integration)
[![Local Modbus TCP](https://img.shields.io/badge/Connection-Local_Modbus_TCP-00897B)](#requirements-and-hardware)
[![Languages](https://img.shields.io/badge/Languages-English_%7C_Dansk-blue)](#dashboard-card)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Donate with PayPal](https://img.shields.io/badge/Donate-PayPal-0070BA?logo=paypal&logoColor=white)](https://www.paypal.me/MIJUTEC)

**Monitor and control a Danfoss ECL Comfort 110 from Home Assistant** — room-heating climate control, weekly schedules, register-based settings, and a customizable dashboard card.

Independent community project by **Juulsen**. Not developed, supported, or endorsed by Danfoss. Donations help fund development and hardware testing.

## What this integration does

This integration talks to an ECL Comfort 110 over **Modbus TCP** (through an RS485 gateway). It polls the controller on a schedule you configure, exposes readings and writable settings as Home Assistant entities, and ships a Lovelace card for overview, heat curve, schedule, alarms, and (for admins) plant setup and heating suggestions.

- **Application 130** (weather-compensated room heating): full feature set, including a **climate** entity for the standard Thermostat card.
- **Application 116** (domestic hot water): narrower register coverage; no room-heating climate entity.
- **Application `all`**: discovers what the controller exposes when you are unsure which application is active; some app-130-only writes stay disabled.

Direct serial Modbus RTU from Home Assistant is **not** implemented yet (TCP gateway only). See the [changelog](CHANGELOG.md) for release history.

## Requirements and hardware

| Requirement | Details |
| --- | --- |
| Home Assistant | **2026.11.0 or newer** |
| Controller | Danfoss **ECL Comfort 110** with Modbus enabled |
| Network path | **Modbus TCP gateway** on the same LAN as Home Assistant, wired to the ECL **RS485** bus |
| Connection settings | Gateway host or IP, TCP port (usually **502**), and the ECL **Modbus slave ID** on the bus (**default 5** in the setup flow; change it if your controller uses another address) |
| Application | **130** for room heating or **116** for DHW; must match what is configured on the controller (menu 7000) |
| Weekly schedule (optional) | **ECA 110** timer function on the controller; enable only if supported |

**Gateway wiring:** configure the gateway’s serial/RS485 parameters (baud rate, parity, termination) to match the ECL and your bus documentation. This integration opens a TCP connection to the gateway; it does **not** configure the gateway or the RS485 line.

Typical setup: a small Linux host or embedded device running [mbusd](https://github.com/3cky/mbusd) or similar, Ethernet to Home Assistant, RS485 A/B to the ECL and any other bus devices.

## Installation

### Recommended: HACS (default catalog)

The integration is in the [HACS default list](https://github.com/hacs/default). Search for it in HACS and download it from there.

1. Open **HACS** in Home Assistant.
2. Search for **`Danfoss ECL110`**.
3. Open the integration, click **Download**, and **restart Home Assistant** when prompted.
4. Go to **Settings → Devices & services → Add integration**, search for **`Danfoss ECL110`**, and complete the connection wizard.

[![Open your Home Assistant instance and open this repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Juulsen&repository=Danfoss_ecl110&category=integration)

### Manual installation (fallback)

1. Download the ZIP from the [latest release](https://github.com/Juulsen/Danfoss_ecl110/releases/latest).
2. Extract and copy the entire folder `custom_components/danfoss_ecl110_modbus` (including `frontend`) into `/config/custom_components/` on your Home Assistant host.
3. Restart Home Assistant.
4. Add the integration under **Settings → Devices & services**, search for **`Danfoss ECL110`**, as above.

### Updating

- **HACS:** use **Update** in HACS, then restart Home Assistant if asked.
- **Manual:** replace the whole `danfoss_ecl110_modbus` folder, then restart.

Existing config entries and entity IDs are kept. Use **Reconfigure** on the integration to change host, application, or options.

After upgrading to **0.7.1** or newer: set the dashboard resource URL below, keep **only one** Danfoss ECL110 dashboard JavaScript resource, restart Home Assistant once, and hard-refresh the browser. The valve drawing reads **Ventilstilling (estimat)**. That sensor stays unknown until the actuator has run one full travel time in one direction, and it is not a measured position.

## Configuration

### First-time setup

The config flow asks for:

- Gateway **host**, **port**, **Modbus slave ID** (default **5**, configurable in this step), **timeout**, **scan interval** (default **15 s**, minimum 5 s), and **delay between Modbus requests** (helps on slower RTU buses).
- **ECL application:** `130`, `116`, or `all`.
- Optional **ECA 110 weekly schedule** — only enable if the timer program exists; setup tries to read all seven days.
- Optional **desired room temperature** entity for application 130 (hidden until enabled).

A read test runs before the entry is created. If setup fails with a read error, check slave ID, RS485 wiring, and whether schedule reads are valid.

### Plant diagram (integration options)

For the dashboard **graphic** view, describe your plant under **Settings → Devices & services → Danfoss ECL110 → Configure** (application, plant type, sensors S1–S4, actuator, pump, optional external room or heat-meter entities). The wizard in the card can guide admins through the same choices and will **ask before enabling** any disabled entities.

Plant data affects **drawing and labels only**, not how the ECL regulates heat.

### Read interval

**Settings → Devices & services → Danfoss ECL110 → Configure → Aflæsningsinterval** (English: **Read interval**) sets how often Home Assistant polls the ECL. Allowed range is **5–3600 seconds** (default **15**). The value is stored in the config entry options and takes precedence over the interval from the first setup. Saving reloads the integration. It does not write to the controller.

### Reconfigure

Use **Reconfigure** on the integration device to change connection or application settings without removing entities.

## Entities and features

| Area | What you get |
| --- | --- |
| **Climate (app 130)** | Target 10–30 °C, modes Auto / Heat / Off, presets Comfort / Setback / Standby; current temperature from **S2** only when present |
| **Sensors** | Temperatures, modes, alarms, and other mapped registers, grouped by ECL menu |
| **Number / select / switch** | Writable parameters with validation and read-back |
| **Overview controls (app 130)** | On the graphic overview, operating mode and flow boost are menus on the **Driftsform** and **Boost** tiles, and parallel displacement (−20 to +20 °C) uses − and + on the **Parallelforskydning** tile. The separate control strip is gone. The overview field editor still only chooses the field view; the drawing tiles stay fixed. If mode, parallel or boost is unavailable, the tile shows a dash and does not write. |
| **Weekly schedule** | Two comfort periods per day, timeline, copy to weekdays; writes require **AUTO** and ECA 110 |
| **Heating suggestions** | Starting slope/knee examples for floor heating vs radiators — preview before apply |
| **Languages** | English and Danish strings in the integration and card help text |

### Room-heating climate (application 130)

Entity name **Room heating** (**Rumvarme** in Danish). Use Home Assistant’s standard **Thermostat** card; no custom card required for basic setpoint control.

| Item | Behavior |
| --- | --- |
| Target temperature | 10–30 °C, whole degrees (register 11179) |
| Current temperature | S2 room sensor; unknown if S2 is missing |
| Auto | Follows the controller timer when available |
| Heat / Comfort | Comfort operation |
| Setback preset | Reduced temperature; HA mode stays Heat |
| Off / Standby | Standby; ECL frost protection may remain active |
| `active_target_temperature` | Attribute from register 11228 (÷10); can differ from the writable target when schedule or mode applies |

Changing the target alone does not change mode or the weekly schedule. Flow or return temperatures are **never** substituted for S2.

**Important:** the ECL keeps its own control loop. Home Assistant adjusts setpoints and settings; it does not replace the controller’s regulator. Existing number/select entities remain available.

## Dashboard card

### Add the card

1. **Settings → Dashboards → Resources → Add resource** — type **JavaScript module**:

   ```text
   /ecl110-static/ecl110-card.js?v=0.7.2
   ```

2. Add a manual card:

   ```yaml
   type: custom:ecl110-card
   ```

If you have one **Danfoss ECL110** controller, it is picked automatically. With several, choose the device in the visual editor or set any of its entities:

```yaml
type: custom:ecl110-card
entity: sensor.REPLACE_WITH_YOUR_ECL110_S1_ENTITY
language: da
```

The card follows Home Assistant's light or dark mode (`theme: auto`, the default). Set `theme: light` or `theme: dark` to lock it, in YAML or in the visual editor. Below 700 px card width the overview switches to a separate, simpler mobile layout.

Use the **visual card editor** for fields, order, layout (tiles / list / focus), size, history window (**Historik (timer)**: 1, 6, 12 or 24, default 24), history refresh (**Opdater historik (sekunder)**, default 60), and custom display names. Names apply to this card only. The card fills the width Home Assistant gives it.

```yaml
type: custom:ecl110-card
history_hours: 6
history_refresh: 30
```

**Tabs:** Overview · Curve · Schedule · Alarms. **Settings** and **Suggestions** appear for administrators only. The card is bundled with the integration (no Browser Mod). It does not replace the standard device page.

Legacy cards without `overview` in YAML can still store browser-local layout via **Customize overview**; configured cards should use the visual editor for permanent layout changes. Appearance changes do not write to the ECL.

### Overview (application 130)

| Control | Range / notes |
| --- | --- |
| Heat-curve parallel displacement | −20 to +20 °C, whole degrees; shifts the curve |
| Flow temperature boost | Off or 1–99 %; extra heat when returning from setback to comfort — **not** an instant “boost now” |

Enable disabled entities on the device page if a control is missing. Not shown for application 116 or `all`.

### Graphic plant view

Overview can show **Graphic** (process diagram from plant config) or **Tiles** (readings; tap for more-info / history). Default view can be set in the editor (`view: graphic` or `view: overview`).

**Curve** shows a simplified heat curve with outdoor and flow axes, operating point, and calculated flow at current outdoor temperature. Unsaved slope appears as a solid preview over the saved curve. The same trend (default **last 24 hours**, ending at now) is on Overview and Curve. The card refetches history on the configured interval and when the page becomes visible. Admins confirm before writing slope or parallel shift.

**Alarms** lists calculated checks (return limit, missing sensors, communication) and recent logbook rows.

**Valve position** on the drawing is the sensor **Ventilstilling (estimat)** when estimated position is enabled. It shows `–` until an end-stop has calibrated it. **Ønsket fremløbstemperatur S3** is enabled by default and can be graphed against measured flow S3. **Ventil åbner** and **Ventil lukker** are binary sensors for registers 4100 and 4101; the older enum sensors with the same signals keep their entity ids.

Optional `plant:` on a card overrides integration plant settings for that card only. Priority: card → integration → values detected from the controller.

```yaml
type: custom:ecl110-card
view: graphic
plant:
  version: 1
  application: "130"
  type: hex
  actuator: gear
  emitters: radiator
  components: [s1, s3, s4, m1, p1, radiator]
  estimate_valve: true
  entities:
    room: sensor.stue_temperatur
    heat_power: sensor.varmemaaler_effekt
```

![Graphic overview (dark), Juulsen card 0.7.2 — direct plant drawing with Driftsform, Boost, and Parallelforskydning tiles](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-graphic-0.7.2.png)

Live Home Assistant dashboard (dark theme). From **0.7.1** onward, operating mode, flow boost, and parallel displacement are menus and ± controls on those tiles; there is no separate control strip under the graphic.

<details>
<summary>Older screenshots (0.5.2 and earlier)</summary>

These images predate the 0.7 plant drawing and 0.7.1 tile controls.

![Graphic overview, dark (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-graphic-0.5.2.png)

![Graphic overview, light (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-light-0.5.2.png)

![Mobile (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-mobile-0.5.2.png)

![Curve (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-curve-0.5.2.png)

![Curve, mobile (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-curve-mobile-0.5.2.png)

![Plant wizard, step 2 (0.5.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-wizard-0.5.2.png)

![Dashboard overview (0.4.2, simulated data)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-overview-0.4.2.jpg)

![Weekly schedule (0.4.2)](https://raw.githubusercontent.com/Juulsen/Danfoss_ecl110/main/docs/images/ecl110-schedule-0.4.2.jpg)

</details>

## Schedules and heating suggestions

**Schedule:** edit two start/stop pairs per day, optionally copy to other weekdays, then save. Editing alone does not write. Times use half-hour steps; **24:00 is not the same as 00:00**. Periods must be ordered within a day; equal start/stop disables that interval. Split overnight periods across days.

**Suggestions:** floor heating suggests slope **0.6** and knee **OFF**; radiators suggest slope **1.2** and knee **40 °C**. These are examples, not a design for your building. Only those two values change after confirmation.

Writes are validated and read back. Schedule, suggestion, or combined temperature/mode changes use sequential writes and may **partially complete** if communication fails. Refresh the card and check the controller before retrying; avoid parallel edits from another client.

## Coverage and known limits

Registers are exposed according to the selected application; unknown registers stay hidden. Expanded heating writes need explicit application **130**; `all` does not enable them. Not every documented writable value has been verified on hardware.

- **S1 filter, menu 5081:** register address unconfirmed.
- Some option codes and OFF encodings are unresolved; unsupported values are not guessed.
- Bus-address changes and multi-field clock writes are not exposed.
- Application **116** menus **6094–6097, 6129, 6173** still need confirmed mappings.
- The heat-curve chart estimates a **design slope**, not necessarily the controller’s live target at every point; it does not invent a formula at the unresolved 40 °C boundary.

Definitions live in [`registers.py`](custom_components/danfoss_ecl110_modbus/registers.py). Hardware notes: [`docs/hardware-verification-2026-09-19.md`](docs/hardware-verification-2026-09-19.md).

## Troubleshooting

| Symptom | Things to check |
| --- | --- |
| **Cannot connect** | Gateway IP/hostname, firewall, TCP port 502, gateway process running |
| **Read test / S1 or schedule failed** | Modbus slave ID, RS485 A/B polarity and termination, shared bus load; disable **schedule** in setup if ECA 110 is not installed |
| **Modbus error from ECL** | Correct slave ID, no duplicate masters, increase **request delay** or **timeout** |
| **Entities unavailable** | Scan interval, gateway logs, pymodbus errors in the Home Assistant log |
| **Climate shows no current temp** | S2 not wired or disabled; setpoint control can still work |
| **Card blank or old UI** | Correct resource URL with `?v=0.7.2`, a single Danfoss ECL110 dashboard resource, browser hard refresh, HA restart after upgrade |
| **Trend shows a few seconds or 1970** | Upgrade to 0.6.2 or newer so history timestamps are read as Unix seconds |
| **Control disabled in card** | Entity disabled on device page; enable after wizard prompt |

Remove passwords and private addresses from logs before posting issues.

## FAQ

**Do I need HACS?** No. Manual install works; HACS is the easiest way to install and update.

**Can Home Assistant replace the ECL thermostat?** No. The integration changes ECL settings; the controller still runs regulation and frost protection.

**Which application should I choose?** Match menu 7000 on the controller. Use `all` only for exploration; pick 130 or 116 for full write support where applicable.

**Does this work without a room sensor (S2)?** Setpoint and modes can work; current room temperature will be unknown.

**Is Danish supported?** Yes. Set Home Assistant or the card `language: da` for Danish labels and help.

## Support and contributing

Report reproducible problems on [GitHub Issues](https://github.com/Juulsen/Danfoss_ecl110/issues) with integration version, application, expected vs actual behavior, and relevant log excerpts.

GitHub Actions run HACS validation, Hassfest, Python tests, and frontend contract checks. They do not replace testing on your own controller — confirm important setting changes on the physical ECL.

<details>
<summary>Development checks and references</summary>

```sh
python -m unittest discover -s tests -v
node --check custom_components/danfoss_ecl110_modbus/frontend/ecl110-card.js
node tests/test_frontend_contracts.cjs
```

Optional browser tests: `node tests/test_card.cjs` (Playwright + Chromium; set `ECL_CHROMIUM_PATH` if needed).

Reference material:

- Application 130 guide: **AQ188586469712en-010801**, software 1.08 onward.
- Application 116 guide: **AQ188586469032en-010701**, software 1.08 onward.
- [Ingramz/ecl110 Modbus map](https://github.com/Ingramz/ecl110), firmware 1.06.

Manuals describe menus; they do not define every Modbus encoding. Firmware differences remain a compatibility factor.

</details>

## License

Original code and documentation are under the [MIT License](LICENSE). Product names and trademarks belong to their respective owners. This license does not grant rights to Danfoss trademarks.
