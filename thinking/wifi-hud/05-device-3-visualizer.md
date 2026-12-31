# 05 — Device 3: The Visualizer (Handheld Now, Glasses Later)

The DISSEMINATE step of the SIGINT pipeline. It receives UDP packets from the sensor node (device #1) and draws the world: motion blobs, presence, bearing, breathing rate — first on a handheld screen, later on glasses, and eventually the "see through wall" overlay you imagined.

---

## The architecture (one picture)

```
 [Sensor node #1] --UDP/WiFi--> [Visualizer] --> [Screen or glasses]
   motion, radar, bearing         draws it
```

The visualizer is deliberately dumb about physics and smart about drawing: it takes events ("motion 0.87 at bearing 212°, range 3.2 m") and turns them into pixels. All the hard radio work happened in device #1.

---

## Tier A — the handheld first (~$60)

Two options; pick by temperament:

### Option 1: standalone ESP32 screen (no computer)

| Part | What | Price |
|------|------|-------|
| ESP32-S3 dev board with PSRAM | Drives a display + reads WiFi | $10–18 |
| 2.8" or 3.5" ILI9341 TFT (SPI) | The screen | $8–14 |
| Battery + charging board (or USB pack) | Portable power | $8–12 |
| Enclosure / handheld grip | 3D print or project case | $5–10 |

Firmware: join the sensor's WiFi (or its own AP), listen on the UDP port, draw a top-down 2D map: room rectangle, sensor icon, beacon icon, motion blobs as circles sized by score, bearing needle, radar range arc. LVGL or bare `TFT_eSPI` both work. This fits in a jacket pocket and costs less than a pizza.

### Option 2: Raspberry Pi + touchscreen (more drawing power)

| Part | What | Price |
|------|------|-------|
| Raspberry Pi Zero 2 W (or Pi 4/5) | Draws 3D point clouds comfortably | $15–60 |
| 3.5–7" touchscreen | The screen | $15–40 |
| Power supply + case | | $12 |

Software: a small Python (Pygame/PySide) or web app that renders the same events, plus the IWR6843 point cloud in 3D if you have Tier C radar. The Pi is the right choice the moment you want the real 3D picture.

**What Tier A shows you:** a live 2D "radar sweep" style map. Motion appears as a glowing blob that moves. Presence shows as a ring at the radar's measured range. Bearing shows as a needle. This is already more than most commercial WiFi sensing products show you.

---

## Tier B — the glasses (~$399 + effort)

You want to *wear* it. Honest options, cheapest first:

| Option | What you get | Price | Verdict |
|--------|--------------|-------|---------|
| **Brilliant Labs Monocle** | 640×400 micro-OLED, 20° FOV, 15 g, one eye. Discontinued but sold; SDK exists | $349 | The pragmatic buy. Draw your motion map into its SDK; it's a real display, not a toy |
| **Brilliant Labs Halo** | Same family, newer, full color waveguide | $399 | The current pick if Monocle stock dries up |
| **DIY micro-OLED + ESP32 + lens** | A single eye-piece strapped to frames | $40–80 parts | Fiddly optics; do it only after the Monocle path works, as a learning build |
| **Phone-in-pocket + BT earbud audio** | "Motion left, 3 m" spoken alerts | $0 extra | The honest MVP of "glasses" — audio first, visuals later |

**What the glasses show:** the same event stream, rendered small: a bearing arrow, a motion blip, a breathing-rate number. 20° FOV means you see a symbol in the corner of vision, not a full 3D room. The full 3D point cloud lives on the handheld or a phone; the glasses are the *alert* layer. That's the right division of labor and it's how real HUDs work.

**"See through wall" on glasses:** the honest version is an overlay — the wall is drawn as a dashed line, and the motion blob is drawn *at its true position behind the wall*, with a label ("motion, 3.2 m, behind N wall"). You're not seeing through the wall; you're seeing a radio picture registered onto the floor plan. That's the achievable, demo-able version of your vision.

---

## The rendering pipeline (same for all tiers)

```
UDP packet (100 ms)
   → event queue
   → state: room model (walls, sensor pos, beacon pos)
   → render layer 1: static map (walls, furniture)
   → render layer 2: dynamic (motion blobs, radar arc, bearing needle)
   → render layer 3: text (breath rpm, distance, alarm)
   → screen / glasses
```

Keep the room model simple: a rectangle per room, drawn once, with the sensor and beacon at known coordinates. Every dynamic event is drawn relative to it. When the IWR6843 point cloud arrives (Tier C radar), layer 2 becomes a real 3D scatter you can rotate.

## Build order

1. UDP listener on a laptop; print events. (10 minutes, proves the link)
2. ESP32 + 2.8" TFT: 2D map with motion blobs. (a weekend)
3. Raspberry Pi + touch screen: add radar arc + bearing needle. (a weekend)
4. Monocle/Halo: port the alert layer to its SDK. (a week, SDK learning curve)
5. Only then: DIY optics, 3D point cloud rendering, AR registration.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| No UDP packets | Sensor and visualizer on same subnet; check the port; `nc -u -l 4210` on the Pi proves the link before any drawing code |
| Screen flickers on ESP32 | Display + WiFi both pull current; use a beefy supply and lower SPI clock if needed |
| Monocle SDK rejects your app | It's a closed-ish ecosystem; follow their quickstart exactly, side-load via their tool, and check the firmware version matches the SDK |
| Blobs lag behind real motion | 100 ms packet rate + 30 fps render = ~150 ms latency. Acceptable for presence; for fast gestures drop the packet rate to 50 ms |

Next: [06-device-4-jammer.md](06-device-4-jammer.md) — the blinder. Read the legal section before you buy anything.