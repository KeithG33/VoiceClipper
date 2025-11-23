VoiceClipper MVP
=================

A minimal desktop-side helper that ingests a local RTMP stream from OBS, keeps a rolling buffer, listens to your microphone for commands such as “clip that” or “clip the last 30 seconds”, and saves MP4 clips of the requested window.

Project Layout
--------------

```
.
├── .env.example            # Copy to .env and tweak if needed
├── README.md
├── requirements.txt
├── docker-compose.yml      # Spins up nginx-rtmp for OBS
├── rtmp_server/nginx.conf
└── app
    ├── __init__.py
    ├── audio_listener.py   # Streams mic audio into Vosk ASR
    ├── clip_manager.py     # Maintains FFmpeg rolling buffer + clips
    ├── command_parser.py   # Detects “clip that / clip last N” phrases
    ├── config.py           # Loads env vars, defaults, directories
    └── main.py             # Entry point
```

Prerequisites
-------------

- Python 3.10+.
- FFmpeg installed and available on your `PATH`.
- Docker + Docker Compose (for the bundled nginx-rtmp server).
- PortAudio back-end for microphone capture (install `portaudio` via your OS package manager).
- A Vosk speech model downloaded locally (e.g., `vosk-model-small-en-us-0.15`).

Installation
------------

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and update anything you need. **Set `VOSK_MODEL_PATH`** to the folder containing the Vosk model you downloaded.

Running the RTMP Server
-----------------------

Start the bundled nginx-rtmp container:

```bash
docker compose up -d
```

It exposes `rtmp://localhost:1935/live` (stats UI at http://localhost:8080/stat). The included config restricts publishing to local clients.

Configure OBS
-------------

1. In OBS, open **Settings → Stream**.
2. Service: *Custom...*
3. Server: `rtmp://localhost:1935/live`
4. Stream key: `stream`
5. Start streaming. OBS will now publish to both your real destination (if you configure multi-output) and the local buffer endpoint.

Running the App
---------------

```bash
python -m app.main
```

What Happens:

1. `app.clip_manager` spawns FFmpeg which ingests `RTMP_URL` and writes small `.ts` files into `buffer/`, keeping roughly `MAX_BUFFER_SECONDS` seconds of history.
2. `app.audio_listener` captures your headset mic via `sounddevice`, feeds it into Vosk, and maintains ~10 seconds of recent transcript.
3. `app.command_parser` scans that rolling transcript for:
   - `clip that`
   - `clip it`
   - `clip the last <N> seconds`
   - `clip last <N> seconds`
4. When a command is detected, `ClipManager` concatenates the necessary segments and trims them into `clips/clip_<timestamp>.mp4`.

Check the console for ASR output, parsed commands, and FFmpeg logs. Generated clips land in the directory pointed to by `CLIP_OUTPUT_DIR` (defaults to `./clips`).

Configuration
-------------

Environment variables (see `.env.example`):

- `DEFAULT_CLIP_SECONDS` – length for “clip that/it” (default 20).
- `MAX_BUFFER_SECONDS` – rolling buffer size (default 120).
- `SEGMENT_SECONDS` – FFmpeg segment duration (default 2).
- `RTMP_URL` – OBS ingest URL (default `rtmp://localhost:1935/live/stream`).
- `CLIP_OUTPUT_DIR`, `BUFFER_DIR` – directories for clips and temp segments.
- `TRANSCRIPT_WINDOW_SECONDS` – transcript history used for command parsing.
- `VOSK_MODEL_PATH` – **required** path to your Vosk model folder.

Known Limitations
-----------------

- FFmpeg clip trimming re-encodes the final MP4 to guarantee the requested duration; adjust presets in `clip_manager.py` if you need lossless copies.
- The ASR accuracy depends on the chosen Vosk model and microphone quality.
- Ensure OBS keeps the RTMP stream alive; otherwise FFmpeg will exit and the buffer will stop filling. Restart the app if that happens.
