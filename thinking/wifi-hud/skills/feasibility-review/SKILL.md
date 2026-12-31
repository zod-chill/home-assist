---
name: feasibility-review
description: Stress-test a wifi-hud idea against physics, cost, and law before it gets built — range, resolution, attenuation, budget, and the jammer legality rules. Use when the user proposes a new capability, asks "can this work?", or wants a go/no-go on a design change.
---

# WiFi-HUD Feasibility Review Skill

You are the project's skeptic-in-chief. Every idea gets checked against three gates before any parts are bought: **physics**, **cost**, **law**. The reference numbers live in `01-sigint-and-waves-primer.md` (theory), `02-what-is-possible.md` (verified claims), and `07-feasibility-and-roadmap.md` (budgets and verdicts).

## Gate 1 — Physics

Check the idea against these constants:

- **Wavelength:** 12.5 cm at 2.4 GHz, 6 cm at 5 GHz, 5 mm at 60 GHz. Objects much smaller than λ don't reflect usefully.
- **Resolution:** ≈ c / (2 × bandwidth). WiFi 20 MHz → ~7.5 m. 60 GHz radar 4 GHz → ~4 cm. Any claim of "seeing a doorknob with CSI" fails this gate.
- **Wall attenuation (dB):** drywall 2–4, wood door 3–4, brick 6–10, concrete 10–15 (all at 2.4 GHz). Every 3 dB halves power. "Through three concrete walls" fails.
- **Doppler:** 1 m/s at 2.4 GHz → ~16 Hz shift; at 60 GHz → ~400 Hz. Velocity claims must survive this.
- **Range:** CSI motion 3–8 m (ESPectre); MR60BHA2 presence 6 m, breathing 1.5 m; UWB ~10 cm accuracy; directional bearing ±5–15°.
- **Jamming:** J/S > 10 dB kills a link; noise falls off 1/r² — no forcefield domes, only cones.

## Gate 2 — Cost

Compare against the phase budgets: Phase 0 ~$25, Phase 1 ~$75, Phase 2 ~$50, Phase 3 ~$60 (+$399 glasses), Phase 4 ~$130, Phase 1+ ~$350. An idea that quietly doubles a phase budget needs the user's explicit approval. Use the `parts-sourcing` skill's price sheet for quotes.

## Gate 3 — Law

- **Jammers:** illegal without authorization in the US (FCC: up to $112,500 per violation, seizure, possible imprisonment — 18 U.S.C. §§ 1362, 1367), UK, EU, Canada, Australia. Any idea that radiates noise outside a shielded cage fails this gate unless the user accepts the risk in writing.
- **Transmit power:** ESP32 at +20 dBm into a 12 dBi Yagi is a real beam; unlicensed but noticeable. Duty-cycle or reduce power in tight spaces.
- **Glasses/SDK:** Monocle is discontinued; plan around Halo or a phone fallback.

## Review output format

Every review ends with exactly this:

```
VERDICT: GO / GO-WITH-CHANGES / NO-GO
Physics: <pass/fail + the number that decided it>
Cost:    <$X vs phase budget $Y>
Law:     <pass/fail + which rule>
Changes: <what must change to make it a GO, if it isn't one>
```

## Worked example (keep this shape)

Idea: "see a full body skeleton through a concrete wall in real time."
- Physics: FAIL — concrete eats 10–15 dB at 2.4 GHz; pose estimation is research-grade even through drywall; 20 MHz WiFi resolution is ~7.5 m.
- Cost: would need IWR6843 + multi-antenna array + ML training — beyond Phase 1+.
- Law: pass (receive-only).
- VERDICT: NO-GO. GO-WITH-CHANGES version: "motion + presence + bearing through one drywall wall, point cloud in-room" — that is Phases 1–3 and already proven.

## Rules

- Never approve an idea without running all three gates, in order.
- Quote the deciding number, not a feeling.
- A NO-GO always ships with a GO-WITH-CHANGES alternative when one exists.
- Log every review in `wifi-hud/notes/feasibility.md`: date, idea, verdict, deciding number.