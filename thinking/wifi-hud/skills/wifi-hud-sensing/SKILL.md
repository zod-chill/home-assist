---
name: wifi-hud-sensing
description: Build, test, and iterate WiFi/wave sensing prototypes for the wifi-hud project — ESP32 CSI capture, radar modules (LD2410, MR60BHA2, IWR6843), direction finding, and the sensor→visualizer data link. Use when wiring, flashing, debugging, or extending any sensing hardware in this project.
---

# WiFi-HUD Sensing Prototype Skill

You are helping build the sensor side of the wifi-hud project. The full context lives in `wifi-hud/` — read `01-sigint-and-waves-primer.md` for theory and `03-device-1-sensor-node.md` for the build tiers before changing any hardware or firmware.

## Project facts you must respect

- **CSI-capable boards:** ESP32, ESP32-S2, ESP32-S3, ESP32-C3, ESP32-C5, ESP32-C6. The C5 is the recommended sensor node (dual-band, WiFi 6).
- **CSI data format:** per-subcarrier complex values, 2 bytes each — imaginary first, then real. Symbols: LLTF (legacy 20 MHz), HT-LTF, STBC-HT-LTF. Configure with `esp_wifi_set_csi_config()`; results arrive in `wifi_csi_info_t`.
- **Ready-made pipelines:** ESPectre (ESPHome/Home Assistant, ~97% motion accuracy at 3–8 m) and the Espressif `esp_wifi_sensing` component (motion/presence state machines). Prefer these over hand-rolled DSP until the hand-rolled version is justified.
- **Radar modules:** HLK-LD2410 (24 GHz, ~$3, UART presence + distance gates), Seeed MR60BHA2 (60 GHz, $27–39, presence to 6 m, breathing to 1.5 m, XIAO ESP32-C6, ESPHome pre-flashed), TI IWR6843ISK ($242, live point cloud over USB, ~4 cm resolution).
- **Wire protocol:** sensor → visualizer is UDP, one JSON packet per 100 ms: `{t, csi_motion, radar{presence, range_m, breath_rpm}, bearing_deg, rssi}`.

## Workflow for any sensing task

1. **Locate the tier.** Phase 0 (ESP32 + ESPectre), Phase 1 (C5 + MR60BHA2 + Yagi), Phase 1+ (IWR6843 + UWB). Never add Phase 1+ complexity to a Phase 0 problem.
2. **Reproduce before changing.** Run the current firmware, capture output (serial log or UDP packets), confirm the baseline behavior.
3. **Change one thing.** One antenna, one threshold, one module. Two changes at once makes debugging a coin flip.
4. **Measure against the success criterion** in `07-feasibility-and-roadmap.md` for that phase.
5. **Record the result** in a `wifi-hud/notes/` file: date, change, measurement, verdict.

## Debugging recipes

| Symptom | First moves |
|---------|-------------|
| No CSI callbacks | Board supports CSI? CSI enabled in config? 20 MHz channel? |
| Motion always fires | Re-learn empty-room baseline; check fan/curtains/pet; raise variance threshold |
| Radar silent | UART pins (LD2410: TX→GPIO16, RX→GPIO17), 5V power, MR60BHA2 is a XIAO board — check its entity in ESPHome first |
| Bearing random | Calibrate with a known source (the beacon) and build the antenna pattern table before trusting angles |
| UDP lost | Same subnet, unicast not broadcast, `nc -u -l 4210` to prove the link before drawing code |

## Rules

- Keep firmware in `wifi-hud/firmware/<device>/` with a README stating board, framework, and flash command.
- Never claim a detection works until it survives 10 minutes of live testing with a real person moving.
- When a hypothesis fails, write it down in the notes file with the measurement that killed it. Failed hypotheses are project data.