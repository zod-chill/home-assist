# 03 — Device 1: The Sensor Node

The brain of the project. It listens to WiFi waves, watches radar echoes, figures out where things are and whether they move, and streams the picture to your visualizer. This doc gives you three build tiers: **Phase 0 ($25, one weekend)**, **Phase 1 (~$75, the real thing)**, and **Phase 1+ (~$320, point-cloud radar + exact localization)**.

---

## How it works (the 30-second version)

1. A WiFi router (or your beacon from device #2) constantly fills the room with 2.4 GHz waves.
2. The ESP32 receives those waves and extracts **CSI** — amplitude + phase of 64 subcarriers, hundreds of times a second.
3. Software compares each new CSI snapshot against a "quiet room" baseline. When the pattern jitters → motion. When it stops → still. The *direction* of the jitter, across antennas, hints where.
4. A radar module (optional tier) adds range: "the moving thing is 3.2 m away, moving 0.8 m/s."
5. Results are packed into small UDP packets and sent to the visualizer (device #3), which draws them.

---

## Tier A — Phase 0: the $25 learning build

**Goal:** see motion appear on a serial monitor / Home Assistant within one weekend.

### Parts

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| ESP32-S3 or ESP32-C6 dev board | The radio + computer. CSI-capable. | $8–15 |
| USB-C cable | Power + serial console | $3 (or have one) |
| Any 2.4 GHz WiFi router | The illuminator — your home router is fine | $0 |
| *(optional)* HLK-LD2410 24 GHz radar | $3 presence sensor, UART out | $3 |

Total: **~$11–18** (or ~$15–21 with the radar).

### How to build it

No soldering. Flash firmware, power over USB, done.

```
 [Router] ~~~~ 2.4 GHz waves ~~~~> [ESP32 antenna]
                                        |
                                   ESP32-S3/C6
                                   (CSI engine)
                                        |
                              USB serial / WiFi UDP
                                        v
                          [Your laptop: motion score]
```

### Firmware path (easiest first)

1. **ESPectre** (github.com/adafruit/espectre) — ESPHome-based, Home Assistant native, has a pre-built motion pipeline (gain lock → AGC/FFT → variance → motion score). Flash it, point it at your router, watch the motion binary sensor flip.
2. **ESP-IDF CSI example** — `esp_wifi_set_csi_config()` + `wifi_csi_info_t` callback gives you raw per-subcarrier complex numbers (2 bytes each: imaginary first, then real; LLTF / HT-LTF / STBC-HT-LTF formats). Use this when you want your own algorithms.
3. **Espressif `esp_wifi_sensing` component** — ready-made motion/presence state machines on top of CSI.

### What you'll see

- Motion score 0–100 as you wave your hand 1–5 m from the board.
- With the LD2410 wired to a GPIO/UART: "presence: yes, distance gate 3."

### LD2410 wiring (if you add it)

| LD2410 pin | ESP32 pin |
|------------|-----------|
| VCC (5V) | 5V / VIN |
| GND | GND |
| TX | GPIO 16 (ESP32 RX2) |
| RX | GPIO 17 (ESP32 TX2) |

The LD2410 speaks simple UART frames: target status + energy per distance gate. Parse them into the same motion event stream.

---

## Tier B — Phase 1: the real sensor node (~$75)

**Goal:** multiple sensing modalities fused: CSI motion + 60 GHz presence/breathing + directional source finding.

### Parts

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| ESP32-C5 dev board | Dual-band (2.4 + 5 GHz) WiFi 6, CSI-capable, the best all-round pick | $12–18 |
| Seeed MR60BHA2 | 60 GHz mmWave: static presence to 6 m, breathing/heartbeat to 1.5 m, XIAO ESP32-C6 brain, ESPHome pre-flashed | $27–39 |
| 2.4 GHz PCB Yagi antenna | Directional finder for the source-locating mode | $10–25 |
| RP-SMA pigtail + u.FL cable | Connect the Yagi to the board | $5 |
| 3D-printed or project-box enclosure | Keep it off the floor, aimed at the room | $5–10 |
| USB-C supply | Power | $5 |

Total: **~$65–100**, call it **$75**.

### How the directional finder works

Mount the Yagi on a lazy-Susan / servo turntable (or just rotate it by hand and log). The Yagi's beamwidth is ~30–60°; sweep 360°, record RSSI (and CSI amplitude) per angle, and the loudest sector = bearing to the WiFi source (or to the strongest reflector). Accuracy ±5–15° after calibration. This is "ELINT by hand" and it's genuinely satisfying.

Upgrade path: two Yagis + an ESP32 with two ADC inputs → phase interferometry → bearing without moving anything. That's the research-grade version; do it only after the manual sweep works.

### System schematic

```
                 2.4/5 GHz waves
   [Router or Beacon #2] ~~~~~~~~~~~~~~~~~~\
                                            v
                                 +-------------------+
                                 |   ESP32-C5       |
   [Yagi antenna] --SMA-->-------|  WiFi front end  |
   (bearing mode)                |  CSI engine      |
                                 +--------+--------+
                                          | UART/I2C
                                 +--------v--------+
                                 |  MR60BHA2       |
                                 |  60 GHz radar   |
                                 |  presence+breathe|
                                 +--------+--------+
                                          |
                                 ESP32-C5 fuses:
                                 motion | presence |
                                 bearing | breath rate
                                          |
                                    WiFi UDP out
                                          v
                                   [Visualizer #3]
```

### Data format on the wire

One UDP packet per 100 ms to the visualizer:

```json
{
  "t": 1735488000.123,
  "csi_motion": 0.87,
  "radar": {"presence": 1, "range_m": 3.2, "breath_rpm": 14},
  "bearing_deg": 212,
  "rssi": -47
}
```

### Firmware plan

- ESP-IDF (or Arduino) on the C5: CSI capture task + radar UART parser + UDP sender.
- Baseline learning: record 30 s of "empty room" CSI, keep mean + variance per subcarrier; motion score = normalized deviation.
- ESPectre's pipeline is a good reference implementation to copy from.

---

## Tier C — Phase 1+: point cloud + exact coordinates (~$320)

**Goal:** the "3D plane" vision — a live point cloud of the room, plus centimeter-accurate tags.

### Add to Tier B

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| TI IWR6843ISK + MMWAVEICBOOST | 60 GHz radar, 3TX/4RX, 4 GHz bandwidth → ~4 cm resolution, live point cloud over USB | $242 (board) + boost if wanted |
| 3× M5Stack Unit UWB (DW1000) or similar | UWB anchors for ~10 cm ranging; 3+ for 2D position | ~$25 each = $75 |
| USB hub + powered | IWR6843 pulls real power | $15 |

Total: **~$330–350** on top of Tier B.

### How the point cloud works

The IWR6843 sweeps a chirp, listens for echoes, and outputs a stream of (x, y, z, velocity) points — hundreds per frame. A person in the room shows up as a moving cluster of points at their range and angle. Feed that cluster stream to the visualizer and draw it in 3D. This is the closest hobbyist gets to "seeing through the wall in 3D" — though note 60 GHz is line-of-sight: the radar sees the room it's in, not the room next door. CSI (2.4 GHz) covers through-wall; radar covers 3D detail. **Fuse both**: CSI says "someone moved behind the wall," radar says "and here's their exact shape in this room."

### UWB localization

Three anchors at known positions + one tag on the object of interest → trilateration → ~10 cm coordinates. The M5Stack Unit UWB does two-way ranging on-board and outputs position over its Grove/UART port. Put anchors in three corners of the room, tag on the person/pet/device.

---

## Build order (do not skip steps)

1. Flash ESPectre on a cheap ESP32, confirm motion detection through one wall. (Phase 0)
2. Add the LD2410, confirm range gating. (Phase 0)
3. Move to ESP32-C5 + MR60BHA2, fuse the streams, send UDP. (Phase 1)
4. Add the Yagi, do a manual bearing sweep, calibrate. (Phase 1)
5. Only then: IWR6843 point cloud and UWB anchors. (Phase 1+)

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| CSI never arrives | Check the board supports CSI (ESP32/S2/S3/C3/C5/C6 yes); enable CSI in `esp_wifi_set_csi_config()`; 20 MHz channel only for the classic 64-subcarrier layout |
| Motion always on | Fan/curtains/pet nearby; re-learn the empty-room baseline; raise the variance threshold |
| MR60BHA2 not detected | It's a XIAO-ESP32-C6 board — check UART pins and 5V power; ESPHome pre-flashed means you can also just read its Home Assistant entity |
| Bearing is random | Calibrate: sweep a known source (your beacon) and build the antenna pattern table first |
| UDP packets lost | Visualizer and sensor on same subnet; use unicast, not broadcast; 100 ms cadence is safe on home WiFi |

Next: [04-device-2-beacon-emitter.md](04-device-2-beacon-emitter.md) — the "film camera with a hood" that feeds this sensor where no WiFi exists.