# 04 — Shopping List: Every Physical Item

Prices checked Dec 31, 2026 against Seeed Studio, the Raspberry Pi store,
and Amazon listings. Street prices drift; the totals below are what you should
expect to pay, not gospel.

---

## Core — the working box (~$171)

| # | Item | What it is for | Price | Where |
|---|------|----------------|-------|-------|
| 1 | **Raspberry Pi 5, 8 GB** | The computer: wake word, STT, TTS, agent loop, MCP client. | **$80** (MSRP; 2026 street prices run above it — buy at MSRP if a store honors it) | raspberrypi.com / authorized resellers |
| 2 | **reSpeaker XVF3800** | Ears and mouth: 4-mic XMOS array, hardware AEC, 5 m pickup, 5 W amp out. | **~$62** (street range $60–72) | Seeed Studio |
| 3 | **4 Ω / 5 W speaker element, JST PH 2.0 pigtail** | The voice. Plugs into the XVF3800's JST speaker connector; not included with the base board. | **~$5** | Amazon / Seeed |
| 4 | **Official Raspberry Pi 5 27 W USB-C power supply** | Power. A 15 W supply throttles the Pi under sustained load. | **$12** | raspberrypi.com |
| 5 | **64 GB microSD, A2 / Class 10** | OS + whisper models + voices (~4 GB total). | **~$12** | Amazon (SanDisk Ultra / Samsung EVO Select) |

**Core total: ~$171.**

## Optional

| Item | Why you might | Price |
|------|---------------|-------|
| Official Raspberry Pi 5 active cooler | Sustained whisper/LLM load on a bare board; quiet, clips on with the existing heatsink. | ~$8 |
| Enclosure / case | Deferred by decision — but when you want the box to look intentional: a small desk vented case fits the bare board + XVF3800. | $15–25 |
| Powered speakers (3.5 mm AUX) | Zero-solder alternative to the JST speaker if you already own desk speakers. | $0 if owned |
| USB-C cable, 1 m | Pi ↔ XVF3800. Usually bundled with the board; have one anyway. | ~$4 |
| Second XVF3800 | A voice face in a second room later. | ~$62 |
| Porcupine license (Picovoice) | Optional wake-word engine; free for personal use, custom "hey basalt" made in their Console. | $0 |

**Full kit (core + cooler + cheap case): ~$200.**

## You already own (do not buy)

- Wi-Fi / Ethernet — the Pi is a LAN client; the MCP server, backend, and
  LLM endpoint all live on the home network.
- A keyboard + monitor, at least once — first boot and the `arecord`/`aplay`
  audio check are much easier with a terminal in front of you. Any USB or
  HDMI screen works; after that, SSH.

## Ordering notes

- Buy the XVF3800 and the speaker element from the same vendor if possible —
  the JST PH 2.0 pigtail fit is standard, but matching vendors saves shipping.
- The microSD must be A2-rated: the agent reads model files randomly while
  the wake-word loop runs; A1 cards stutter under that mix.
- Skip any "kit" that bundles a case you won't use yet — the bare board is
  the plan, and the case can wait for the enclosure decision.
