# 02 — Software Stack: Packages, Install, Config, Service

Everything below runs on the bare Pi 5. No Docker on the box — the desk agent
is one Python process plus a systemd unit. The heavy stuff (Postgres, the MCP
server, the backend) lives on the machine running `docker compose` at
`192.168.86.79`; the Pi is a client of all of it.

---

## OS

**Raspberry Pi OS Lite (64-bit)** — flash with Raspberry Pi Imager, enable
SSH, set the hostname (`desk-agent`), and let Imager configure Wi-Fi or plug
in Ethernet. 64-bit matters: every wheel below is aarch64.

Update once: `sudo apt update && sudo apt full-upgrade -y`.

## System packages

```bash
sudo apt install -y python3-venv python3-pip \
    libportaudio2 alsa-utils portaudio19-dev \
    espeak-ng libsndfile1
```

- `alsa-utils` — `arecord`/`aplay` for verifying the XVF3800 before any
  Python exists.
- `espeak-ng` — Kokoro's phonemizer dependency.
- `libsndfile1` — WAV I/O for Piper and the chime.

## Python packages (one venv, installed with uv)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv venv /home/pi/desk-agent/.venv --python 3.12
uv pip install --python /home/pi/desk-agent/.venv/bin/python \
    openwakeword \
    faster-whisper \
    piper-tts \
    sounddevice \
    webrtcvad \
    numpy \
    mcp \
    openai \
    httpx \
    ddgs \
    pydantic-settings \
    python-dotenv
```

Optional, only if you take the Kokoro tier:

```bash
uv pip install --python /home/pi/desk-agent/.venv/bin/python \
    kokoro onnxruntime
```

What each one is for:

| Package | Role |
|---|---|
| `openwakeword` | Wake-word scoring on the capture stream. Ships pretrained models; custom "hey basalt" model drops into the same loader. |
| `faster-whisper` | Local STT (CTranslate2). `base.en` int8 by default. |
| `piper-tts` | Default TTS engine. Voice `.onnx` files live in `voices/`. |
| `kokoro` + `onnxruntime` | Optional TTS engine (Kokoro-82M). |
| `sounddevice` | One library for both the XVF3800 capture and playback streams (PortAudio over ALSA). |
| `webrtcvad` | End-of-utterance detection while recording. |
| `mcp` | The official MCP Python SDK — the same package the repo's server uses (`mcp<2`), client side. Streamable-HTTP transport. |
| `openai` | The LLM client — the endpoint is OpenAI-compatible, so this is the smallest possible client. |
| `httpx` | Backend HTTP API calls (shopping list, recipes) and health checks. |
| `ddgs` | DuckDuckGo search behind the `SearchProvider` protocol. |
| `pydantic-settings` | The agent's config file, same style as `backend/app/core/config.py`. |

## Audio check before any code

The XVF3800 enumerates as one USB audio device with capture and playback:

```bash
arecord -l                 # should list "reSpeaker XVF3800" (card X, device 0)
aplay -l                   # same card, playback device
arecord -D hw:X,0 -f S16_LE -r 16000 -c 1 -d 3 test.wav   # talk into it
aplay -D hw:X,0 test.wav                                # should come out of the speaker
```

If the speaker is silent, check the JST connector (and the volume:
`alsamixer`, F6 to pick the card, arrow keys up).

## The agent's config

`/home/pi/desk-agent/.env` — one file, read by pydantic-settings:

```dotenv
# --- assistant brain (same endpoint the backend uses) ---
DESK_LLM_URL=http://192.168.86.78:8080/v1
DESK_LLM_MODEL=claude-local

# --- household data ---
DESK_MCP_URL=http://192.168.86.79:8081/mcp
DESK_BACKEND_URL=http://192.168.86.79:8000

# --- voice ---
WAKE_MODEL=wake/hey_jarvis.onnx      # swap for the trained hey_basalt model
WAKE_THRESHOLD=0.5
TTS_ENGINE=piper                     # piper | kokoro
TTS_VOICE=voices/en_US-lessac-medium.onnx   # kokoro: af_heart, am_michael, ...
TTS_SPEED=1.0

# --- STT ---
STT_MODEL=base.en                    # base.en | small.en

# --- search ---
SEARCH_PROVIDER=duckduckgo           # duckduckgo | brave | tavily (later)
```

## The systemd unit

`/etc/systemd/system/desk-agent.service`:

```ini
[Unit]
Description=Desk agent — voice face for basalt
After=network-online.target
Wants=network-online.target

[Service]
User=pi
WorkingDirectory=/home/pi/desk-agent
ExecStart=/home/pi/desk-agent/.venv/bin/python -m desk_agent
Restart=on-failure
RestartSec=3
EnvironmentFile=/home/pi/desk-agent/.env

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now desk-agent
journalctl -u desk-agent -f        # watch it wake
```

SIGHUP reloads voices and config without dropping the audio stream — that is
how a voice swap lands in production.

## Install order (the whole afternoon)

1. Flash OS, SSH in, apt packages above.
2. `arecord`/`aplay` check — hear the speaker work before Python exists.
3. Create the venv, install the Python packages.
4. Download voices: Piper `en_US-lessac-medium` (.onnx + .json) into
   `voices/`; generate the chime WAV once.
5. Write `.env`, start the daemon, say the wake word.
6. Only then tune: threshold, STT model, voice.
