# 07 — Feasibility & Roadmap

The honest overall verdict, the phase plan with costs, the risks, and the decision points. Read this after 01 and 02; it assumes you agree with the physics there.

---

## Verdict per device

| Device | Feasible? | Effort | Risk | One-line |
|--------|-----------|--------|------|----------|
| 1. Sensor node | **Yes** | Low → medium | Low | ESPectre proves CSI motion; radar modules prove presence; fuse them |
| 2. Beacon emitter | **Yes** | Low | Low | A cantenna and an ESP32 is a real directional transmitter |
| 3. Visualizer | **Yes** | Low → medium | Low (glasses SDK is the only friction) | Handheld first; glasses are a bought display, not a DIY optic |
| 4. Jammer | **Technically yes, legally restricted** | Medium | **High (legal)** | Build it, test it in a cage, demo the cone — don't claim the forcefield |
| "See through wall" 3D | **Partially** | High | Medium | CSI through one wall + radar point cloud in-room = the honest version |

## The phase plan

### Phase 0 — Learn (~$25, one weekend)
- Buy: ESP32-S3/C6 board, USB cable, optional LD2410.
- Do: flash ESPectre, watch motion through a wall; wire the LD2410, watch range gates.
- **Success criterion:** you can wave your hand and see the score move, and the LD2410 reports the right gate.
- **Decision point:** if CSI feels too flaky, lean on radar; if radar feels too coarse, lean on CSI. Both paths are valid.

### Phase 1 — Sensor node (~$75)
- Buy: ESP32-C5, MR60BHA2, Yagi + pigtail, enclosure.
- Do: fuse CSI motion + 60 GHz presence/breathing into one UDP stream; manual bearing sweep with the Yagi.
- **Success criterion:** one UDP packet per 100 ms carrying motion, presence, range, breathing, bearing — received by a laptop.
- **Decision point:** do you need 5 GHz? Only if your 2.4 GHz band is congested. Otherwise stay 2.4 GHz (better wall penetration, simpler CSI).

### Phase 2 — Beacon (~$50)
- Buy: ESP32-C5 (or spare board), PCB Yagi, hood materials.
- Do: build the cantenna first (free), then the Yagi beacon; aim it at the sensor; verify RSSI peak.
- **Success criterion:** sensor detects the beacon cleanly in a room with the router off.
- **Decision point:** horn vs Yagi. Horn only if you want long throw or share the head with the jammer.

### Phase 3 — Visualizer (~$60, +$399 for glasses)
- Buy: ESP32-S3 + TFT (handheld) or Pi + screen; Monocle/Halo if/when ready.
- Do: UDP listener → 2D map → radar arc + bearing needle; then port alerts to glasses.
- **Success criterion:** you can watch a person walk the room on the handheld screen in real time.
- **Decision point:** glasses now or later. Later is fine — the handheld proves the pipeline; the glasses are a display upgrade, not a new capability.

### Phase 4 — Jammer (~$130, legal caution)
- Buy: HackRF One, horn, attenuator, cage materials.
- Do: ESP32 noise box → cage tests → HackRF spot/sweep/deceptive → integrate horn with beacon rig.
- **Success criterion:** inside the cage, you can kill a victim link at a measured distance and plot J/S vs range.
- **Decision point:** do you ever leave the cage? Only with a license or in a permitted test environment. Default answer: no.

### Phase 1+ (optional) — point cloud + UWB (~$350)
- IWR6843ISK for the live 3D picture; 3× DW1000 UWB anchors for ~10 cm coordinates.
- **Success criterion:** a person in the room renders as a moving point cluster; a tagged object shows centimeter-accurate position.

## Budget summary

| Phase | Cumulative |
|-------|-----------|
| 0 | ~$25 |
| 1 | ~$100 |
| 2 | ~$150 |
| 3 | ~$210 (+$399 glasses) |
| 4 | ~$340 |
| 1+ | ~$690 |

The "everything" kit lands near **$700**, matching the README.

## Risks and mitigations

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| CSI too noisy in a furnished room | Medium | Re-learn baseline often; raise threshold; fuse with radar |
| Multipath false positives (fan, curtains) | Medium | Static-clutter map: learn which bearings always move, subtract them |
| Glasses SDK friction (Monocle discontinued) | Medium | Buy Halo instead, or keep alerts on a phone + earbud |
| Jammer legal exposure | High if careless | Cage-first policy; never radiate unlicensed without authorization |
| Radar module supply / price swings | Low | LD2410 ($3) and MR60BHA2 ($27–39) are commodity; IWR6843 is the only scarce part |
| UDP loss on congested WiFi | Low | Unicast, 100 ms cadence, separate IoT SSID for the sensor network |

## Decision points, consolidated

1. **CSI vs radar as primary?** Both. CSI for through-wall, radar for range/3D. If forced to pick one for a first build: radar (LD2410/MR60BHA2) — it's less finicky.
2. **2.4 GHz vs 5 GHz?** 2.4 GHz for penetration and CSI simplicity; 5 GHz only if congested.
3. **Handheld vs glasses first?** Handheld. It proves the pipeline for less money and no SDK risk.
4. **Jammer: cage-only or live?** Cage-only unless you obtain authorization. The cone is the demo; the forcefield is a myth.
5. **When to add IWR6843/UWB?** Only after Phases 0–3 all work. They're the "more detail" tier, not the foundation.

## What "done" looks like

- A sensor node in the corner of a room, a beacon lighting it, a handheld screen showing live motion + presence + bearing, and a caged blinder whose cone you've measured.
- Optional: glasses showing the alert layer; point cloud on the Pi; UWB coordinates on the tag.
- That is the whole vision, achieved, honestly, for under $700.

Next: the device docs for parts lists — [03](03-device-1-sensor-node.md), [04](04-device-2-beacon-emitter.md), [05](05-device-3-visualizer.md), [06](06-device-4-jammer.md). Or [08-glossary.md](08-glossary.md) for any word you stumbled on.