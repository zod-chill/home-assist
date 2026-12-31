---
name: vaporwave-theme
description: The portable vaporwave theme for terminal-velocity — tokens, motion, component map, and rules for carrying the look into any project or framework.
---

# vaporwave theme

A framework-agnostic theme layer: plain CSS custom properties plus keyframes. Copy
`src/theme/tokens.css` and `src/theme/motion.css` into any project and the look
travels with it — no build step, no Tailwind, no React required.

## Palette

| token | value | use |
| --- | --- | --- |
| `--vw-void` / `--vw-void-2` / `--vw-void-3` | #0b0618 / #150b30 / #1e1040 | ground, panel glass over it |
| `--vw-aqua` → `--vw-pink` | #64f4e0 → #ff7ac8 | the dolphin gradient, primary accents |
| `--vw-magenta` | #ff2e97 | the 蒸気波 sign, click pulses |
| `--vw-cyan` | #2de2e6 | checker floor, sweep line |
| `--vw-lavender` | #b967ff | backdrop washes, hover |
| `--vw-peach` | #ffb8a5 | warm secondary accents |
| `--vw-cream` / `--vw-cream-dim` / `--vw-muted` | #efe6ff / #b9a8d9 / #7e6fa3 | text ramp |
| `--vw-chrome` | gradient | busts, dividers, metallic edges |
| `--vw-line` / `--vw-line-bright` | #3a2a66 / #5c4499 | panel borders |
| `--vw-checker-a` / `--vw-checker-b` | #2de2e6 / #ff7ac8 | horizon checkerboard |

## Type

- `--vw-font-display` — VT323, signage and big headings only.
- `--vw-font-mono` — IBM Plex Mono, labels/buttons/meta, uppercase at 0.2em–0.35em tracking.
- `--vw-font-sans` — Inter, body text 14–16px, generous line-height.

## Motion

- One easing everywhere: `--vw-ease` = cubic-bezier(0.22, 1, 0.36, 1).
- Durations: `--vw-dur-fast` 0.3s, `--vw-dur` 0.6s, `--vw-dur-slow` 0.9s.
- Stagger: `--vw-stagger` 90ms between revealed elements.
- Keyframes in `motion.css`: `vw-reveal` (rise-in), `vw-flicker` (neon warm-up),
  `vw-scan` (scanline drift), `vw-checker` (floor scroll), `vw-eq` (equalizer),
  `vw-spin` (ambient rotation), `vw-pulse` (button click decay).
- Everything collapses under `prefers-reduced-motion: reduce`.

## Component map (this repo)

- `EntrySequence` — sweep → 蒸気波 flicker → dolphin draw-in → dissolve; click skips.
- `ClockBar` — top status bar: title, live clock, status dots.
- `ModuleRail` — left vertical icon nav.
- `DolphinGlobe` — canvas wireframe dolphin; drag to spin, click to flick, DPR-aware,
  pauses on `document.hidden`.
- `SignalList` / `StatusPanel` — right column: transmission log + system readouts.
- `TabNav` — bottom horizontal nav.
- `PulseButton` — aqua outline, magenta pulse on click, never filled.
- `Scanlines` / `CheckerFloor` — ambient layers at z -5 / -10.
- Posts render as PIP-BOY panels: double border, corner ticks, mono labels.

## Rules of use

1. Glow, never flat — every active element carries shadow in its own color.
2. Buttons are outlines; panels are double-bordered glass; nothing is ever filled.
3. Depth order: floor → scanlines → content → chrome. Scanline opacity stays low.
4. No new colors: everything derives from the tokens above.
5. Reduced motion is not optional: every animation needs a guard.