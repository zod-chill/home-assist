# 10 — Sentry 2: The Blinding Cone

Device #4 was a jammer you pointed by hand. Sentry 2 is that same blinder grown a spine: it never sprays noise at the world. It listens for Sentry 1's track stream on port 4211, slews a horn antenna to the reported bearing and elevation, checks a stack of interlocks, and fires a measured burst of noise into a cone 10–20° wide — exactly where the drone is, and nowhere else. Read [06-device-4-jammer.md](06-device-4-jammer.md) first; the physics and the law there still govern everything here. The horn head is the same one from device #2's Tier C — now it's used three times: beacon, blinder, sentry.

---

## How it works (the 30-second version)

1. Sentry 1 streams tracks over UDP (port 4211). A track says: *drone, confidence 0.92, bearing 312°, elevation 18°, range 220 m, radio on 2.4 GHz.*
2. Sentry 2's state machine goes IDLE → TRACK-HEARD → SLEWING. Pan/tilt servos swing the horn onto the bearing in under a second for targets near the axis.
3. Interlocks all must pass: master key on, dead-man held, target inside the cone, confidence > 0.8, track age < 2 s, PA temperature and current healthy, VSWR good.
4. Sentry 2 fires a burst — 5 s, on the band Sentry 1 actually saw the drone emitting (listen-first, never barrage the whole world) — through 1 W of RF into the 15 dBi horn.
5. Then REST: 25 s of silence, hardware-timed, while Sentry 1 keeps scoring the hit. Repeat until the track is gone.

## The aiming head

The cone is the antenna's beamwidth, and beamwidth is gain: a horn at 15–20 dBi gives 10–20° (the same table as device #2 — patch 60–90°, Yagi 25–40°, horn 10–20°). Narrower cone = more gain = longer reach, but you have to be aiming well.

**Cone footprint** (diameter of the blinded zone at range, full beamwidth):

| Beamwidth | 50 m | 100 m | 200 m |
|-----------|------|-------|-------|
| 10° (20 dBi horn) | 8.7 m | 17.6 m | 35.3 m |
| 15° (15 dBi horn) | 13.3 m | 26.6 m | 53.3 m |
| 20° (Yagi-class) | 17.8 m | 35.8 m | 71.7 m |

At 100 m with a 15° horn you blind a patch of sky ~27 m across. A drone anywhere in that patch dies; a drone 30 m to the side never knew. That is the honest forcefield: a cone, not a dome (doc 06, section 1).

**The gimbal.** Two options, both cheap:

| Option | How | Price | Best for |
|--------|-----|-------|----------|
| Servo pan/tilt | Two MG996R metal-gear servos (pan on a lazy-Susan bearing, tilt on a printed bracket), driven by the sentry's ESP32 | $12–20 | Tier A/B; ~60°/s, holds position under its own weight |
| Stepper gimbal | NEMA17 + AS5600 magnetic encoder + A4988 driver, continuous rotation with absolute feedback | $10–16 | Tier C; slower (~30°/s) but repeatable to ±0.5° and never strips a gear |

Either way the encoder/compass gives you the cone's true bearing, so "am I on target" is measured, not assumed.

## Power and frequency bands

**Which bands.** Sentry 2 jams the band Sentry 1's watch saw the drone on — the listen-first rule. The candidate list:

| Band | What lives there | Typical drone link power |
|------|------------------|--------------------------|
| 915 MHz (902–928 ISM) | ExpressLRS / TBS Crossfire control links | 100 mW–1 W (20–30 dBm) |
| 2.4 GHz (2.400–2.4835) | DJI OcuSync control+video, Wi-Fi drones | up to 25.5 dBm EIRP (FCC) |
| 5.8 GHz (5.725–5.850) | OcuSync upper band, analog video downlinks | up to 25.5 dBm EIRP |

**The power chain.** The HackRF's own output (~+10 dBm) or an ESP32 noise source (+20 dBm) is not enough to reach a kilometre; you amplify:

```
 [noise source]--SMA-->[RF2126 PA, 1 W]--SMA-->[coupler+attenuator]--SMA-->[horn 15 dBi]
   HackRF or              400–2700 MHz           VSWR foldback,          blinding cone
   ESP32 +20 dBm          30 dBm out             duty-cycle kill         10–20° wide
   ($0–15)                ($8–22)                ($5)                    ($30–60)
```

The RF2126 module covers 400–2700 MHz, so one PA serves both the 915 MHz and 2.4 GHz bands — swap antennas or use a diplexer. 5.8 GHz needs its own small PA branch ($10–20) if you want to blind video downlinks too.

**EIRP and reach, worked.** 1 W = 30 dBm into a 15 dBi horn = **45 dBm EIRP** (~32 W equivalent) in the beam. Against a DJI-class drone (link EIRP 25.5 dBm, ~2 dBi antenna) at 2.4 GHz:

| Range | Path loss | Signal at drone | Jam at drone | J/S | Verdict |
|-------|-----------|-----------------|--------------|-----|---------|
| 100 m | 80 dB | −52.5 dBm | −35 dBm | **17.5 dB** | Link dead (kill threshold ~10 dB) |
| 200 m | 86 dB | −58.5 dBm | −41 dBm | **17.5 dB** | Still dead |
| 300 m | 90 dB | −62.5 dBm | −45 dBm | **17.5 dB** | Marginal — above 10 dB but the link starts fighting back |

Wait — path loss grows with range but so does the jam's advantage being constant… the honest reading: J/S falls 6 dB per doubling of range, so 1 W + 15 dBi holds a DJI-class link down to **~150–200 m** in the cone, and a 100 mW toy quad (EIRP ~10 dBm) out to **~400 m**. Beyond that you need either the 20 dBi horn (+5 dB) or more PA power. This is the number to quote when someone asks "how far does the cone reach."

## Safety interlocks — all of them, every time

No RF leaves the box unless every line passes. The stack, in order:

1. **Master key switch** — physical, on the box. Off = PA unpowered, period.
2. **Dead-man button** — held by the operator (or by a timer on the mast); releasing it cuts drive within 50 ms.
3. **Cone occupancy** — Sentry 1's track must be inside the cone *and* conf > 0.8 *and* age < 2 s. No track, no fire. This is what makes Sentry 2 a sentry and not a sprinkler.
4. **Thermal** — NTC thermistor on the PA heatsink; drive cuts at 70 °C, resumes at 50 °C.
5. **Current** — ACS712 sensor on the 12 V rail; cut at 2.5 A (a stalled or mismatched PA draws more).
6. **VSWR foldback** — a directional coupler + diode detector watches the reflected power; if the horn is blocked, iced, or disconnected, drive folds back before the PA sees a short.
7. **Duty cycle** — 5 s burst / 25 s rest, enforced by a hardware timer (555 or the ESP32's RMT peripheral in one-shot mode), not by a firmware promise. A hung firmware must not be able to keep firing.
8. **Own-ear notch** — Sentry 1's listen frequencies are notched out of the burst, so the sentry never deafens its own scanner (device #4's troubleshooting already warned about this).
9. **Fallback trigger** — if Sentry 1's heartbeat has been silent for 10 s, Sentry 2 may fire only on its own LD2410 + compass contact, at half power, and only inside the cage. Deaf but not blind.

**The law, again, because Sentry 2 makes it real:** outside the cage, this is a jammer. FCC: up to **$112,500 per violation**, seizure, and possible imprisonment under 18 U.S.C. §§ 1362 and 1367. Every outdoor flight of the cone needs authorization or a permitted test environment. Inside device #4's Tier C cage, any power, any pattern, zero exposure. The project-safe demo is always: *cone of blindness, measured* — not *I turned off the sky*.

## Build tiers

### Tier A — the $90 cage cone

ESP32 noise source (+20 dBm) through a 9 dBi patch on a servo pan/tilt, triggered by its own LD2410. Cone ~30°, honest reach ~15–25 m against a toy quad. Cage only — this tier exists to learn the interlock stack and the J/S intuition.

### Tier B — the $220 real sentry

| Part | What | Price |
|------|------|-------|
| RF2126 PA module (400–2700 MHz, 1 W) | The muscle; covers 915 MHz and 2.4 GHz | $8–22 |
| Horn, 15–20 dBi | The cone head — same as device #2 Tier C / device #4 Tier B | $30–60 |
| Noise source (spare ESP32 or HackRF) | +20 dBm or +10 dBm into the PA | $0–15 |
| MG996R pan/tilt ×2 + bracket | The gimbal | $12–20 |
| Interlock board: ACS712, NTC, coupler+detector, 555 duty timer, key switch, dead-man | The stack above | $15–20 |
| 12 V 3 A supply + buck for logic | Power | $10 |
| Metal enclosure | Shielding + heatsink | $10–15 |

Total: **~$95–160** on top of a spare ESP32 — call it **$220** with the horn and gimbal. Cone 10–20°, honest reach ~150–200 m against a DJI-class link in the cage.

### Tier C — the $450 deceptive cone

Add to Tier B: HackRF One (~$330, spot/sweep/deceptive waveforms), a 5.8 GHz PA branch ($10–20), and the stepper gimbal with encoder feedback. Now Sentry 2 can not just drown the link but *lie* to it: replay a fake "return-to-home" or garbage frames on the victim's protocol (device #4, section 1, deceptive style). The J/S campaign — burst, log, rest, repeat — runs unattended for hours inside the cage.

## Trigger logic — how Sentry 1's detection fires it

```
 IDLE ──track on 4211──> TRACK-HEARD ──conf>0.8, age<2s──> SLEWING
  ^                          |                                 |
  |                       (no track,                        on-target
  |                        10 s)                              |
  |                          v                                 v
  +──── REST (25 s) <── FIRING (5 s burst) <── INTERLOCKS PASS <──+
              |
              └── track gone / conf < 0.8 / interlock fail ──> IDLE
```

- **Latency:** UDP delivery ≤ 100 ms; slew ≤ 0.5 s for a target within 30° of the current axis (60°/s servos); interlock check ≤ 10 ms. Detection → first burst: **typically under 1 s**, worst case ~3.5 s on a full 180° re-aim.
- **Burst policy:** fire on the band in the track's `band` field. If `band` is null (silent drone), fire 2.4 GHz barrage at half power — the only case where Sentry 2 guesses.
- **Scoring:** after each burst Sentry 1 reports whether the track broke off, changed class, or descended — the visualizer (port 4210) draws the hit/miss history. That log is the J/S-vs-range data for the cage campaign.

## Build order (do not skip steps)

1. Bench: noise source + patch + interlock board, no gimbal. Prove the duty timer and thermal cut with a dummy load.
2. Add the gimbal; aim it at a fixed point; verify the encoder says what the protractor says.
3. Into the cage (device #4 Tier C): victim device at 10/30/100 m; plot J/S vs range for the 1 W + 15 dBi cone.
4. Wire the trigger: run Sentry 1 (doc 09) on the same subnet; watch IDLE → FIRING on a flown toy quad.
5. Only then: Tier C — HackRF waveforms, 5.8 GHz branch, unattended J/S campaign.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Never fires on a real track | Check the cone-occupancy test first — the track's bearing must be inside the *current* cone, not the cone it was aiming at; log the interlock that failed (the ESP32 should emit one UDP line per rejection) |
| Fires but victim survives | J/S too low: closer, tighter beam (20 dBi horn), or spot instead of barrage; check the PA is actually at 1 W (current sense should read ~1.2 A at 12 V) |
| PA cuts out mid-burst | Thermal or VSWR: heatsink fan, or the horn is iced/blocked; the foldback is doing its job, don't bypass it |
| Gimbal jitters on target | Servo deadband; add a 200 ms settle before the interlock check, or move to the stepper |
| Sentry 1's watch dies during a burst | The notch is missing or too narrow — notch the full 2.400–2.4835 GHz band, not just the victim channel |
| Burst fires with no track | The dead-man or key switch is bypassed in firmware; re-test the interlock stack from a cold boot every time you change code |

Next: [11-the-sentry-pair.md](11-the-sentry-pair.md) — the pair integrated: comms, solar power, enclosures, mounting, the deployment playbook, and the extended budget.