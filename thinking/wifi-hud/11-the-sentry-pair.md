# 11 — The Sentry Pair: Integration and Deployment

Docs 09 and 10 built the two halves: Sentry 1 watches the sky, Sentry 2 aims the cone. This doc is where they stop being two bench projects and become one system outside in the weather — the link between them, the power that keeps them alive, the boxes and masts they live in, the playbook for putting them up, what breaks and what it does when it breaks, and what the whole pair costs on top of the ~$700 kit from [07-feasibility-and-roadmap.md](07-feasibility-and-roadmap.md). Read 09 and 10 first; nothing here repeats them, it connects them.

---

## How it works (the 30-second version)

1. Sentry 1 streams tracks to Sentry 2 over UDP port **4211**; both stream status to the visualizer on **4210**. One subnet, one IoT SSID, unicast.
2. Both clocks sync to the same NTP server (or to each other's heartbeats when there's no router), so "track age" means the same thing on both ends.
3. Solar + battery feeds both: Sentry 1 sips ~1.5 W always-on; Sentry 2 idles at ~0.3 W and spends 14 W in 5-second bursts when it fires.
4. Each sentry lives in its own IP54+ box on a shared mast or tripod, horns and mics to the sky, coax drip-looped, mast grounded.
5. Deployment is a seven-step playbook: survey, power, compass-calibrate against the beacon, learn the empty sky, cage-test with dummy targets, go/no-go, then weekly maintenance.

## The link between the sentries

The wire protocol is already specified in doc 09: JSON tracks on 4211 at 10 Hz while active, 0.2 Hz heartbeat when empty, acks from Sentry 2, 3-second retransmit, then `status:"deaf"`. What integration adds is the plumbing around that protocol:

- **Network.** Both sentries and the visualizer join the same IoT SSID (the one doc 07 already recommends for the sensor network). Unicast, not broadcast — the same-subnet rule from device #1. A congested 2.4 GHz band is the known failure mode; if your IoT SSID rides 2.4 GHz and the drone's link does too, put the sentries on the 5 GHz SSID and keep the sniffing on the radios, not the WiFi.
- **Time sync.** Tracks carry a Unix timestamp `t` and an `age_ms`. With a router, both ESP32s run SNTP against the same server and timestamps agree within ~10 ms. Off-grid (pure solar, no router), Sentry 2 derives its clock offset from Sentry 1's heartbeats: good to ±50 ms, which is nothing against a 2-second track-age window. Never let a track fire on a stale clock — if the offset is unknown, `age_ms` is untrusted and the interlock rejects.
- **Link health.** Sentry 2 watches two things: the heartbeat (is Sentry 1 alive?) and the acks (is the link working?). Heartbeat silent 10 s → fallback mode (doc 10, interlock 9): own LD2410 + compass, half power, cage only. Acks missing but heartbeat alive → the network is lying; Sentry 1 flags `status:"deaf"` on its own heartbeat and the visualizer draws it.
- **The visualizer's role.** Port 4210 now carries three streams: Sentry 1's tracks, Sentry 2's firing log (burst start/stop, band, interlock rejections), and the hit/miss scoring from doc 10. One screen, the whole engagement: contact → aim → fire → did it break.

## Power: the solar budget, honestly

Load side first, measured in watt-hours per day:

| Load | Draw | Duty | Wh/day |
|------|------|------|--------|
| Sentry 1 — ESP32-C5 (deep-sleep between 100 ms scans) | ~0.2 W | always | 4.8 |
| Sentry 1 — radar (LD2410/MR60BHA2 always-on) | ~0.4 W | always | 9.6 |
| Sentry 1 — RTL-SDR watch | ~0.8 W | always | 19.2 |
| Sentry 1 — mic + compass + IMU | ~0.05 W | always | 1.2 |
| **Sentry 1 subtotal** | **~1.5 W** | always | **~35** |
| Sentry 2 — logic, encoder, servo hold | ~0.5 W | always | 12 |
| Sentry 2 — PA bursts (12 V × 1.2 A = 14 W) | 14 W | 5 s per 30 s window, event-driven | ~6 on an active day |
| **Sentry 2 subtotal** | **~0.8 W avg** | — | **~18** |
| **Pair total** | | | **~53 Wh/day typical, ~65 on a busy day** |

Supply side:

| Part | What | Price (approx) |
|------|------|----------------|
| 40 W mono solar panel + mast bracket | The honest choice; a 20 W panel only balances in summer | $45–70 |
| MPPT charge controller, 10 A | Panel → battery, with low-voltage load disconnect | $10–20 |
| 12 V 10 Ah LiFePO4 pack (built-in BMS) | 128 Wh reserve: ~2 days without sun at typical load | $30–45 |
| Buck converters (12 V → 5 V/3.3 V) per sentry | One per box, inside the enclosure | $4–8 |

The math you must not fudge: 40 W × 4 peak-sun-hours × 0.7 system efficiency = **112 Wh/day** — twice the load, comfortable year-round, charges the reserve in a cloudy day. A 20 W panel gives 56 Wh/day: it balances in July and *fails in December*, when peak sun drops to ~2 hours at mid-latitudes (28 Wh/day against a 53 Wh load). If you insist on 20 W, the winter answer is load-shedding, not hope: radar duty-cycles to 50%, the mic stops polling after dark, and Sentry 2 goes idle-only until the battery recovers. The firmware needs a "winter mode" flag anyway — it's the difference between a sentry and a very slow death.

## Enclosures, masts, and weather

- **Boxes.** Sentry 1: IP54 project box, vents with Gore vents (pressure equalization without water), mic behind a stretched hydrophobic membrane (sound in, rain out). Sentry 2: metal enclosure — it's both the RF shield and the PA heatsink; the horn pokes through a sealed waveguide or coax port, never through a hole in the lid with foam around it.
- **The radome.** The horn wants sky, not a plastic wall in its beam. If you cover it, use thin PTFE or acrylic (<1 mm at 2.4 GHz; at 5.8 GHz keep it under λ/4 ≈ 13 mm but thin is better) and accept 0.3–0.5 dB loss. Never a thick dome: at 5.8 GHz a 5 mm acrylic lid is already a visible lens in front of the horn.
- **Mast and grounding.** Galvanized mast, 2–3 m, Sentry 1 on top (clear sky view), Sentry 2 on an arm below it aimed at the same sector. Copper ground rod at the base, coax surge arrestors (gas-discharge, N-type) at both ends of every outdoor coax, shield bonded to the mast. Lightning is the thing that kills outdoor RF projects; the arrestor is $6 and the sentry is $150.
- **Cables and water.** Drip loops below every connector, UV-resistant zip ties (black, not white), self-amalgamating tape on every coax joint, and cable entry from the *bottom* of each box. The horn points slightly down-wind so blowing rain runs off the radome, not into the port.
- **Mounting options, cheapest first:** window bracket ($15, indoor glass, worst RF but zero install), tripod ($25, yard or roof access), mast ($25–40, the real one). Sentry 2 needs line of sight to the cone sector and must not be *behind* Sentry 1's mast in the bearing it covers — offset it 30–50 cm to the side.

```
                     [40 W SOLAR PANEL]
                            |
                      [MPPT 10 A]
                            |
                   [12 V 10 Ah LiFePO4]
                     |               |
              12 V (bursts)      5 V (always-on)
                     |               |
               [SENTRY 2]        [SENTRY 1]
               PA+horn+gimbal    RF watch+radar+mic
                     |               |
                     +-- UDP :4211 --+   (tracks + acks)
                     |               |
                     +-- UDP :4210 --+--> [VISUALIZER]
                     (firing log)   (tracks + status)
```

## Deployment playbook

1. **Site survey.** Walk the approach sector. Sentry 1's mast sees the whole sky above it; Sentry 2's cone covers the same sector from its offset position. Note the clutter: metal fences, the AC unit, the neighbor's antenna — every one of them goes in the learned clutter map.
2. **Power and link.** Both boxes up, heartbeats confirmed: `nc -u -l 4211` on the laptop for the pair link, the visualizer on 4210. No heartbeats, nothing else matters.
3. **Compass calibration.** Aim at device #2's beacon at a known bearing (the beacon from doc 04, +20 dBm into its Yagi — it's the perfect reference). Rotate until the reported bearing matches the surveyed one. Re-check after the mast is loaded; steel moves compasses.
4. **Empty-sky baseline.** 30 minutes of learning with nothing flying. The clutter map eats the fan, the curtain, the tree. Do this weekly; leaves and insects move the baseline.
5. **Cage/dummy-target test.** Paper drone on a stick, or the $50 toy quad, at 10 / 30 / 100 m inside the cage (or inside the cone's honest reach). Verify: classification correct, cone footprint measured with a second victim device, J/S > 10 dB at the claimed range, duty timer holding 5 s/25 s.
6. **Go/no-go.** Five flights, five classifications, latency under 1.5 s from track to first burst, zero interlock violations in an hour of firing. Any miss and you're back to step 4, not back to the bench.
7. **Weekly maintenance.** Re-learn the baseline, check the PA heatsink for dust, torque the mast arm, read the battery SOC log, and re-run the dummy-target test after any firmware change.

## Failure modes of the pair

| Failure | What you see | What the system does |
|---------|--------------|----------------------|
| Sentry 1 dies | Heartbeat silent 10 s | Sentry 2 falls back to own LD2410 + compass, half power, cage only; visualizer flags "deaf" |
| Sentry 2's gimbal stalls | Track heard, no slew, cone never on target | Cone-occupancy interlock blocks fire; visualizer alerts "sentry 2 off-axis"; Sentry 1 keeps scoring the contact |
| UDP loss on congested WiFi | Acks missing, tracks re-sent | Sentry 1 retransmits 3 s then flags deaf; move the sensor network to its own IoT SSID (doc 07's standing fix) |
| Clock drift | `age_ms` lies, tracks fire stale | SNTP resync; off-grid, heartbeat-derived offset; unknown offset = interlock rejects |
| Compass pulled by mast steel | Bearing off by 10–20° after mounting | Calibrate against the beacon again; move the compass 30 cm up the mast |
| PA overheats in summer sun | Thermal cut at 70 °C mid-burst | Shade the metal box, heatsink fan; the cut is the interlock working, not a bug |
| Horn iced or blocked | VSWR foldback kills drive | Foldback protects the PA; optional heater strip across the radome vents |
| Battery low in winter | SOC below 30% | Winter mode: radar duty-cycles, mic sleeps after dark, Sentry 2 idle-only until recovery |
| Both sentries dead | Visualizer loses both heartbeats | "Sky dark" alert on the handheld — the only state where nobody is watching |

## The extended budget

Standalone, per tier (Sentry 1 + Sentry 2 + shared solar/mast/enclosure infrastructure):

| Tier | Sentry 1 | Sentry 2 | Shared infra | Pair total |
|------|----------|----------|--------------|------------|
| A — porch sentries | ~$60 | ~$90 | ~$60 (USB power, window/tripod) | **~$210** |
| B — real sentries | ~$150 | ~$220 | ~$140 (40 W solar, mast, boxes, grounding) | **~$510** |
| C — classifiers | ~$430 | ~$450 | ~$180 | **~$1,060** |

Marginal cost, if you already built devices 1–4: Sentry 1 Tier B reuses the ESP32-C5 and radar from device #1 — add the RTL-SDR, 915 MHz collinear, mic, compass (~$55). Sentry 2 Tier B reuses the noise source and horn from device #4 — add the PA, gimbal, interlock board (~$60). Plus $140 of infrastructure. **The pair goes outside for ~$255 of new parts** on top of the ~$700 kit.

Cumulative against the roadmap in doc 07:

| Phase | What | Cumulative |
|-------|------|-----------|
| 4 + 1+ | Full indoor kit (docs 03–07) | ~$700 |
| 5 | Sentry 1, Tier B, on the desk | ~$850 |
| 6 | Sentry 2, Tier B, in the cage | ~$1,070 |
| 7 | The pair outside: solar, mast, deployment | **~$1,210** |

## Roadmap: phases 5–7

### Phase 5 — Sentry 1 (~$150)
- Buy: Tier B list from doc 09 (RTL-SDR V3, 915 MHz collinear, MR60BHA2, mic, compass).
- Do: desk → mast, UDP heartbeats on 4211, compass calibration, empty-sky baseline.
- **Success criterion:** a $50 toy quad at 200 m is classified "drone, conf > 0.8" on the track stream within 1 s of entering the sector.
- **Decision point:** Tier B radar or Tier C? Only buy the IWR6843 if real birds keep getting classified as drones — micro-Doppler at 6 m is the tie-breaker, and 6 m may be close enough that the RF ear already settled it.

### Phase 6 — Sentry 2 (~$220)
- Buy: Tier B list from doc 10 (RF2126 PA, horn, gimbal, interlock board).
- Do: bench interlock stack → cage → J/S vs range plot → trigger wired to Sentry 1.
- **Success criterion:** inside the cage, a victim link dies at a measured range with J/S > 10 dB, and the 5 s/25 s duty cycle is held by the hardware timer with the firmware hung.
- **Decision point:** servos or stepper? Stepper only if you need ±0.5° repeatability for deceptive waveforms (Tier C). For pure barrage, servos are fine and cheaper.

### Phase 7 — the pair outside (~$140)
- Buy: solar kit, mast, enclosures, grounding, radome.
- Do: the seven-step deployment playbook above.
- **Success criterion:** detection → slew → fire under 1.5 s on a flown quad, 72 hours unattended on solar, zero interlock violations.
- **Decision point:** does the cone ever leave the cage? Default answer, same as doc 07's phase 4: no. Authorization or a permitted test environment, or the cage stays.

## The law, one last time

The pair is the project's first *outdoor* system, and outdoors is where the law bites. Sentry 1 is a receiver — legal to point anywhere, forever. Sentry 2 is a transmitter at up to 45 dBm EIRP in a 10–20° cone: outside the cage that is a jammer, and unlicensed jammers draw up to **$112,500 per violation**, equipment seizure, and possible imprisonment under 18 U.S.C. §§ 1362 and 1367. The deployment playbook's step 5 exists because the cage test is the only test that never needs permission. If the cone leaves your desk, treat it as regulated — because it is.

## Build order (do not skip steps)

1. Bench the link: two ESP32s, one laptop, heartbeats and tracks on 4211, acks and the deaf flag proven by pulling the cable.
2. Power the pair from one bench supply at the real loads (1.5 W + bursts); confirm the winter-mode load-shed actually sheds.
3. Enclosures: vents, membranes, drip loops, radome loss measured with a second horn at 1 m.
4. Mast up, compass calibrated against the beacon, empty-sky baseline learned.
5. Cage/dummy-target test to the go/no-go criteria — five flights, latency, zero violations.
6. Solar in last: the pair must run 72 h on battery alone before the panel is allowed to matter.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Tracks arrive but Sentry 2 never fires | The interlock that failed is logged — read it. 90% of the time it's cone occupancy: the track's bearing is outside the *current* cone, not the one being aimed at |
| Fires when nothing is there | The dead-man or key switch is bypassed in firmware, or the baseline was never learned; re-test the interlock stack from a cold boot |
| Classification flips drone/bird on the same target | Baseline is stale (seasonal clutter); re-learn, and require 3 of 4 evidence votes, not 2 |
| Battery dies overnight in winter | 20 W panel in December, exactly as predicted; either fit the 40 W panel or enable winter mode load-shedding |
| Horn loses gain after the radome went on | The radome is too thick or too lossy at the band you're firing; measure the loss, then thin it or move it back λ/4 from the aperture |
| Visualizer shows "deaf" but the laptop sees heartbeats | The visualizer is on the wrong subnet or the wrong port — 4210 is the visualizer's, 4211 is the pair's; they are not interchangeable |
| Mast sway makes tracks jitter | The compass is on the mast, not the box; move it to a damped bracket or average 5 s of bearing before publishing a track |

Next: back to the top — [README.md](README.md) for the whole project, or [07-feasibility-and-roadmap.md](07-feasibility-and-roadmap.md) for the phase plan these three docs extend. The sentries are built; the sky is watched; the cone is measured. That is the whole vision, outdoors, honestly, for about $1,200.