# 04 — Device 2: The Directional Beacon Emitter

Your sensor node needs waves to listen to. In your house, the router supplies them. In a garage, a tent, a dark room, or a demo space, nothing does — so you build a **beacon**: a small transmitter that fires a *focused* beam of WiFi into the empty space, the way a film camera's lens hood shapes light. You pointed out the film-camera analogy yourself; it's exactly right, and this doc builds it literally.

---

## How it works (the 30-second version)

1. An ESP32 (or any cheap WiFi board) transmits standard WiFi frames on a chosen channel.
2. Instead of a floppy little "rabbit ear" antenna that sprays power everywhere, the RF port connects to a **directional antenna** — a patch, a Yagi, or a horn.
3. The directional antenna takes the same few hundred milliwatts and squeezes them into a cone, typically 30–60° wide for a patch, 20–30° for a Yagi, 10–15° for a horn.
4. A **shield hood** (metal, like the camera's lens hood) blocks the back and sides so the beam only goes where you aim it.
5. The sensor node (device #1) hears this beacon loudly and cleanly, even in a room with no router — and because the beacon is directional, the *bearing* from beacon to sensor is also known.

## Why a beacon at all? (the real reasons)

- **CSI needs a known transmitter.** Your own beacon = known position, known channel, known timing → far better motion detection than borrowing a neighbor's router.
- **Coverage where there's no WiFi.** Basement, garage, field demo, dark room.
- **Two beacons = localization.** Two known transmitters + one receiver = the receiver's position can be triangulated from signal strengths (later, with UWB, exactly).
- **It's the illuminator for the whole project.** Everything in device #1 listens to *something*. Make it yours.

---

## The antenna choices (this is the whole device, really)

| Antenna | Gain | Beamwidth | Price | Best for |
|---------|------|-----------|-------|----------|
| Patch (PCB, square) | 6–9 dBi | 60–90° | $8–15 | Flat mounting, wide-ish room coverage |
| PCB Yagi (5–8 element) | 10–14 dBi | 25–40° | $10–25 | Room-scale direction finding + beam |
| Cantenna (coffee can + dipole) | ~9–12 dBi | ~50° | $0 (MacGyver!) | First prototype, literally a can |
| Horn (aluminum duct or printed) | 15–20 dBi | 10–20° | $0 DIY / $30–60 buy | Long throw, the "blinding beam" of device #4 |

**The cantenna** deserves its own paragraph because it's the perfect first build: take an empty coffee can (or Pringles can), center a bare ~2.45 cm (λ/4 × ~1.9) copper wire or a stripped coax center conductor through the middle at the right depth, solder the coax shield to the can, attach an N-wall plate. Gain ~9–12 dBi, beamwidth ~50°. It looks like a joke and works like a real directional antenna. Search "cantenna 2.4GHz plans" for three free diagrams.

**Gain math you'll actually use:** the beacon transmits at +20 dBm (100 mW, typical ESP32 max). With a 12 dBi Yagi, effective radiated power in the beam = +32 dBm ≈ 1.6 W equivalent. At 10 m that's still a strong −40 dBm at the sensor. Plenty.

## The "film camera hood" (shielding)

A lens hood blocks stray light so only the lens's view reaches the film. Your RF hood does the same:

- A cylinder or cone of aluminum (kitchen foil over cardboard, or a section of aluminum ducting) around the antenna, extending ~1–2 wavelengths (12–25 cm at 2.4 GHz) beyond the radiating element.
- It kills back lobes and side slop, so the beam is cleaner and the sensor isn't confused by reflections off the table.
- Ground the hood to the antenna's shield (connect to coax braid) or it becomes a resonant nuisance rather than a baffle.

```
        beam out  ===>
   +---------------------------+
   |  [horn or Yagi]           |
   |   ^ radiating element     |
   |   |                       |
   |  coax (shield to hood)    |
   +---------------------------+
   |                           |
   |   aluminum hood / shield  |
   |   (blocks back & sides)   |
   +---------------------------+
        [ESP32 +20 dBm]
```

---

## Build tiers

### Tier A — the $15 cantenna beacon

| Part | Price |
|------|-------|
| ESP32 dev board (any WiFi one; C5/S3 ideal) | $8–15 |
| Coffee can + coax + solder | $0–5 |
| USB supply | $5 |

Firmware: ESP-IDF `esp_wifi` in TX mode, or Arduino `WiFi.begin()` + a raw-frame transmitter, or simplest of all: flash it as a normal client and let it ping/UDP-broadcast at 10 Hz. Even a plain "I'm here" UDP packet every 100 ms is enough for the sensor's baseline logic.

### Tier B — the Yagi beacon (~$50)

| Part | What | Price |
|------|------|-------|
| ESP32-C5 board | Transmitter, dual-band | $12–18 |
| 2.4 GHz PCB Yagi, 10–14 dBi | The beam | $10–25 |
| RP-SMA pigtail + u.FL wire | Board → antenna | $5 |
| Aluminum duct section (10 cm) | The hood | $5 |
| Project enclosure + mount | Aim it | $8 |
| USB supply | Power | $5 |

Total: **~$50**.

### Tier C — the horn beacon (~$90)

Add a 15–20 dBi horn (aluminum ducting flared, or a bought waveguide horn) and a small servo pan/tilt mount so the beam can be swept and the bearing logged. This same horn is the emitter head for device #4's blinding cone — build it once, use it twice.

---

## Schematic & wiring

```
 +---------+   u.FL    +---------+   SMA    +----------+
 | ESP32   |---------->| shield  |----------| Yagi /   |
 | C5      |  RF trace | braid   |          | horn     |
 +---------+           +---------+          +----+-----+
   | 3v3                                   aluminum
   | VCC                                   hood
   +-- 5V from USB supply                  |
                                           v
                                      (beam out)
```

| Connection | From | To |
|------------|------|----|
| RF | ESP32 u.FL / IPEX pad | Pigtail center pin |
| Shield | Pigtail braid | Antenna ground + hood (single point) |
| Power | USB 5V | ESP32 5V pin |
| Control (Tier C) | ESP32 GPIO | Servo pan/tilt signal |

## Aiming procedure

1. Put the sensor node (device #1) at the far edge of the desired coverage zone.
2. Point the beacon roughly at it; log RSSI.
3. Sweep in 10° steps; note the peak. That peak axis is your beam.
4. Mark the mount. Done — the room is now "lit" for CSI.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Sensor hears nothing | Check channel match (beacon and sensor must share the channel); check the u.FL connector is actually seated — they pop off easily |
| Beam seems weak | The hood must extend past the element and be grounded to the braid; a hood that floats does nothing |
| ESP32 browns out on TX | Transmits draw burst current; use a proper 5V/1A supply, not a laptop port through a thin cable |
| Neighbor complains | You're at +20 dBm into 12 dBi — that's a real beam. Lower duty cycle or power to +14 dBm if the room is small |

Next: [05-device-3-visualizer.md](05-device-3-visualizer.md) — the screen and glasses that show the picture.