# 02 — What Is Actually Possible? (Honest Hypotheses)

You asked for hypotheses on what's *actually* possible, not marketing hype. This doc gives you the real numbers, the real limits, and a confidence rating for every claim. Read this before buying anything.

---

## The headline verdict

| Capability | Verdict | Confidence |
|------------|---------|------------|
| Detect motion in a room with WiFi CSI | **Yes, today** | High — ESPectre ~97% at 3–8 m |
| Detect presence + breathing through a thin wall | **Yes, today** | High — 60 GHz radar (MR60BHA2) |
| Count people in a room | **Yes, with effort** | Medium — needs ML + calibration |
| See a 3D picture (point cloud) of the room | **Yes, with the right radar** | High — IWR6843 streams live clouds |
| Find the *direction* of a WiFi source | **Yes** | High — directional antenna, ±5–15° |
| Get exact coordinates (~10 cm) | **Yes, with UWB anchors** | High — DW1000 modules |
| "See through wall" like a camera image | **No — not with radio** | Research-grade pose estimation only |
| Recognize a face / read text through a wall | **No** | Radio wavelengths too coarse |
| Jam a direction with a "blinding beam" | **Yes, technically** | High — but legally restricted |
| A forcefield dome of blindness | **No** | Physics: noise falls off with distance |

---

## 1. What WiFi CSI can really do

**CSI** gives you amplitude + phase for ~64 subcarriers, hundreds of times per second. That vector is a fingerprint of the air between transmitter and receiver.

- **Motion detection**: proven. The open-source **ESPectre** project (Adafruit) reports ~97% accuracy detecting motion at 3–8 m using an ESP32 and a home router. It works through drywall.
- **Presence / empty room**: yes. No motion for N seconds = empty. This is how commercial systems (Xfinity WiFi Motion) work.
- **Breathing / micro-motion**: yes, at close range. Chest moves ~5 mm; CSI phase picks it up within ~1–2 m.
- **Gesture recognition**: research-grade. Hand waves, falls, simple gestures — papers exist, hobbyist implementations are flaky.
- **Through-wall**: weak walls (drywall, wood) yes. Concrete, brick, metal — no, or very weak.

**What CSI cannot do:** make an image. You get a vector of numbers, not pixels. "Seeing" means inferring motion/presence/direction from how that vector changes.

## 2. What radar can really do

- **LD2410 ($3)**: 24 GHz FMCW. Reports presence + which "distance gate" the target is in. Good enough for "someone is at 3 m." Not a picture.
- **MR60BHA2 ($27–39)**: 60 GHz. Static presence to 6 m, breathing/heartbeat to 1.5 m. Pre-flashed for ESPHome. This is the sweet spot for a cheap "person detector."
- **TI IWR6843 ($242)**: 60 GHz, 3 TX / 4 RX antennas, 4 GHz bandwidth → ~4 cm range resolution. Streams a live **point cloud** over USB. This is the only hobbyist option that gives you a real 3D picture of reflectors.

**Resolution math:** resolution ≈ c / (2 × bandwidth). WiFi 20 MHz → ~7.5 m (you can't resolve a doorknob). 60 GHz radar 4 GHz → ~4 cm (you can). This is why the "3D plane" vision needs radar, not just CSI.

## 3. "See through wall" — the honest version

The viral claim (WiFi-DensePose / RuView) says you can estimate a person's full body pose through a wall. Reality:

- **Real research exists**: CMU, KIT, and others have demonstrated through-wall human pose estimation and breathing detection with WiFi. It works, but it's lab-grade: needs careful calibration, multiple antennas, and ML models trained on that specific room.
- **The viral demos were disputed**: the "see a person's skeleton through a brick wall in real time" clips were shown to be overstated or cherry-picked.
- **Commercial precedent**: Comcast Xfinity WiFi Motion detects movement and presence through walls in a home. It does *not* draw a skeleton. It says "motion in room."
- **What you can honestly build**: motion + presence + direction + (with radar) a point cloud of reflectors. Not a face, not text, not a photo.

**Confidence:** "detect and roughly locate a person through one drywall wall" = high. "estimate full body pose through a wall" = medium (research-grade). "see through concrete" = low.

## 4. Wall attenuation — the numbers that decide everything

Radio loses power crossing materials. Every 3 dB halves the power. Typical attenuation:

| Material | 2.4 GHz | 5 GHz | 6 GHz |
|----------|---------|-------|-------|
| Plasterboard / drywall (single) | 2–4 dB | 3–5 dB | 3–6 dB |
| Interior hollow wall (2 sheets + studs) | 3–6 dB | 4–8 dB | 5–9 dB |
| Wooden door | 3–4 dB | 4–6 dB | 5–7 dB |
| Plain glass window | 2–3 dB | 3–4 dB | 3–5 dB |
| Low-E / tinted glass | 8–15 dB | 10–20 dB | 12–25 dB |
| Cinder block | 4–8 dB | 6–12 dB | 8–14 dB |
| Brick wall | 6–10 dB | 10–15 dB | 12–18 dB |
| Solid concrete wall | 10–15 dB | 15–25 dB | 18–28 dB |

**Consequence:** 2.4 GHz through one drywall wall = fine. Through two concrete walls = dead. 60 GHz (your radar) barely crosses a drywall wall — it's line-of-sight. So: CSI at 2.4 GHz for through-wall motion; 60 GHz radar for line-of-sight 3D pictures.

## 5. Direction finding & localization

- **Bearing by antenna pattern**: rotate a Yagi/patch; loudest signal = direction. ±5–15°. Cheap, MacGyver-friendly.
- **UWB time-of-flight**: DW1000 modules give ~10 cm ranging accuracy. Three+ anchors → exact 2D/3D coordinates. ~$25 per module.
- **Angle of Arrival (interferometry)**: two antennas spaced ~λ/2 apart; phase difference → angle. Research-grade at hobbyist budgets; UWB AoA variants exist (~$50–90).

## 6. Jamming — what "blinding" really means

- You raise the **noise floor** so the victim's receiver can't hear. The ratio that matters is **J/S** at the victim's antenna.
- **Barrage** (whole band), **spot** (one channel), **sweep** (sliding), **deceptive** (fake signals).
- A **directional** jammer (noise through a horn/patch) makes a cone of blindness — a "blinding beam," not a dome.
- **Physics limit:** noise falls off with distance like light from a bulb. No forcefield.
- **Law (US):** unauthorized jammers are illegal. ~$112,500 per violation, seizure, possible imprisonment (18 U.S.C. §§ 1362, 1367). EU/UK similar. See [06-device-4-jammer.md](06-device-4-jammer.md).

## 7. The glasses / HUD part

- **Brilliant Labs Monocle**: $349, 640×400 micro-OLED, 20° FOV, 15 g. Discontinued but still sold. Halo: $399.
- These are *display* glasses, not "see through wall" glasses. You project your radio-picture onto them.
- DIY alternative: a single micro-OLED panel + ESP32 + optics. Doable but fiddly; buy the Monocle/Halo first.

## 8. Hypotheses, ranked by confidence

1. **(High)** A $25 ESP32 + router detects motion through a drywall wall in real time. — ESPectre proves it.
2. **(High)** A $30 60 GHz radar detects presence + breathing line-of-sight to 6 m / 1.5 m. — MR60BHA2 specs.
3. **(High)** A directional antenna gives you the bearing of a WiFi source to ±10°. — standard direction finding.
4. **(High)** A $242 IWR6843 streams a live 3D point cloud of the room. — TI demo data.
5. **(Medium)** You can count people and roughly classify motion (walk vs. breathe vs. fall) with ML + calibration. — research exists, hobbyist flaky.
6. **(Medium)** Through-wall pose estimation (skeleton) is achievable in a calibrated room. — CMU/KIT papers, disputed demos.
7. **(Low)** Seeing through concrete / metal with current hobbyist hardware. — attenuation kills it.
8. **(High, but illegal)** A directional noise emitter blinds a sector. — physics works; law says no.

Next: [07-feasibility-and-roadmap.md](07-feasibility-and-roadmap.md) — the phase plan and budget. Or jump to a device doc when you're ready to buy.