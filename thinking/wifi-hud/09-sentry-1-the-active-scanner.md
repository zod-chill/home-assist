# 09 — Sentry 1: The Active Scanner

Device #1 was a room sensor. Sentry 1 is that same brain grown up, put on a mast at the edge of your property, and given three new senses: a wideband RF ear that hears drone control links from a kilometre away, a radar that measures how fast a flying thing's propellers spin, and a microphone that hears the whine before the radar sees it. Its whole job is to watch the sky and the air around the perimeter, decide *what* is out there — drone, bird, or junk — and shout the answer at Sentry 2 (doc 10) over the network. Read [03-device-1-sensor-node.md](03-device-1-sensor-node.md) first; Sentry 1 is device #1 plus hardware, not a new species.

---

## How it works (the 30-second version)

1. Three ears listen all the time: an **RF watch** (passive, no transmit) for Wi-Fi/Bluetooth/drone-link signatures, an **FMCW radar** for range and Doppler of anything that reflects, and a **MEMS microphone** for rotor noise.
2. Every contact gets a bearing, a range (radar), a Doppler spectrum (radar), an RF fingerprint (watch), and an acoustic fingerprint (mic).
3. A fusion rule combines them: *radar contact + RF emitter in the same bearing + propeller-rate micro-Doppler* = **drone**. *Contact + wingbeat only* = **bird**. *Nothing moving* = clutter.
4. Confirmed tracks are streamed to Sentry 2 as UDP packets on port **4211** (port 4210 stays the visualizer's): bearing, elevation, range, class, confidence.
5. Sentry 2 aims its blinding cone at that bearing. Sentry 1 keeps watching and keeps score.

## What "signals" means here (and what it doesn't)

Three layers, all passive except the radar's own chirp:

| Layer | Physics | Sees | Range (honest) |
|-------|---------|------|----------------|
| **RF watch** | The drone's control link and video downlink are real transmitters: 915 MHz (ExpressLRS/TBS Crossfire), 2.4 GHz (DJI OcuSync 2.400–2.4835 GHz, Wi-Fi), 5.8 GHz (OcuSync upper band, analog video). A passive receiver hears them without being heard. | Any emitting drone, and every Wi-Fi/Bluetooth device around | 0.5–2 km for a DJI-class link; 1–3 km for a 1 W 915 MHz control link; ~100 m for a silent (no-RF) drone |
| **Radar (FMCW)** | Send a chirp, listen for the echo. Range from delay, speed from Doppler shift, propeller spin from the micro-Doppler sidebands the blades write into the echo. | Anything that reflects, emitting or not | LD2410/MR60BHA2: ~6 m. IWR6843 on a 250 mm quad (RCS ~0.01 m²): ~15–30 m. Radar is the *close-range* ear; RF is the long-range one |
| **Acoustic** | Rotors are a loud, steady tone: fundamental 100–400 Hz with harmonics to ~4 kHz. Birds are intermittent and higher; wind is low and broadband. | Drones within earshot, day or night | 30–80 m on a quiet night, downwind |

What it is **not**: no camera, no laser, no active illumination you have to aim. The radar chirp is the only thing Sentry 1 transmits, and at milliwatts it is far below the beacon's +20 dBm beam from device #2.

## Parts — the candidate hardware

### Tier A — the $60 porch sentry

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| ESP32-C5 dev board | Wi-Fi/Bluetooth sniffing + CSI + the fusion brain. Same board as device #1 Tier B | $12–18 |
| HLK-LD2410 24 GHz radar | Presence gates to ~6 m, UART out. The cheap "is anything out there" sense | $3 |
| ICS-43434 or INMP441 MEMS mic (I2S breakout) | The acoustic ear; digital out straight to the ESP32 | $4–6 |
| 2.4 GHz omni antenna + u.FL pigtail | The RF watch antenna (sniffs Wi-Fi frames and BT advertisements) | $5–10 |
| QMC5883L compass + MPU6050 IMU board | Bearing reference for the mast, tilt for the elevation angle | $3–5 |
| IP54 project box + mast mount | Keep the rain out, keep the sky in view | $8–12 |
| USB-C supply or 5 V solar tap | Power | $5 |

Total: **~$50–65**. This tier hears *emitting* drones within ~100 m and anything flying within ~6 m. It cannot classify a silent drone at range — that's Tier B's job.

### Tier B — the $150 real sentry

Add to Tier A:

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| RTL-SDR Blog V3 dongle | Wideband watch 500 kHz–1.766 GHz: the 915 MHz control-link band, 433 MHz toys, and everything else down there. (The V4 went EOL in May 2026; the V3 continues at ~$37.95 and covers the same bands minus the upconverter niceties.) | $35–45 |
| 915 MHz collinear antenna | The control-link ear | $8–15 |
| Seeed MR60BHA2 60 GHz radar | Doppler-grade presence: propeller micro-Doppler and hover detection to ~6 m, ESPHome pre-flashed | $27–39 |
| 2.4/5.8 GHz omni (dual-band) | The OcuSync/video ear for the ESP32 side | $8–12 |

Total: **~$140–170**, call it **$150**. Now Sentry 1 hears a 915 MHz control link at ~1 km, sees propeller spin at 6 m, and hears the whine at 50 m.

### Tier C — the $400 classifier

Add to Tier B (swap, don't stack, the radars):

| Part | What it is | Price (approx) |
|------|-----------|----------------|
| HackRF One | Full watch 1 MHz–6 GHz, receive-only for Sentry 1: 915 MHz, 2.4 GHz, and 5.8 GHz drone links on one radio, 20 MHz instantaneous bandwidth | ~$330 |
| TI IWR6843ISK + MMWAVEICBOOST | 60 GHz, 4 GHz bandwidth → ~4 cm resolution, live point cloud. The micro-Doppler classifier: propeller blade-pass frequency comes out clean | $242 (+12-week lead at Digi-Key) |
| 3× M5Stack Unit UWB (DW1000) | Optional: ~10 cm ranging on any tagged object, including a tagged demo drone | ~$25 each |

Total: **~$400–430** on top of nothing (this tier replaces the cheap radars). This is the tier that can look at a contact and say "quadcopter, 220 m, bearing 312°, climbing" with confidence you can hand to Sentry 2.

## Drone vs bird vs clutter — the discrimination rules

Four independent votes. A drone needs at least three.

| Evidence | Drone | Bird | Clutter |
|----------|------|------|---------|
| **Micro-Doppler** (radar) | Propeller blade-pass sidebands at **300–500 Hz** (a 250 mm quad at 10,000–15,000 RPM, 2 blades). Steady, periodic, while the body may hover at near-zero Doppler | Wingbeat at **2–10 Hz** (pigeon ~5, gull ~3). The one liar is the hummingbird (~50 Hz) — but its RCS is tiny and it never station-keeps | Static spectrum; fan/curtain returns sit at 0 Hz with no sidebands |
| **Flight profile** (track history) | Hovers: position holds within ~0.5–1 m, then moves in straight lines with hard corners | Glides and weaves; sinusoidal paths; lands, doesn't hover-stare | Fixed position forever |
| **RF correlation** (watch) | Emits a control link in its bearing — 915 MHz, 2.4 GHz, or 5.8 GHz — for as long as it flies | Emits nothing, ever | Wi-Fi/Bluetooth devices emit, but they're at fixed bearings and never move |
| **Acoustic** (mic) | Steady whine, 100–400 Hz fundamental + harmonics to ~4 kHz, present the whole contact | Intermittent song/chirp, 2–8 kHz, amplitude-modulated | Wind <200 Hz broadband; traffic is low and steady |

The fusion rule, in one line: **RF hit + radar contact at the same bearing + 300–500 Hz micro-Doppler = drone, confidence high.** RF-only = "emitter, probably a phone or a parked drone." Contact + micro-Doppler only = "unknown flyer" (a silent drone — tell Sentry 2 anyway, at lower confidence). Contact + wingbeat only = bird, ignore. Everything else = clutter, learn it into the static map (the same clutter map device #1 already builds).

Honest limits: a 250 mm quad has an RCS of ~0.01 m² — about a pigeon's — so radar alone never settles it; the RF ear and the mic are what settle it. And a drone with its radio off (a camera-only toy) is only "unknown flyer," never "confirmed."

## How the two sentries talk

Sentry 1 publishes a **track stream** over UDP to Sentry 2 on port **4211** — 4210 remains the visualizer's port, exactly as in device #1. Same rules as the visualizer link: same subnet, unicast, JSON, one packet per event.

- **Cadence:** 10 Hz while any track is active; a 0.2 Hz heartbeat when the sky is empty, so Sentry 2 knows the difference between "nothing there" and "Sentry 1 died."
- **Payload:**

```json
{
  "t": 1767225600.456,
  "sentry": 1,
  "status": "ok",
  "tracks": [
    {
      "id": 7,
      "cls": "drone",
      "conf": 0.92,
      "bearing_deg": 312,
      "elev_deg": 18,
      "range_m": 220,
      "vrad_ms": 1.4,
      "band": "2.4G",
      "age_ms": 120
    }
  ]
}
```

- **Acknowledgement:** Sentry 2 answers every track packet with `{"sentry":2,"ack":7}`. Sentry 1 re-sends unacknowledged tracks for 3 s, then flags `status:"deaf"` on its own heartbeat so the visualizer knows Sentry 2 has gone quiet.
- **Latency budget:** detection → packet ≤ 100 ms; packet → Sentry 2's first burst ≤ 1.5 s for a target already near the cone axis (slew + interlock, see doc 10). A full 180° re-aim takes up to ~3 s and is the one case that misses the budget.
- **Fallback:** if Sentry 1 dies, Sentry 2 drops to its own LD2410 + compass as a last-resort trigger (doc 10, interlocks section) — deaf but not blind.

## Build order (do not skip steps)

1. Tier A on the desk: ESP32-C5 + LD2410 + mic. Confirm the UDP heartbeat reaches a laptop (`nc -u -l 4211`) before anything goes outside.
2. Wave a phone around: watch the RF watch light up its MAC, watch the radar gates flip. Learn what *your* clutter looks like.
3. Move to the mast, 2–3 m up, clear sky view. Calibrate the compass against the beacon from device #2 at a known bearing.
4. Tier B: add the RTL-SDR + 915 MHz collinear. Fly a $50 toy quad and watch the control link appear in the watch at 200 m, the micro-Doppler at 6 m, the whine at 40 m.
5. Only then Tier C: HackRF watch + IWR6843 point cloud. Now classify a real DJI-class drone and hand Sentry 2 a track it can trust.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| RF watch sees nothing | Check the antenna band first (a 2.4 GHz omni is deaf at 915 MHz); check the RTL-SDR is claimed by the scanner process, not by another app |
| Radar contact but no micro-Doppler | Target is too far for the radar's RCS budget — that's normal past ~15 m on a quad; trust the RF ear for range, the radar for spin |
| Birds classified as drones | Your threshold is too low: require 300–500 Hz sidebands, not just "something moving"; re-learn the empty-sky baseline every week (leaves, insects) |
| Bearing drifts over hours | The compass is next to the mast's steel; move it 30 cm up the mast or calibrate against the beacon again |
| UDP heartbeats stop but Sentry 1 is alive | Same-subnet rule; unicast not broadcast; check the box's WiFi power save — disable it on the sentry, it sleeps between beacons otherwise |
| Mic hears only wind | High-pass at 80 Hz in firmware; the whine lives at 100–400 Hz, wind energy is below |

Next: [10-sentry-2-the-blinding-cone.md](10-sentry-2-the-blinding-cone.md) — the directional jammer that waits for Sentry 1's track, aims its horn, and fires the cone.