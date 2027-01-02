# Changelog

All notable changes to **Danfoss ECL110 Modbus** are documented in this file.

The project follows [Semantic Versioning](https://semver.org/). During the pre-1.0 development phase, minor releases can contain substantial changes while the hardware interface is being verified.

## [Unreleased]

- Direct serial RTU transport remains planned.

## [0.7.3] - 2027-01-02

- README: removed outdated screenshots. No code changes.

## [0.7.2] - 2026-12-30

- Hvis dashboardet åbner, mens Home Assistant stadig starter, kan `/ecl110-static/catalog.json` og `help.json` svare 404, før integrationen har registreret stien. Kortet blev stående på `Error: catalog.json: 404` indtil en manuel genindlæsning. Det prøver nu igen med stigende pause, viser **Venter på Home Assistant …** og tegner overblikket, når filerne svarer. Et fejlet script fjernes før næste forsøg. Nyt forsøg sker også, når kortet får et nyt `hass`-objekt, når forbindelsen melder klar, og når siden bliver synlig igen.
- Kortets resource-URL er nu `/ecl110-static/ecl110-card.js?v=0.7.2`. Ret den under **Indstillinger → Dashboards → Ressourcer**, og genindlæs browseren helt. Modbus-adresser, entity_ids og unique_ids er uændrede.

## [0.7.1] - 2026-12-29

- Kortet tegner driftsform, parallelforskydning, indstillinger, alarmer og ugeprogram igen, når Home Assistant opdaterer tilstanden. Plus og minus læser den aktuelle parallelværdi ved klik, så et forældet 0-tal ikke skriver 1 oven i en gemt 5.
- Den hurtige ventillæsning sætter ikke `last_update_success`. Når den fulde scanning er fejlet, springes ventillæsningen over, så gamle værdier ikke ser friske ud.
- Utilgængelige entiteter mister `ecl_device` og `register_key`. Kortet finder dem via entity registry (`platform` og `unique_id`) og husker tidligere fundne id'er, så alarmer og automatisk valg af regulator stadig virker.
- Historik fra `history/history_during_period` er et objekt nøglet på `entity_id`. Kortet læser `Object.entries`, så serierne ikke samles under `undefined`. Formatet er det samme som i Home Assistant 2026.12.
- Kurvekladden nulstilles ved faneskift, efter gem og når den underliggende tilstand ændrer sig, medmindre brugeren er ved at redigere. **Gem i ECL** skriver derfor ikke en forældet hældning eller parallelværdi.
- Efter platformene er sat op, læses alle tilmeldte registre med det samme. Indstillinger bliver ikke utilgængelige indtil næste interval (op til 1 time). Gem af anlægstegningen genindlæser ikke hele integrationen.
- Genkonfigurér opdaterer `scan_interval` i options, så en tidligere gemt værdi ikke overskriver det nye interval. Genindlæsningen sker én gang via update listener.
- README angiver mindste Home Assistant-version **2026.11.0**, samme som `hacs.json`.
- Parallelforskydning vises i °C i kortets aflæsninger, kontroller og vejledning. Intervallet −20 til +20 og Modbus-værdierne er uændrede.
- Betjeningsstriben under Overblik er fjernet. **Driftsform** og **Boost** er rullemenuer i værdikortene, og **Parallelforskydning** har − og + inde i kortet. Skrivningerne er de samme som før: driftsform og boost vælger en option, og plus/minus læser den aktuelle parallelværdi ved klik. **Kredsløb** og de øvrige kort er uændrede. **Udetemp. akk.** er erstattet af **Boost**.
- Værdikortene i tegningen er faste. Editorens valg af felter styrer stadig kun feltvisningen, ikke tegningen. Mangler driftsform, parallelforskydning eller boost, viser kortet en streg og skriver ikke. Tema auto/lys/mørk og mobillayoutets opbygning er uændret; på mobil ligger de samme betjeninger i rækkerne, så funktionerne ikke forsvinder med striben.
- Kortets resource-URL er nu `/ecl110-static/ecl110-card.js?v=0.7.1`. Ret den under **Indstillinger → Dashboards → Ressourcer**, og genindlæs browseren helt. Modbus-adresser, skalering, skrivninger, entity_ids og unique_ids er uændrede.

## [0.7.0] - 2026-12-29

- Ny tegning på fanen **Overblik** i samme stil som Nilan CTS602 0.7.0: et kabinet med brede farvede bånd for frem- og returløb, store temperaturkort, en ringmåler og værdikort.
- Kortet har fået temavalget `theme: auto | light | dark`, også i den visuelle editor. `auto` er standard og følger Home Assistants mørke tilstand; `light` og `dark` låser temaet.
- På skærme under 700 px vises et enklere mobillayout med store temperaturkort, en lille principskitse og grupperede rækker.
- Alle fire udstyrskombinationer (veksler eller direkte tilslutning, 3-vejs eller 2-vejs ventil) tegnes hver for sig.
- Nye værdier i tegningen: motorventil, afvigelse på fremløbet, returgrænse (når ventilestimatet er slået til) og antal alarmer. Kort med alarm markeres med rødt.
- Statuslinjen under tegningen opdateres nu løbende.
- Browsertesten `tests/test_card.cjs` er rettet (forældet etiket og manglende `show_room_temperature`) og dækker nu også tema, kontrast, udstyrsvarianter og alarmer.
- De gamle SVG-filer i `frontend/art/` er fjernet. Tegningen genereres nu i `ecl110-art.js`.
- Kortets resource-URL er nu `/ecl110-static/ecl110-card.js?v=0.7.0`. Ret den under **Indstillinger → Dashboards → Ressourcer**, og genindlæs browseren helt. Modbus- og Python-logikken er uændret.

## [0.6.7] - 2026-12-09

- The startup version line no longer reads `manifest.json` in the event loop. The version comes from `async_get_integration`, which is what Home Assistant already loaded. Diagnostics use the same value. The previous `read_text` logged "Detected blocking call to read_text … manifest.json".
- Setup removes `update` entities that belong to this config entry and have no current description, including a leftover `update.danfoss_ecl_modbus_update`. Rows owned by another config entry are left in place. Removed entity ids are logged. The dashboard card is unchanged, so the resource URL stays `?v=0.6.4`.

## [0.6.6] - 2026-12-09

- The 5 s valve-output loop is cancelled when Home Assistant fires `homeassistant_stop`, and again when the config entry unloads. Entry background tasks are only cancelled at unload, which is after the final-write shutdown stage, so v0.6.5 still logged that `_async_fast_poll_loop` was running. `CancelledError` is re-raised and is not caught by `except Exception`. Startup logs `Danfoss ECL110 Modbus` plus the manifest version at warning, and diagnostics include the same version. The dashboard card is unchanged, so the resource URL stays `?v=0.6.4`.

## [0.6.5] - 2026-12-08

- The 5 s valve-output poll no longer blocks startup or the full scan. It is started with `entry.async_create_background_task` after the first refresh and cancelled on unload. `hass.async_create_task` made bootstrap wait on `_async_fast_poll_loop` until the startup timeout. The poll also no longer calls `async_set_updated_data` or replaces `coordinator.data`: it writes only registers 4100 and 4101 into the current register map. Replacing the map, or restarting the 15 s interval on every 5 s sample, left diagnostics with `last_update_success` true but `register_keys` limited to S1–S4 plus the two valve outputs. A failed fast poll logs a warning once per failure streak. The dashboard card is unchanged, so the resource URL stays `?v=0.6.4`.

## [0.6.4] - 2026-12-08

- Added sensor **Valve position (estimate)** / **Ventilstilling (estimat)**. It integrates the time holding registers 4100 (open) and 4101 (close) stay on between polls and divides by menu 6186, register 11185 (motor travel time). The value is clamped to 0–100 % and stored with RestoreEntity. It stays `unknown` with attribute `calibration: not_yet_calibrated` until one direction has been on without a gap for at least that travel time (an end-stop). It does not start at 50 %, and a restart keeps the last percent. If 11185 cannot be read, the last travel time that was read is used; until one has been read, the percent does not move. Pulses shorter than the poll are still missed, and a gap longer than 60 s is not counted as motor runtime.
- Registers 4100 and 4101 are also binary sensors **Valve opening** / **Valve closing** (`binary_sensor`, raw 1 = on). The existing enum sensors keep their entity ids and history. ON means the triac is driving, not that the valve is fully open, so the binary sensors have no opening/closing device class. Their unique ids end in `_valve_open_signal_binary` and `_valve_close_signal_binary`, which the plant wizard can enable.
- When the scan interval is slower than 5 s, the coordinator reads only 4100 and 4101 every 5 s (one request for the two adjacent registers). That is skipped when the main poll already sampled them within 4 s, and it is not started when the scan interval is already 5 s or faster. The minimum gear pulse (about 200 ms at the factory setting) is still shorter than 5 s.
- The dashboard card no longer starts an estimated valve position at 50 %. It shows the new sensor, or `–` while that sensor is unknown. Card resource and footer version are `0.6.4` (`/ecl110-static/ecl110-card.js?v=0.6.4`).
- Desired flow temperature S3 (register 11229) is enabled by default. An existing entity that was disabled by the integration default is enabled on setup. An entity disabled by the user is left disabled. The 0.1 °C scale is still not in a Danfoss register list; on application 130 the value tracks measured S3 inside the neutral zone.

## [0.6.3] - 2026-12-08

- Climate entity uses the Home Assistant 2026.11 `native_*` temperature properties (`_attr_native_temperature_unit`, `native_current_temperature`, `native_target_temperature`), removing the deprecation warnings that appear on Core 2026.11+ when the climate platform is loaded. Minimum Home Assistant version is 2026.11.0. Installations on an older Core are not offered this update.
- When `schedule_enabled` is false, setup removes this config entry's select registry rows whose unique id contains `_schedule_` and ends in `_select`, and logs the removed entity ids. Day slugs come from the Danish names in `registers.py` (`Mandag`, `Tirsdag`, `Onsdag`, `Torsdag`, `Fredag`, `Lørdag`, `Søndag`). Home Assistant slugify maps `ø` to `o`, so `Lørdag` is `lordag` and `Søndag` is `sondag`. On the device named Teknikrum ECL Comfort 110 Modbus the removed entity ids are:
  - `select.teknikrum_ecl_comfort_110_modbus_mandag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_mandag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_mandag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_mandag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_tirsdag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_tirsdag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_tirsdag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_tirsdag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_onsdag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_onsdag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_onsdag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_onsdag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_torsdag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_torsdag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_torsdag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_torsdag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_fredag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_fredag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_fredag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_fredag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_lordag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_lordag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_lordag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_lordag_stop_2`
  - `select.teknikrum_ecl_comfort_110_modbus_sondag_start_1`
  - `select.teknikrum_ecl_comfort_110_modbus_sondag_stop_1`
  - `select.teknikrum_ecl_comfort_110_modbus_sondag_start_2`
  - `select.teknikrum_ecl_comfort_110_modbus_sondag_stop_2`

  Re-enabling the schedule recreates the selects. Custom names and areas on the removed rows are lost. The dashboard card is unchanged, so the resource URL stays `?v=0.6.2`.
- Added a diagnostics platform that includes config-entry data and options with the gateway host redacted, plus the `schedule_enabled` and `room_temperature_enabled` flags.

## [0.6.2] - 2026-10-23

- History timestamps from `history/history_during_period` (`lu`/`lc`, Unix seconds) are converted to milliseconds, so the trend covers the selected window instead of a few seconds in 1970.
- The history axis is the configured window ending at now. Card options `history_hours` (1, 6, 12 or 24, default 24) and `history_refresh` (seconds, default 60) are in the visual editor. The chart refetches on that cadence and when the page becomes visible.
- Configure → **Aflæsningsinterval** stores `scan_interval` in the config entry options (5–3600 s). The integration reads options before the initial setup value and reloads through the existing update listener. The plant wizard is unchanged and writes nothing new to Modbus.
- Dashboard resource cache query and card version are 0.6.2 (`Juulsen · 0.6.2`).

## [0.6.1] - 2026-10-21

- README images use absolute `raw.githubusercontent.com` URLs so the icon and screenshots render inside HACS.
- Install instructions describe the HACS default list.
- Dashboard resource cache query and card version are 0.6.1. No Modbus or control changes.

## [0.6.0] - 2026-10-07

- Overview uses the locked plant artwork verbatim: landscape from 700 px and the portrait drawing below that. Heat exchanger or direct connection, and the 3-way or 2-way valve, are stacked on the base at 0,0.
- Equipment choices live in the integration options and on the card. They change only the drawing.
- An explicit "off" for those choices is kept when an older stored value is also present.
- Live readings are written into the existing value boxes and updated in place.
- History and heat-curve labels stay at the same size when the card is wide. The degree sign in the chart source is UTF-8.

## [0.5.2] - 2026-10-02

- Added outdoor (°C) and flow (°C) axes, gridlines and tick labels to the heat-curve chart.
- Labelled the current operating point, the calculated flow at the current outdoor temperature, and a legend for the calculated curve versus the actual point. An unsaved slope or parallel shift is a solid preview over a faint saved curve.
- Replaced the unlabelled history ticks with a 24 hour trend: time axis, °C axis, legend with each sensor's name and current value, and a tooltip. The same trend is on Overview.
- Danish numbers in the curve and trend use a decimal comma.

## [0.5.1] - 2026-10-02

- Polished the dashboard card so controls follow the Home Assistant theme, with dark fallbacks when theme variables are missing.
- Switched the card and process diagram to the Home Assistant font variable and a sans-serif stack.
- Replaced the view switch with a compact icon toggle, and the tabs with icons plus full labels.
- Placed parallel shift and boost side by side, stacking them on a narrow column.
- Drew the heat exchanger, valve, sensor badges, desired-flow pill and status dots closer to the approved layout. Danish temperatures use a decimal comma.
- Expanded the diagram viewBox so captions such as "RUM · EKST." stay inside the frame at every width.
- Replaced the README card screenshots with the 0.5.1 renders and added a short Danish summary.
- Declared `pymodbus` as a minimum version so hassfest accepts the requirement.

## [0.5.0] - 2026-10-02

- Redesigned the dashboard card for a narrow column: graphic process diagram and tile overview, curve, schedule, alarms, and admin-only settings and suggestions.
- The diagram follows a plant description (application 130 or 116 and the matching plant types only). Store it in the integration options, or override it on one card.
- Added an options flow and the websocket commands `plant/get`, `plant/set` and `entities/enable`. Disabled entities are enabled only after an explicit admin confirmation.
- Curve edits write slope and parallel displacement only for admins, and only after confirmation. An optional valve position is marked as an estimate from the travel time.
- `desired_s2` and `desired_s3` now use `state_class: measurement` so history graphs can use them.

## [0.4.5] - 2026-09-25

- Added heat-curve parallel displacement (−20 to +20 K) and boost (Off or 1–99%) directly to the dashboard Overview for application 130, alongside operating mode.
- Reused the existing validated number/select writes and readback; no register, scaling, entity-ID or climate changes.
- Added Danish/English guidance explaining that boost configures recovery after setback rather than starting an immediate boost.
- Added frontend regression checks for service routing, application/device isolation and unavailable controls.
- Updated README and frontend cache version to 0.4.5. Heat-curve graphs remain deferred.

## [0.4.4] - 2026-09-23

- Added the Juulsen smart home icon in standard and high resolution.
- Streamlined the README with project badges, a PayPal donation button and HACS submission status.
- No changes to Modbus registers, scaling or control behavior.

## [0.4.3] - 2026-09-23

### Release packaging

- Promoted the frontend and application-130 climate implementation to 0.4.3.
- Added the HACS manifest, local brand icon and automated HACS/Hassfest/test workflows.
- Documented HACS custom-repository installation and a Home Assistant 2026.6.0 minimum for the packaged brand assets.
- The project remains under active testing; inclusion in the HACS default catalog is not implied.

### 0.4.3b2 — climate test build

- Added an application-130 room-heating climate entity, compatible with the native Home Assistant thermostat card.
- Whole-degree target control (10–30 °C), Auto/Heat/Off modes and Auto/Comfort/Setback/Standby presets, with Danish/English names.
- Current temperature comes only from S2; a missing room sensor does not disable setpoint/mode controls.
- Active target from register 11228 is a separate attribute. Off maps to controller standby, retaining possible frost protection.
- Shared coordinator subscriptions include all climate dependencies even when individual sensors are disabled. Existing write locking, validation and readback are reused.
- The owner confirmed 0.4.3b1 works in Home Assistant. Climate behavior still awaits hardware testing; heating-curve graphs remain deferred.
- Validation: 22 Python tests pass, including climate mappings, bounds, missing S2, failure handling, application gating and subscription expansion. Existing Node frontend contracts pass.

### 0.4.3b1 — test build

- Added a Danish/English visual card editor for controller, language, title, layout, density, field selection/order and custom display names.
- Explicit overview configuration now takes priority over legacy browser preferences and travels with the dashboard.
- Overview readings open Home Assistant more-info/history without calling controller services.
- Responsive tile columns use available card width; values align beneath multi-line labels.
- Removed author/version text from the card header and author text from the card picker.
- Retained clearer Danish outdoor, flow, return and desired room temperature labels.
- Blank host for new connections, preserved host for reconfiguration, numeric Modbus device-ID input.
- No register addresses, scaling or write permissions changed. Climate entities and heating-curve plots remain future work.
- Validation: 16 Python unit tests and Node frontend event/configuration/localization contracts pass. Full Playwright visual regression was not run in the build environment because its browser download failed; Home Assistant UI testing is still required.

### Planned

- Hardware verification of all 86 named readable entities
- Confirmed scaling, sign and valid ranges for configuration registers
- Further safe write support only after physical verification
- Additional translations
- HACS metadata, validation workflows and brand assets

## [0.4.2] - 2026-09-20

### Added

- MIT License for the project's original code and documentation.
- License and latest-release badges in the README.
- A clear notice that product names, trademarks and linked third-party reference material are not relicensed by this project.
- README screenshots of the actual overview and weekly schedule card, plus a reproducible frontend preview page.

### Changed

- Integration manifest and dashboard resource version updated to 0.4.2.
- README installation examples updated to the 0.4.2 cache identifier.

### Scope

- No Modbus registers, scaling, write permissions, entity IDs or runtime behaviour changed.

## [0.4.1] - 2026-09-20

### Added

- First public GitHub release of the integration.

- Writable desired room temperature on holding register 11179 for application 130, exposed as a 10–30 °C `number` control in whole-degree steps.
- Danish/English entity names and plain-language help for desired room temperature.
- Desired room temperature appears under Room control and can be selected for the customizable overview.

### Changed

- Register 11228 is now the confirmed active desired S2 room temperature, decoded in tenths of a degree and exposed as a disabled-by-default temperature sensor.
- Register 11179 is no longer unknown; register 11180 remains unknown and hidden.
- Updated README, hardware observations, register counts and dashboard resource version.

### Validation and scope

- Physical display/read observations confirm 21 °C as raw 21/210 and 22 °C as raw 22/220 on registers 11179/11228.
- Register 11179 is source-mapped R/W; the 10–30 °C display range is enforced before FC06 and every write is checked by immediate FC03 readback.
- The first write through Home Assistant remains an installation test.
- All 16 Python tests and the browser regression test pass.

## [0.4.0] - 2026-09-19

### Added

- Overview field selection and ordering using existing HA entities and stable register keys.
- Tiles, list and first-field focus layouts, each with compact, normal or large display size.
- Browser-local preferences scoped to HA user, controller and optional `overview_id`; optional YAML defaults.
- Cancel/default actions, storage-error feedback and responsive layouts based on card width.

### Changed

- Rewrote all 44 setting/schedule help entries in plain Danish and English.
- Explain the purpose and effect of settings, with examples and expandable, localized calculations.
- Removed PDF, manual-page and register-implementation references from help/profile dialogs; preserve source documentation in README.
- Updated README with a Danish quick guide, resource-update steps and overview configuration examples.

### Fixed

- Keep overview readings current while the card has keyboard focus or its layout is being edited.
- Keep an open help dialog intact during incoming HA state updates.

### Validation and scope

- Browser checks cover overview storage, cancellation, user/card separation, live updates, blocked/corrupt storage, DA/EN help and narrow layouts.
- Existing schedule and profile service-call checks and all 15 Python regression tests pass.
- Overview customization sends no HA service calls. Modbus communication, register mappings/scaling, writable ranges and entity IDs are unchanged.
- Verification uses simulated HA data. Installation testing of this version on a real HA instance remains to be done.

## [0.3.0] - 2026-09-19

### Added

- Bundled dashboard card with overview, grouped settings, weekly schedules and suggestions.
- Danish/English manual explanations, formulas and examples in information dialogs.
- Expanded application 130 numeric ranges, signed encoding and register-step validation.
- Source-supported mode, ECA panel and language options; known OFF/numeric controls retain their select IDs.
- Optional seven-day schedule with half-hour choices including 24:00, staged editing and copying to selected days.
- Schedule enablement in the config flow with read checks before activation.
- Previewed floor/radiator starting suggestions limited to slope and knee point.
- Heat-curve design calculator using the application 130 manual formulas.

### Fixed

- Reject 24:30 as an invalid end-of-day time.
- Serialize complete polls against writes to avoid publishing stale pre-write data.
- Check minimum/maximum flow constraints against the controller before writing.

### Scope and validation

- The owner reported the eight 0.2.4 HA write controls working.
- Newly expanded ranges are manual/display-supported, not claimed individually hardware write-tested.
- Unknown addresses, unresolved option/OFF codes, bus-address changes and clock writes remain unavailable.
- Added regression checks for signed values, steps, ranges and schedule times; card browser checks use simulated HA state.
- Real HA/controller testing of this new version is pending. Schedule/profile saves can partially complete on communication failure and report this explicitly.

## [0.2.4] - 2026-09-19

### Added

- Dedicated `number`, `select` and `switch` platforms for eight physically verified settings.
- Numeric controls for display backlight and contrast using their documented ranges.
- Restricted selections for language, room integration time, optimization basis, reference ramp and boost.
- Switch control for automatic daylight saving time.
- Danish and English names and option translations for every new control.

### Safety

- Writes use Modbus function 06 and are serialized with all reads on the shared bus.
- Every successful FC06 acknowledgement is followed immediately by an FC03 readback.
- A write fails when the acknowledgement or readback differs from the requested value.
- Only explicitly whitelisted registers and values can be written; all other registers remain read-only.
- Existing sensor entities and identifiers are preserved.

### Validation

- The eight controls are based on the completed external FC06, FC03, controller-display and restoration tests.
- Local validation covers the write whitelist, register ranges, syntax, translations and write/readback behaviour.

## [0.2.3] - 2026-09-19

### Fixed

- Room integration time (3015) now has the unit seconds, based on the physical display.
- Pump threshold (7078) is named consistently with the display's pump-stop setting.
- Removed misleading blanket OFF-code warnings from settings without a documented OFF option.

### Added

- Text decoding and Danish/English translations for the observed option codes only.
- Follow-up confirmation of 5020 raw 1 = ROOM/RUM and 7198 raw 0 = OFF.
- Verified OFF codes for 3015, 5012, 5013, 5014, 6174 and 7162.
- Six optional OFF/Active state sensors; numeric entities keep their units and identifiers.
- Raw-value observation metadata and a hardware verification report including all 27 unknown-register readings.

### Validation

- Local decoder and sensor contract checks against supplied raw readings, unknown codes, OFF transitions and translations.
- Display/raw evidence from application 130 is recorded separately from untested alternate codes and full ranges.
- User confirmed external FC06 writes, FC03 readback, display values and restoration for eight registers. Positive values for room integration, ramp and boost are included in the decoder tests.
- Home Assistant runtime and controller installation test of this version remain pending. No write support added.

## [0.2.2] - 2026-09-18

### Changed

- Align Danish and English setting names and units with the application 116/130 operating guides.
- Decode signed setback temperatures and signed gain values (tenths), heating curve slope (tenths), seconds, minutes and temperature differences.
- Minimum gear motor pulse uses 20 ms per setting step: 10 means 200 ms.
- Display clock year with the documented year-2000 offset.
- Desired S3 uses inferred 0.1 °C scaling, explicitly pending display confirmation.
- Preserve entity keys/addresses and raw values. Add bilingual descriptions and decoding metadata.
- Unconfirmed OFF sentinels outside numeric ranges show unknown with a decoding note, not a misleading physical value. Enum codes remain raw unless previously mapped.

### Validation

- Local checks of observed values, signed boundaries, pulse scaling, numeric sentinel handling and translation coverage; controller verification pending.
- Read-only operation remains in place. These operating guides document menu semantics, not the Modbus wire format.

## [0.2.1] - 2026-09-18

### Fixed

- Read-only setting sensors now use the diagnostic category. Home Assistant rejected the config category and could not load these entities.
- Existing entity identifiers and enabled states are preserved; no removal or reconfiguration is required.

### Validation

- Python syntax checked and category mapping checked locally.
- Hardware confirmation after installing this patch is pending.

## [0.2.0] - 2026-09-18

### Added

- Complete internal map of 112 addresses from the reverse-engineered ECL110 source
- 85 named registers exposed as read-only Home Assistant test entities
- Complete Danish entity-name translations
- Complete English entity-name translations
- Translated enum states for operating mode, language, ECA selection and on/off signals
- Read-only access to schedules, controller settings, clock values and operating data
- Register metadata attributes for address, access, function code, application and confidence

### Changed

- Only S1-S4 are enabled by default
- Additional entities must be enabled deliberately for staged hardware testing
- Every enabled entity contributes its register to the coordinator polling context
- Named adjacent registers are grouped into bounded Modbus read blocks
- Project version increased from 0.1.1 to 0.2.0

### Removed

- Undocumented `unknown_<address>` entities from the Home Assistant device page
- Continuous polling of unverified addresses

### Safety

- All entities remain read-only even when the source marks the underlying register as writable
- Unknown addresses remain documented internally but cannot be enabled as entities
- Write support remains disabled pending real-hardware verification

## [0.1.1] - 2026-09-18

### Added

- Developer attribution for **Juulsen**
- Separate integration-author and supported-device metadata

### Changed

- Integration display name standardized as **Danfoss ECL110 Modbus**
- Device model represented as **Danfoss ECL Comfort 110**
- Danish, English and base configuration strings aligned
- Config-entry title made independent from the device manufacturer field

## [0.1.0] - 2026-09-18

### Added

- Initial Home Assistant custom integration
- UI-based config flow
- Configurable Modbus TCP host, port and slave ID
- Application selection for 116, 130 or all
- Configurable update interval, timeout and request delay
- Serialized PyModbus TCP client
- Home Assistant data update coordinator
- Conservative contiguous-register block reading
- Initial S1-S4 temperature entities
- Signed 16-bit temperature decoding with 0.1 °C scaling
- Disconnected-sensor handling for raw value 1920
- Danish and English setup translations
- Device and entity metadata
- Initial reverse-engineered ECL110 register definitions

### Tested

- Connection through Modbus TCP gateway
- Configurable ECL110 slave ID
- Reading registers 11200-11203
- Live S1, S3 and S4 temperature values in Home Assistant

## Version links

- [Unreleased](https://github.com/Juulsen/Danfoss_ecl110/compare/v0.2.0...HEAD)
- [0.2.0](https://github.com/Juulsen/Danfoss_ecl110/releases/tag/v0.2.0)
- [0.1.1](https://github.com/Juulsen/Danfoss_ecl110/releases/tag/v0.1.1)
- [0.1.0](https://github.com/Juulsen/Danfoss_ecl110/releases/tag/v0.1.0)

> Release links become active after the corresponding GitHub releases are published.
