# Cutline Studio

**AI-powered vertical video clipping and subtitling studio for Telugu & Tanglish creators.**

Cutline Studio transforms long-form YouTube videos, podcasts, and local footage into high-retention 9:16 vertical shorts (1080×1920) optimized for YouTube Shorts, Instagram Reels, and TikTok.

---

## Features

- **Smart Retention Analysis**: Identifies 30–40s viral highlights using structured Gemini AI or offline heuristic ranking based on curiosity hooks, pacing, and keyword density.
- **Telugu & Tanglish Caption Engine**: Transliterates native Telugu script into readable Tanglish (Latin) or preserves native Telugu typography using bundled Noto Sans Telugu and Noto Color Emoji fonts.
- **High-Performance Single-Pass Rendering**: FFmpeg single-encode pipeline with downscaled background blur, reducing render time by over 50%.
- **Bounded Concurrency Job Queue**: Thread-safe render queue prevents server overloading with real-time frame progress tracking.
- **Local & YouTube Support**: Paste any YouTube URL or upload raw video files (`.mp4`, `.mov`, `.mkv`, `.webm`) directly.
- **Companion Subtitle Export**: Generates time-aligned `.srt` files alongside every rendered `.mp4`.

---

## Requirements

- **Python**: 3.10 or higher
- **FFmpeg & FFprobe**: Must be installed and available on system `PATH`
- **Pillow with libraqm** (recommended): For complex Telugu conjunct shaping
- **Google Gemini API Key** (optional): For AI-driven clip discovery

---

## Quickstart

### 1. Clone & Set Up Virtual Environment

```bash
git clone https://github.com/saik96696/clipper-Cutline-Studio.git
cd clipper-Cutline-Studio

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-clipmax.txt
```

### 2. Configure Environment (Optional)

Create a `.env` file in the root directory:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
PORT=8080
HOST=127.0.0.1
RENDER_WORKERS=1
MAX_UPLOAD_MB=2048
```

### 3. Launch the Studio

```bash
python -m app.backend.app
```

Open your browser at `http://127.0.0.1:8080`.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | `None` | Google Gemini API key for structured highlight extraction |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model for transcript analysis |
| `HOST` | `127.0.0.1` | Network interface to bind (defaults to loopback for security) |
| `PORT` | `8080` | Port number for the web interface |
| `CUTLINE_TOKEN` | `None` | Required authentication token if `HOST` is non-loopback |
| `RENDER_WORKERS` | `1` | Maximum parallel FFmpeg rendering workers |
| `MAX_UPLOAD_MB` | `2048` | Maximum video file upload size in megabytes |

---

## Security & Privacy

- **Local-First Processing**: Media files and transcripts remain local on disk in `app/uploads/` and `app/outputs/`.
- **Restricted Network Binding**: Binds to `127.0.0.1` by default. Non-loopback deployments require `CUTLINE_TOKEN` header authentication on all write endpoints.
- **Protected File Downloads**: API routes restrict downloads strictly to rendered `.mp4` and `.srt` files within output boundaries.
- **Safe Cookie Storage**: YouTube `cookies.txt` files are written with restricted `0600` POSIX permissions and excluded from git tracking.

---

## Troubleshooting

### FFmpeg Missing
Install FFmpeg with standard package managers:
- **macOS**: `brew install ffmpeg`
- **Ubuntu/Debian**: `sudo apt update && sudo apt install -y ffmpeg`
- **Windows**: Install via `winget install Gyan.FFmpeg` or Chocolatey.

### Telugu Conjunct Shaping (libraqm)
If Telugu characters appear disconnected, install `libraqm`:
- **macOS**: `brew install libraqm`
- **Ubuntu/Debian**: `sudo apt install -y libraqm0`

### YouTube Bot Verification ("Sign in to confirm you're not a bot")
YouTube frequently gates automated requests. To resolve:
1. Export your YouTube session cookies to `cookies.txt` using browser extensions like *Get cookies.txt LOCALLY*.
2. Paste or upload `cookies.txt` in the Cutline Studio **Settings ⚙️** modal.
3. Alternatively, use the **Upload Video** tab to process downloaded files directly.

---

## Architecture & Built On

Cutline Studio is built on the open-source faceless vertical video architecture inspired by [claude-faceless-shorts-creator](docs/UPSTREAM_README.md) (MIT License). Cutline Studio extends this with an interactive Flask studio, Telugu/Tanglish linguistic transliteration, real-time preview canvas, and single-pass FFmpeg rendering.
