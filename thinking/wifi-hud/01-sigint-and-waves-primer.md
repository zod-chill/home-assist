# 01 — SIGINT & Waves: The Beginner Primer

You said you know very little about waves and SIGINT. This doc fixes that. Read it slowly; everything later in the folder assumes these ideas.

---

## 1. What is SIGINT?

**SIGINT** = **SIG**n**INT**elligence. The military/analyst term for: *collecting signals that people transmit, and learning things from them.* Not the content of the message — the message itself is optional. You learn from the **existence, shape, direction, and behavior** of the signal.

Think of it like this: a dog doesn't read the newspaper, but it knows someone is on the porch because the floorboard creaked. SIGINT is listening to the creaks of the electromagnetic world.

Three cousins you'll hear about:

- **ELINT** — Electronic INTellIGENCE. Listening to *non-communication* emitters: radar, beacons, jammers. Our sensor device is basically ELINT on WiFi.
- **COMINT** — COMmunication INTellIGENCE. Listening to *communications* (voice, data) and often cracking them open.
- **IMINT / OSINT** — imagery and open-source intelligence. Not ours, but your visualizer outputs something IMINT-like: a picture made of radio instead of light.

The classic SIGINT pipeline, which our whole project follows:

```
COLLECT  →  PROCESS  →  ANALYZE  →  DISSEMINATE
(antenna)   (filter,    (what does  (screen, glasses,
            measure)    it mean?)    alert)
```

1. **Collect**: an antenna + receiver grabs raw radio energy.
2. **Process**: digitize it, measure power, frequency, direction, timing.
3. **Analyze**: turn numbers into meaning — "a person walked left," "the router is 4 m north."
4. **Disseminate**: show it to a human. That's your HUD.

**Why this matters to you:** your device #1 is a COLLECT+PROCESS+ANALYZE machine; device #3 is the DISSEMINATE step; device #2 is a *transmitter* you control so you can feed step 1 even where no WiFi exists; device #4 attacks *other people's* pipelines.

---

## 2. What is a wave, really?

A wave is a disturbance that travels. Sound is a wave in air. Light is a wave in the electromagnetic field. **Radio is the same kind of wave as light**, just slower oscillation. WiFi is radio.

Four properties, and that's the whole subject:

| Property | Plain meaning | Why you care |
|----------|---------------|--------------|
| **Frequency (f)** | How many wiggles per second, measured in Hz. GHz = billions. | WiFi lives at 2.4 GHz and 5 GHz. Frequency decides how the wave behaves around objects. |
| **Wavelength (λ)** | The physical length of one wiggle. λ = speed of light ÷ frequency. At 2.4 GHz, λ ≈ 12.5 cm. At 60 GHz, λ ≈ 5 mm. | Objects smaller than λ blur the wave; objects bigger than λ cast "shadows" and reflect strongly. This is why 2.4 GHz goes through walls better than 60 GHz. |
| **Amplitude** | How big the wiggle is → how much power. | Fades with distance. This is your "signal strength." |
| **Phase** | *Where in its wiggle cycle* the wave is at a given instant. | The secret weapon. Phase changes tiny amounts when anything moves a few millimeters. CSI (below) reads phase. |

### Decibels (dB) — the only math you need

Radio power spans a million-million-to-one range, so we use a logarithmic ruler: the **decibel**.

- **0 dBm** = 1 milliwatt (the power in a headphone jack's signal).
- Every **+3 dB doubles** power. Every **+10 dB is 10×** power. Every **−3 dB halves** it.
- A typical phone whispering to a router: **−50 dBm**. A strong close signal: **−30 dBm**.
- **Gain (dBi)**: a directional antenna doesn't create power, it *re-aims* it. A 12 dBi antenna takes the same wattage and squeezes it into a narrower beam — like pinching a hose. +6 dB ≈ twice the range in that direction.

### What waves do when they meet stuff

1. **Reflection** — bounce off surfaces (walls, metal, people). Metal reflects best; drywall reflects partly.
2. **Diffraction** — bending around edges and through doorways. Why you get signal in the next room.
3. **Absorption** — material eats the wave. Water (including *you*) is hungry for 2.4 GHz. Concrete is hungrier.
4. **Scattering** — off rough surfaces and small objects. A human body scatters enough to be detected.
5. **Multipath** — the same signal arrives via many paths at once (direct + bounces). The copies interfere, adding and cancelling. **Multipath is not noise — it's the signal.** When a person moves, the multipath pattern changes. That change *is* the detection.

---

## 3. What is WiFi, exactly?

WiFi is a two-way radio conversation at 2.4 GHz (and 5/6 GHz) using a scheme called **OFDM**: the channel is sliced into dozens of thin sub-channels ("subcarriers"), each carrying a bit of data. A 20 MHz WiFi channel has **64 subcarriers** (ESP32 uses this layout).

Every packet a router sends contains known "training" symbols. The receiver measures how each subcarrier arrived — its amplitude and phase — and that measurement is called **CSI: Channel State Information**.

### RSSI vs CSI — the single most important distinction

- **RSSI** (Received Signal Strength Indicator): one number, "how loud is the WiFi." Cheap, coarse. Good for "is something moving somewhere." This is what your phone's WiFi bar shows.
- **CSI**: a *vector* — amplitude + phase for each of ~64 subcarriers, hundreds of times per second. It is a fingerprint of the entire air volume between transmitter and receiver. Move a hand 5 cm and CSI shifts.

**Analogy:** RSSI is hearing a door slam somewhere in a house. CSI is feeling every draft, every vibration, every change in the room's acoustics — you can tell *which* door, *how fast*, and *whether someone is breathing beside it.*

### How motion becomes data

- **Doppler shift**: a moving reflector changes the frequency of the echoed wave. At 2.4 GHz, a person walking at 1 m/s shifts echoes by ~16 Hz. At 60 GHz radar, the same walk shifts ~400 Hz — mmWave radar is far more motion-sensitive per meter per second.
- **Micro-Doppler**: limbs, chest, and head move at different speeds, smearing the echo into a tiny signature. This is how radar tells "walking person" from "swinging fan."
- **CSI variance**: when nothing moves, subcarrier amplitudes sit still. When a person moves, they jitter. Compute the variance over a window → motion score. (This exact trick powers the open-source **ESPectre** project, ~97% motion-detection accuracy at 3–8 m.)
- **Breathing**: the chest moves ~5 mm at ~0.3 Hz. CSI phase can see this. 60 GHz radar sees it up to 1.5 m.

---

## 4. How do you find *where* something is?

Three independent tricks, in increasing difficulty:

1. **Direction finding by antenna pattern (aiming).** A directional antenna (Yagi, patch, horn) hears loudly from its front and quietly from behind. Rotate it; the direction of loudest signal = bearing to the source. Accuracy: ±5–15°. This is the MacGyver-friendly method and it's what device #1's "find the source" uses.
2. **Time of Flight (ranging).** Measure how long a pulse takes to arrive. Radio travels ~30 cm per nanosecond. **UWB** (Ultra-Wideband, the tech in phone "find my keys" chips) does this and gets **~10 cm accuracy** with a network of anchors. This is how you get exact coordinates instead of a bearing.
3. **Angle of Arrival (interferometry / arrays).** Two or more antennas a known distance apart see the same wavefront at slightly different times/phases. The phase difference gives the angle. Needs careful hardware; this is research-grade at hobbyist budgets, but UWB modules with AoA variants exist (~$50–90).

**Radar** combines all three: it *transmits* its own wave (FMCW chirp), listens for the echo, and from echo delay + Doppler + multiple receive antennas builds a **point cloud** — a 3D picture of reflectors. That's the "3D plane" visualization you asked for, and it's why device #1's best option is a radar module, not just CSI.

---

## 5. Radar in 60 seconds (FMCW)

**FMCW** = Frequency-Modulated Continuous Wave. The radar sweeps its frequency up and down in a "chirp" (like a slide whistle). It transmits continuously and compares what it sends *now* with what it received *a moment ago* (the echo, delayed). The frequency difference ("beat") is proportional to distance:

```
range = c × beat_frequency / (2 × sweep_bandwidth × slope)
```

You don't need the formula. You need two consequences:

- **Bigger bandwidth → finer distance resolution.** Resolution ≈ c / (2 × bandwidth). WiFi's 20 MHz channel → ~7.5 m resolution (coarse!). A 60 GHz radar with 4 GHz bandwidth → ~4 cm resolution (you can see a doorknob).
- **Doppler → velocity.** Sample the echo repeatedly; moving targets show a shifted frequency. Stack range × velocity × time → a movie of the room.

The **TI IWR6843** chip ($242 board) does exactly this and streams a live point cloud over USB. The cheap **LD2410** ($3) is a simpler 24 GHz FMCW that reports "presence + distance gates." The **MR60BHA2** ($27–39) is a 60 GHz presence + breathing/heartbeat sensor.

---

## 6. Jamming, in 60 seconds

To "jam" a receiver, you don't need to be louder than the transmitter everywhere — you just need to raise the **noise floor** in the band the receiver listens to, so the real signal drowns. The ratio that matters is **J/S: Jamming-to-Signal power ratio** at the victim's antenna.

Types:

- **Barrage jamming**: noise across the whole band (e.g., all of 2.4 GHz). Dumb, broad, hurts your own gear too.
- **Spot jamming**: noise centered on one channel. Efficient.
- **Sweep jamming**: noise that slides across the band. Catches hoppers.
- **Deceptive jamming**: fake, convincing signals (spoofing). Hardest; needs a software radio.

A "forcefield" is physically impossible — radio noise falls off with distance like light from a bulb. But a **directional** jammer (noise aimed through a horn/patch) creates a cone of blindness: a "blinding beam" instead of a dome. That's the honest version of your vision item #4.

**The legal hammer (US):** operating, selling, or importing a jammer without authorization is illegal. Fines run to ~$112,500 per violation (inflation-adjusted; some categories exceed $240,000), plus equipment seizure and possible imprisonment. The EU/UK are similar. Details and workarounds in [06-device-4-jammer.md](06-device-4-jammer.md).

---

## 7. Mapping it all to your four devices

| Concept from this doc | Where it shows up |
|-----------------------|-------------------|
| CSI (amplitude+phase per subcarrier) | Device #1's cheap motion sensing (ESP32 + ESPectre) |
| FMCW radar, point cloud | Device #1's "3D plane" vision (IWR6843 / MR60BHA2) |
| Directional antenna + bearing | Device #1's source finder; device #2's beam; device #4's blinding cone |
| UWB time-of-flight | Device #1's exact localization (optional add-on) |
| Controlled transmitter + horn | Device #2 (the "film camera with shields") |
| COLLECT→…→DISSEMINATE pipeline | Device #3 (the visualizer / HUD) |
| Noise floor, J/S, barrage vs spot | Device #4 (the jammer) |

Next: [02-what-is-possible.md](02-what-is-possible.md) — what all of this can *actually* achieve, with numbers and honest limits.