# WiFi-HUD — Seeing With Radio Waves

A complete field guide + build plan for turning ordinary WiFi waves into a "see through walls" heads-up display, plus the three supporting devices that make it work.

Everything here is written for someone who has never touched a radio before. No jargon without explanation. If a word feels technical, it's defined in [08-glossary.md](08-glossary.md).

---

## The vision, in one paragraph

You build a small device that listens to WiFi waves bouncing around a room (or a building), shows you on a screen — eventually on glasses — where objects and people are and whether they are moving, even through walls. You build a second device that *broadcasts* those waves into places that have no WiFi, so the first device works in the dark. You build a third thing that displays it all. And you build a fourth that can "blind" anyone trying to eavesdrop on your waves with noise. That's it. That's the whole project.

## The four devices

| # | Device | What it does | One-line verdict | File |
|---|--------|--------------|------------------|------|
| 1 | **Sensor node** | Detects people, motion, and the direction of WiFi sources; renders a live 3D/2D picture of the space | Very buildable. Start with ~$25 of parts | [03-device-1-sensor-node.md](03-device-1-sensor-node.md) |
| 2 | **Beacon emitter** | Shoots a focused WiFi beam into empty space so sensor #1 always has something to hear | Very buildable, cheap, "film camera with a hood" is literally an antenna | [04-device-2-beacon-emitter.md](04-device-2-beacon-emitter.md) |
| 3 | **Visualizer** | The screen (handheld now, glasses later) that draws the wave picture | Buildable; glasses are a bought part, not a DIY one, at first | [05-device-3-visualizer.md](05-device-3-visualizer.md) |
| 4 | **Jammer / blinder** | Drowns out enemy wave-analysis with noise; can "blind" a direction | Technically easy, legally spicy (see inside) | [06-device-4-jammer.md](06-device-4-jammer.md) |

## Reading order

1. **[01-sigint-and-waves-primer.md](01-sigint-and-waves-primer.md)** — what SIGINT is, what waves do, and how "listening to WiFi" becomes "seeing people." ~20 min.
2. **[02-what-is-possible.md](02-what-is-possible.md)** — honest hypotheses: what this tech can and cannot do, with numbers. ~20 min.
3. **[07-feasibility-and-roadmap.md](07-feasibility-and-roadmap.md)** — the overall verdict, the phases, and the budget. ~10 min.
4. Then the device docs (03–06) whenever you're ready to buy parts.
5. **[08-glossary.md](08-glossary.md)** — whenever you hit a word you don't know.

## Budget at a glance

| Phase | What you get | Cost |
|-------|--------------|------|
| Phase 0 — learn | One ESP32 board + one cheap radar sensor, see motion on a screen | **~$25** |
| Phase 1 — sensor node | CSI motion sensing + presence radar + directional finder | ~$75 |
| Phase 2 — beacon | Directional emitter with horn antenna | ~$50 |
| Phase 3 — visualizer | Handheld screen; glasses later | ~$60 (+$399 for glasses) |
| Phase 4 — jammer | Noise blinder (legal caution) | ~$130 |
| Full "everything" kit | All of the above + UWB localization + point-cloud radar | **~$700** |

## The skills (for your AI agent)

Three OpenCode skills live in [`skills/`](skills/). They teach an agent how to help you build, source parts, and stress-test ideas for this project. To install them, copy the three folders into your project's `.opencode/skill/` directory (or `~/.opencode/skill/` for all projects):

```
wifi-hud/skills/wifi-hud-sensing/   → build & iterate sensor prototypes
wifi-hud/skills/parts-sourcing/     → shopping lists, substitutes, budgets
wifi-hud/skills/feasibility-review/ → check an idea against physics, cost, law
```

## Status

- Research done: Dec 2026. Prices verified against Digi-Key, Seeed, SparkFun/Adafruit, and FCC pages.
- Next action for you: read docs 01 and 02, then buy the Phase 0 parts listed at the bottom of [03-device-1-sensor-node.md](03-device-1-sensor-node.md).