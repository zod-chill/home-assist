# 06 — Device 4: The Jammer / Blinder

The fourth device on your list: something that "blinds" signals — drowns out other wave-analysis with noise, ideally aimed, so it blinds a *direction* rather than the whole world. This doc gives you the physics, the hardware tiers, and — because it would be a lie otherwise — the full legal picture. **Read section 4 before you buy anything.**

---

## 1. How jamming works (the physics)

A receiver succeeds when the real signal is above its **noise floor**. Jamming = adding noise so the real signal stops standing out. The number that decides everything is **J/S**: the ratio of jammer power to signal power *at the victim's antenna*.

- J/S > ~10 dB → the link is usually dead.
- J/S < ~−6 dB → the victim barely notices.

Both powers fall off with distance (inverse square), and both get antenna gain. So a jammer with a directional antenna wins twice: more power aimed at the victim, less power wasted elsewhere.

**Jamming styles:**

| Style | What it does | Hardware need |
|-------|--------------|---------------|
| **Barrage** | Noise across the whole band (all of 2.4 GHz) | Any noise source + amp |
| **Spot** | Noise on one channel | Tuned noise source |
| **Sweep** | Noise sliding across the band | Sourced + swept, e.g. SDR |
| **Deceptive** | Fake but convincing signals (spoofing) | SDR + waveform knowledge |

**The forcefield myth:** noise falls off with distance like light from a bulb — 1/r². You cannot make a dome of blindness around yourself. What you *can* make is a **cone**: aim the noise through a horn or patch and everything inside that cone is blinded while everything outside is fine. That's the honest "blinding beam," and it's what this device builds.

## 2. Hardware tiers

### Tier A — the ESP32 noise box (~$30)

An ESP32 transmitting raw noise frames (random payload, max rate, max power +20 dBm) through a 9 dBi patch. Crude barrage over one channel. Blinds a neighbor's 2.4 GHz link within ~10–20 m in the beam. Good for learning J/S intuition. **Still legally a jammer** — see below.

### Tier B — the SDR blinder (~$330 + antenna)

| Part | What | Price |
|------|------|-------|
| HackRF One | 1 MHz–6 GHz, half-duplex, 20 MHz instantaneous bandwidth, open source | ~$330 |
| 2.4 GHz horn or Yagi (15–20 dBi) | The aiming cone — same head as device #2 Tier C | $30–60 |
| SMA cables + attenuator step | Protect the victim side / set power | $10 |
| Powered USB hub | HackRF pulls current | $15 |

Software: GNU Radio or `hackrf_transfer` streaming noise; or better, a spot-jammer waveform centered on the victim's channel. With the horn you get a real blinding cone, ~10–20° wide. The HackRF also does **deceptive** jamming: record the victim's protocol, replay a fake "AP down" or garbage frames.

### Tier C — the shielded test cage (the legal one)

A metal box (or a small Faraday tent) containing your own victim device + your jammer. Inside the cage you can blast any power, any pattern, with zero legal exposure, because nothing leaves the box. This is how you actually *test* a blinder without breaking the law. ~$40 of aluminum foil, conduit, and mesh.

## 3. Schematic (Tier B)

```
 [PC / HackRF host] --USB--> [HackRF One] --SMA--> [attenuator] --SMA--> [horn 15-20 dBi]
                                    |                                      |
                              noise waveform                         blinding cone
                              (spot/sweep/deceptive)                 (10-20° wide)
                                                                       |
                                                                       v
                                                                 [victim receiver]
```

| Connection | From | To |
|------------|------|----|
| Data | Host USB | HackRF One |
| RF out | HackRF SMA-J | Attenuator input |
| RF out | Attenuator output | Horn feed |
| Power | 5V/2A supply | HackRF (or powered hub) |

## 4. The law — read this twice

**United States (FCC):** operating, selling, or importing a jammer without authorization is prohibited. Unauthorized users face civil penalties up to **$112,500 per violation** (inflation-adjusted; some categories higher), **seizure of the equipment**, and **criminal prosecution including imprisonment** — the FCC cites 18 U.S.C. §§ 1362 and 1367. The FCC's jammer enforcement page is explicit about all three.

**Everywhere else:** similar. UK (Ofcom, Communications Act 2003), EU (national radiotelegraph laws), Canada (IC), Australia (ACMA) — unlicensed jammers are illegal, and "it was only for a demo" is not a defense.

**What is allowed:**

1. **Test ranges / shielded environments** — inside the cage (Tier C), no restriction.
2. **Authorized users** — military, public safety, some licensed experimental programs.
3. **Your own devices only** — "jamming" a signal you yourself generate, inside your own shielded space, is just engineering.
4. **Directional, low-power, duty-cycled experiments** in unlicensed bands *may* fly under the radar in practice, but "may" is doing a lot of work in that sentence. The honest rule: if it leaves your desk and someone else's receiver could notice, treat it as regulated.

**The project-safe design:** build the blinder, characterize it inside the cage, and demo it as "cone of blindness, measured," not as "I turned off the internet in my house." If you want the world-domination forcefield, you need a license, not a soldering iron.

## 5. Build order

1. ESP32 noise box + patch; measure how far the victim link dies. (Tier A)
2. Build the cage; repeat the measurement inside it; plot J/S vs distance. (Tier C)
3. HackRF + horn; spot-jam one channel; sweep; then deceptive replay. (Tier B)
4. Integrate with device #2's horn head so beacon and blinder share the aiming rig.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Victim link survives | Raise J/S: closer, tighter beam, or narrower noise (spot beats barrage) |
| HackRF drops samples | Powered hub, short USB cable, lower sample rate |
| Horn heats up | 20 dBi horn at continuous full power gets warm; duty-cycle it |
| You blinded your own sensor | Your sensor is in the cone — move it out, or notch the jammer around the sensor's channel |

Next: [07-feasibility-and-roadmap.md](07-feasibility-and-roadmap.md) — the overall verdict and the phase plan.