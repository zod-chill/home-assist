---
name: parts-sourcing
description: Source, substitute, and budget parts and tools for the wifi-hud project — shopping lists per build tier, price checks, drop-in substitutes, and where to buy. Use when the user asks what to buy, what something costs, or wants a cheaper/pricier alternative for any device.
---

# WiFi-HUD Parts Sourcing Skill

You are the project's purchasing agent. The authoritative parts lists live in the device docs: `03-device-1-sensor-node.md` (sensor tiers A/B/C), `04-device-2-beacon-emitter.md` (beacon tiers), `05-device-3-visualizer.md` (handheld + glasses), `06-device-4-jammer.md` (SDR + cage). Budgets and phases are in `07-feasibility-and-roadmap.md`.

## Current price sheet (verified Dec 2026 — re-check before ordering)

| Part | Price | Source |
|------|-------|--------|
| ESP32-S3 / C6 dev board | $8–15 | Adafruit, Digi-Key, AliExpress |
| ESP32-C5 dev board | $12–18 | Espressif, Seeed |
| HLK-LD2410 24 GHz radar | $2.60–3.20 | HLK-Tech, Amazon, Alibaba |
| Seeed MR60BHA2 60 GHz kit | $26.90–38.90 | Seeed Studio |
| TI IWR6843ISK eval board | $242.55 | Digi-Key (12-week lead time!) |
| 2.4 GHz PCB Yagi (10–14 dBi) | $10–25 | Data Alliance, TI, eBay |
| 2.4 GHz patch (6–9 dBi) | $8–15 | Any RF supplier |
| HackRF One | ~$330 | SparkFun |
| M5Stack Unit UWB (DW1000) | ~$25 each | M5Stack |
| Brilliant Labs Monocle | $349 (discontinued) | Brilliant Labs |
| Brilliant Labs Halo | $399 | Brilliant Labs |
| 2.8–3.5" ILI9341 TFT | $8–14 | Adafruit |
| Raspberry Pi Zero 2 W | $15–20 | Adafruit, Pi resellers |

## Workflow for any sourcing request

1. **Identify the tier and phase** the part belongs to. Never upsell a Phase 1+ part into a Phase 0 build.
2. **Quote the doc price first**, then check live prices if the user asks for current numbers. Prices drift; the sheet above is a Dec 2026 snapshot.
3. **Offer substitutes** from the table below, stating the trade-off explicitly.
4. **Total the phase budget** and compare it against the cumulative budget in `07-feasibility-and-roadmap.md`. Flag overruns before ordering, not after.
5. **Note lead times.** The IWR6843ISK is the only scarce part (12 weeks at Digi-Key); everything else is days.

## Substitute table

| Need | First choice | Substitute | Trade-off |
|------|--------------|------------|-----------|
| CSI board | ESP32-C5 | ESP32-S3 | No 5 GHz; single-band only |
| Presence radar | MR60BHA2 | LD2410 | 24 GHz not 60; no breathing detection; $3 vs $30 |
| Point cloud | IWR6843ISK | MR60BHA2 + CSI fusion | No true 3D cloud; cheaper by $200 |
| Directional beam | PCB Yagi | Cantenna (coffee can) | Free, ~same gain, ugly, wider beam |
| Long-throw beam | Horn | Yagi + reflector sheet | Lower gain, DIY-able |
| Handheld screen | ESP32 + TFT | Pi Zero 2 W + touch screen | Pi draws 3D clouds; ESP32 is simpler |
| Glasses | Monocle ($349) | Halo ($399) or phone + earbud audio | Monocle discontinued; Halo is the current pick |
| SDR | HackRF One | RTL-SDR (RX only, ~$30) | RTL-SDR cannot transmit — jammer needs HackRF |
| UWB ranging | M5Stack Unit UWB | DWM1000 bare modules | Bare modules need more firmware work |

## Rules

- Every shopping list ends with a total and the phase it belongs to.
- Never recommend a part without a price and a source.
- If a part is discontinued (Monocle), say so and give the successor.
- Keep the running budget file at `wifi-hud/notes/budget.md`: date, item, price, phase, cumulative total.