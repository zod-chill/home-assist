# Desk Agent — A Voice Face for Basalt

A small box on the desk that listens for its wake word, hears you, and talks
back — with the same assistant ("basalt") that answers everywhere else. The
desk box is not a new brain: it is a **voice face**. Wake word in, speech out,
and every household question routed through the MCP server this repo already
builds.

Everything here is written to be built: bare board, no enclosure, one
afternoon of setup plus one evening of flashing. Prices verified Dec 2026.

---

## The vision, in one paragraph

A Raspberry Pi 5 sits on the desk with a reSpeaker XVF3800 clipped to it —
four microphones that hear you from five meters away, hardware echo
cancellation, and a five-watt speaker out. You say **"hey basalt"**. The box
chimes, records until you stop talking, transcribes it locally, hands the text
to the same LLM endpoint the rest of the house uses, and the assistant answers
out loud in whatever voice you picked. Questions about the household
("what's on tomorrow?", "remind me to…", "text me the grocery list") are
answered by calling the repo's MCP server over the network. Enclosure later;
the bare board works today.

## The pipeline, in one picture

```
 your voice
    │
    ▼
 [reSpeaker XVF3800]  4-mic array, hardware AEC / beamforming / noise suppression
    │  16 kHz mono over USB
    ▼
 [wake word]          openWakeWord listens for "hey basalt" (~50 ms/frame on the Pi 5)
    │  chime → record until ~0.8 s of silence (max 8 s)
    ▼
 [STT]                faster-whisper (base.en / small.en, int8) → text
    │
    ▼
 [assistant = basalt] OpenAI-compatible LLM (LLM_URL, model claude-local)
    │   ├─ MCP client → http://<host>:8081/mcp  (notifications, calendar, people, SMS)
    │   ├─ HTTP → backend /api/v1 (shopping list, recipes — until MCP tools exist)
    │   └─ search → DuckDuckGo (pluggable: Brave / Tavily later)
    ▼
 [TTS]                Piper (default) or Kokoro-82M (optional) — swappable voice files
    │
    ▼
 [XVF3800 speaker]    5 W out; AEC lets you interrupt mid-sentence
```

## Reading order

1. **[01-architecture.md](01-architecture.md)** — hardware, wake-word activation
   on the Pi 5, the voice pipeline end to end, and how voices swap in.
2. **[02-software-stack.md](02-software-stack.md)** — every package, the
   install sequence, config file, and the systemd unit.
3. **[03-mcp-integration.md](03-mcp-integration.md)** — exactly how the desk
   agent plugs into the MCP server: transport, config, client code, and which
   tools it calls for which voice requests.
4. **[04-shopping-list.md](04-shopping-list.md)** — every physical item,
   current prices, the total, and the optional extras.

## Budget at a glance

| Tier | What you get | Cost |
|------|--------------|------|
| Core | Pi 5 8 GB + XVF3800 + speaker + PSU + microSD — the whole working box | **~$171** |
| + cooler | Official active cooler for sustained whisper/LLM load | ~$179 |
| Full kit | Core + cooler + a cheap enclosure when you're ready | ~$200 |

## Decisions already made (do not re-litigate)

- **Board:** Raspberry Pi 5, 8 GB.
- **Audio:** reSpeaker XVF3800 — 4-mic XMOS array, hardware AEC, 5 m pickup,
  5 W speaker out (JST connector for a 4 Ω speaker; 3.5 mm AUX as fallback).
- **TTS:** Piper default, Kokoro-82M optional — both swappable voice files.
- **Search:** DuckDuckGo default, pluggable interface for Brave/Tavily later.
- **Enclosure:** deferred. Bare board is fine.

## Status

- Plan written: Dec 31, 2026. Prices checked against Seeed, Raspberry Pi
  stores, and Amazon listings.
- Next action for you: buy the parts in [04-shopping-list.md](04-shopping-list.md),
  flash Raspberry Pi OS Lite 64-bit, then follow [02-software-stack.md](02-software-stack.md)
  top to bottom.
