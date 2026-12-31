# 01 — Architecture: Hardware → Wake Word → STT → Assistant → TTS

The desk box is five stages in one process. Each stage is a small, swappable
component behind a narrow interface, so nothing is load-bearing except the
order of the pipeline itself.

---

## How it works (the 30-second version)

1. The **XVF3800** sits on the desk's USB, enumerating as one USB audio
   device: a 16 kHz mono capture stream (four mics, already beamformed,
   noise-suppressed, echo-cancelled in hardware by the XMOS chip) and a
   playback stream into its 5 W amp.
2. The daemon feeds that capture stream to **openWakeWord**, which scores
   every 80 ms frame for the wake phrase. Everything before the wake word is
   discarded — nothing is transcribed, nothing leaves the box.
3. On detection it chimes, records until ~0.8 s of silence (hard cap 8 s),
   and hands the audio to **faster-whisper**, which transcribes locally.
4. The text goes to **basalt** — the same OpenAI-compatible LLM endpoint the
   backend uses (`LLM_URL`, default `http://192.168.86.78:8080/v1`, model
   `claude-local`) — with the household tools attached. Tool calls go to the
   repo's **MCP server** over streamable HTTP; shopping-list and recipe
   questions go to the backend's HTTP API until MCP tools exist for them.
5. The reply is streamed to **TTS** — Piper by default, Kokoro-82M if you
   want the nicer voice — and played out the XVF3800's speaker. Because the
   same board owns mic and speaker, hardware AEC means you can interrupt the
   assistant mid-sentence and the wake word still works while it talks.

---

## Stage 1 — Hardware

| Piece | Role | Notes |
|---|---|---|
| Raspberry Pi 5, 8 GB | The computer. Runs wake word, STT, TTS, the agent loop, and the MCP client. | 8 GB is comfortable: faster-whisper small + Piper + Kokoro all fit with room to spare. |
| reSpeaker XVF3800 | Ears and mouth. USB audio: 4-mic circular array + 5 W amp out. | XMOS XVF3800 does AEC, beamforming, de-reverberation, direction-of-arrival, VAD, AGC, and noise suppression **in hardware** — the Pi gets clean 16 kHz mono, not four raw channels. |
| 4 Ω / 5 W speaker element | The voice. Plugs into the board's JST speaker connector (PH 2.0). | Not included with the base board. The 3.5 mm AUX jack is the fallback if you'd rather use powered speakers. |
| Official 27 W USB-C PSU | Power. The Pi 5 plus the USB bus needs headroom. | A 15 W supply throttles the Pi under sustained load. |
| 64 GB microSD (A2, Class 10) | OS + models. | Whole stack is ~4 GB: OS ~1.5 GB, whisper base+small ~1 GB, Piper voices ~200 MB, Kokoro ~350 MB. |

Wiring is one USB-C cable (Pi ← XVF3800) and one speaker on the JST
connector. No soldering, no HAT, no enclosure required.

**Why the XVF3800 over a plain USB mic:** echo cancellation is the whole
game for a voice box. The assistant's own voice comes out of the speaker
sitting 20 cm from the mics; without hardware AEC the box would hear itself
and re-trigger. The XMOS chip cancels that before the samples ever reach the
Pi, which also makes barge-in (interrupting the assistant) trivial.

## Stage 2 — Wake word activation on the Pi 5

**Engine: openWakeWord** (default — free, no account, runs on the Pi 5 at
~30–60 ms per 80 ms frame, i.e. real-time with huge headroom). **Porcupine**
(Picovoice) is the optional alternative: slightly better accuracy, needs a
free access key, and custom phrases are made in the Picovoice Console instead
of by training.

The activation loop, concretely:

1. The daemon holds the XVF3800 capture stream open **forever** (16 kHz,
   mono, blocking reads of 1280 samples = 80 ms frames).
2. Each frame is scored by openWakeWord against the loaded model(s). Score
   above threshold (start at 0.5, tune between 0.4–0.7) with a 1-second
   debounce → wake detected.
3. The daemon plays a short chime (pre-generated WAV through the same
   playback stream), then records: VAD (webrtcvad, 30 ms frames) ends the
   utterance after 0.8 s of silence; a hard cap of 8 s protects against
   someone leaving the mic on.
4. Empty or sub-1-character transcript → back to step 1 silently.

**The phrase.** openWakeWord ships pretrained models ("hey jarvis", "alexa",
"hey mycroft", …) — use "hey jarvis" as the placeholder on day one. For the
real **"hey basalt"**, either train a custom openWakeWord model (the project's
training notebook; a few hundred positive samples of you saying the phrase)
or make it in the Picovoice Console if you go the Porcupine route. The wake
word is just config: `wake.model = path/to/model.onnx`, `wake.threshold = 0.5`.

**Barge-in.** While TTS is playing, the capture stream stays open. Hardware
AEC removes the assistant's own voice from the mic signal, so a wake word —
or sustained speech — interrupts playback and the box starts listening again.
This is free precisely because one board owns both ends of the audio path.

## Stage 3 — STT

**faster-whisper** (CTranslate2 backend of Whisper), int8, running locally:

- `base.en` — the latency pick: ~1–2 s for a short utterance on the Pi 5.
- `small.en` — the accuracy pick: ~2–4 s, still fine for conversation.

Start with `base.en`; switch to `small.en` if names ("Jordan", recipe
ingredients) keep coming out wrong. The model is downloaded once to
`~/.cache/huggingface` and never re-fetched. Language is pinned to English;
beam size 5; no timestamps needed for a voice turn.

## Stage 4 — The assistant (basalt)

The desk box does not have its own personality. It is a voice face for
**basalt**, the household assistant, and it talks to the same brain the rest
of the house uses:

- **LLM:** the OpenAI-compatible endpoint from `backend/app/core/config.py` —
  `LLM_URL` (default `http://192.168.86.78:8080/v1`), `LLM_MODEL` (default
  `claude-local`). One system prompt defines basalt's persona, the household
  facts it should assume, and the rule that spoken answers are short
  (two-to-three sentences; the user is standing in the kitchen, not reading).
- **Tools:** the MCP server's tools (see [03-mcp-integration.md](03-mcp-integration.md))
  are presented to the model as function schemas. If the local model supports
  native function calling, use it; otherwise the agent falls back to a
  JSON-in-prompt protocol (the model emits `{"tool": "...", "args": {...}}`
  in its reply, the agent parses and executes it, then feeds the result back).
  Both paths are ~20 lines each; the fallback exists because local models
  vary.
- **Household data that is not in MCP yet:** the shopping list and recipes
  live only in the backend's HTTP API (`/api/v1/shopping-list`,
  `/api/v1/recipes`). The agent calls those with httpx for now — "what's on
  the grocery list?" → `GET /api/v1/shopping-list`, read the names back.
  When MCP tools for them land in the repo, the agent switches over with no
  code change beyond the tool list.
- **Web search:** DuckDuckGo via the `ddgs` package, behind a
  `SearchProvider` protocol (`search(query, max_results) -> list[Result]`).
  Brave and Tavily drop in later as alternative implementations of the same
  protocol; config picks which one is live.

## Stage 5 — TTS and swapping voices

**Piper** is the default engine: fast on the Pi 5 (a sentence synthesizes in
well under a second of wall time), CPU-only, and its voices are single
`.onnx` files plus a `.json` config — the whole voice catalog is a directory
you can `scp` into.

**Kokoro-82M** is the optional upgrade: noticeably more natural, still runs
on the Pi 5 (a sentence takes ~1–3 s), installed as `kokoro` + onnxruntime.
Its voices are espeak-ng voice IDs plus a style vector, selected by name.

**How a voice swap works — the interface is one method:**

```python
class TTS:
    def speak(self, text: str) -> AudioStream: ...
```

- Piper implementation: config `tts.engine = piper`, `tts.voice =
  voices/en_US-lessac-medium.onnx`. Swapping voices = downloading a different
  `.onnx` + `.json` pair from the `rhasspy/piper-voices` catalog into
  `voices/` and pointing config at it. Restart the daemon (or send it
  SIGHUP — it reloads voices on signal). Custom voices train the same way
  (Piper's training script turns a handful of sentences into a new `.onnx`).
- Kokoro implementation: config `tts.engine = kokoro`, `tts.voice = af_heart`
  (or `am_michael`, `bf_emma`, …), `tts.speed = 1.0`. Swapping = changing one
  string.

Because both engines produce a WAV that goes down the same playback stream,
the voice is purely a config line — that is the entire "customizable output
voice" story. The default out of the box is Piper `en_US-lessac-medium`;
the demo voice people fall in love with is Kokoro `af_heart`.

---

## Failure modes and what the box does about them

| Failure | Behavior |
|---|---|
| LLM endpoint down | Chime twice, say "the brain is unreachable", keep listening. |
| MCP server unreachable | Answer household questions from cache-free honesty: "I can't reach the house data right now." Never invent a calendar entry. |
| Wake word false trigger | The chime + record window makes misfires cheap: empty transcript → silence → back to listening. |
| STT garbage | If the transcript is shorter than 2 characters or pure punctuation, treat as no input. |
| TTS voice file missing | Fall back to the default Piper voice and log it; never fail the turn. |
