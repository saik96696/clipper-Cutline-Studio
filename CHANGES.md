# Cutline Studio — Fix Plan Changelog

This document tracks all modifications, security hardening, performance improvements, and repository hygiene applied to Cutline Studio following the audit of commit `6e9a80e`.

---

## Summary of Phases Completed

### Phase 0: Baseline Setup
- **0.1 Virtualenv & Dev Dependencies**: Added `requirements-dev.txt` with `pytest>=8.0.0` and `pytest-anyio`.
- **0.2 Isolated Test Fixture**: Created `tests/conftest.py` with an isolated Flask test client redirecting uploads, outputs, and sample paths to temporary test directories.
- **0.3 Baseline Video Fixture**: Generated a 34-second 720p H.264/AAC test video in `tests/fixtures/sample.mp4` (excluded from git).
- **0.4 Baseline Render Benchmark**: Recorded initial 30s clip render time of **16.08 seconds**.

### Phase 1: Security Hardening
- **S1 Arbitrary File Download Prevention**:
  - `/api/download/<filename>` strictly limited to `app/outputs/` for `.mp4` and `.srt` files.
  - Added `/api/media/<filename>` for previewing uploaded source media from `UPLOAD_DIR` and `SAMPLES_DIR`.
  - Dot-files rejected and unknown API paths return JSON 404.
- **S2 Network Exposure & Token Authentication**:
  - Default server binding restricted to `127.0.0.1` (loopback).
  - Non-loopback `HOST` requires `CUTLINE_TOKEN` environment variable and `X-Cutline-Token` header on POST routes.
  - CR/LF stripped from settings writes; `.env` and `cookies.txt` written with secure `0600` permissions.
- **S3 Secret & Generated File Untracking**:
  - Configured `.gitignore` to ignore `app/uploads/*`, `app/outputs/*`, `app/samples/*`, `cookies*.txt`, and `.env`.
  - Preserved folder anchors with `.gitkeep`.
- **S4 Path Traversal Protection**:
  - Validated video filenames with `os.path.basename` and verified `os.path.realpath` containment.
- **S5 Frontend XSS Injection Mitigation**:
  - Replaced unescaped `innerHTML` caption and library card interpolation with `escapeHtml` and DOM `textContent`.

### Phase 2: Feature Repairs & Multi-Script Engine (B0–B6)
- **B0 JSON API Error Responses**:
  - Implemented Flask error handlers for 400, 404, 405, 413, and 500 returning consistent `{ "success": false, "error": ... }` JSON.
- **B1 Video Upload Endpoint**:
  - Implemented `POST /api/upload-video` handling multipart uploads with extension/size validation and metadata extraction.
  - Integrated `app/backend/transcriber.py` stub with heuristic fallback.
- **B2 Tanglish Transliteration Endpoint**:
  - Implemented `POST /api/convert-tanglish` splitting long lines into max 5-word bursts with strictly increasing times.
  - Added visible error handling in frontend.
- **B3 Transcript Windowing & Caching**:
  - Full transcripts exceeding 120k characters split into ~8-minute windows with 30s overlap.
  - Added disk caching under `app/uploads/analysis_<id>_<hash>.json`.
  - Configurable `MAX_GEMINI_CALLS` (default 12).
- **B4 Gemini Schema & Local Subtitle Slicing**:
  - Structured output using Pydantic `GeminiClipItem` schema.
  - Replaced Gemini subtitle generation with local `slice_and_rebase()` snapping to genuine transcript segments.
  - Configurable `GEMINI_MODEL` (default `gemini-2.5-flash`).
- **B5 Realistic Scoring**:
  - Removed artificial score floors (65 floor) and hardcoded 90s; scores strictly derived from speech pacing, numbers, and keyword density.
  - Added `source: 'gemini' | 'heuristic'` badge indicators on clip cards.
- **B6 Telugu-First Caption Engine**:
  - Multi-script detection for Telugu, Tamil, and Latin.
  - Full Telugu romanization using `indic-transliteration` with casual Latin simplification.
  - Fixed Tamil letter sequence matching (`பறவை` and `றெண்டு` output 0 Tamil code points).
  - Replaced Tamil-only hook defaults with language-keyed `HOOKS` dictionary prioritizing Telugu.
  - Word-boundary keyword matching for Latin text and token matching for Telugu.

### Phase 3: Rendering & Reliability (R1–R6)
- **R1 Single-Pass FFmpeg Pipeline**:
  - Merged formatting, downscaled background blur (scale to 135x240, boxblur=4:2, bicubic upscale to 1080x1920), and overlay compositing into a single FFmpeg encode pass.
  - Real-time progress tracking via `-progress pipe:1`.
  - **Benchmark**: Render time dropped from **16.08s to 7.43s (53.8% speedup)**.
- **R2 Bundled Open Source Fonts**:
  - Bundled Noto Sans Telugu (Regular & Bold), Noto Sans Latin Bold, and Noto Color Emoji under `app/fonts/`.
  - Added `app/fonts/LICENSES.md`.
  - PIL Raqm check at startup for Telugu conjunct shaping.
- **R3 Accurate Stream Selection**:
  - `ffprobe -select_streams v:0` for video stream probing with independent audio stream verification.
- **R4 Bounded Render Job Queue**:
  - Thread-safe job queue backed by `ThreadPoolExecutor(max_workers=RENDER_WORKERS)`.
  - Automatic purging of completed tasks older than 1 hour.
- **R5 Input Validation**:
  - Comprehensive range and type checks on `/api/render-short` and `/api/analyze-url`.
- **R6 Accurate Documentation**:
  - Corrected claims regarding word-level karaoke vs line caption formatting.

### Phase 4: Repository Hygiene (H1–H5)
- **H1 Documentation**:
  - Moved upstream template README to `docs/UPSTREAM_README.md`.
  - Wrote production Cutline Studio `README.md` covering architecture, configuration, and security.
- **H2 Sample Media Reorganization**:
  - Moved root `.mp4` and `.mp3` sample files to `app/samples/`.
  - Untracked from git index and added ignore rules.
- **H3 Third-Party Cleanup & Metadata Sidecars**:
  - Removed hardcoded video ID special-cases in `youtube_downloader.py`.
  - Created automatic `transcript_<id>.meta.json` sidecar extraction.
  - Relocated example batch script to `scripts/render_top_clips_example.py` with JSON config argument support.
- **H4 Dependency Clean**:
  - Removed unused `requests` package; pinned compatible ranges in `requirements-clipmax.txt`.
  - Removed root `.gitkeep`.
- **H5 Changelog**:
  - Created this comprehensive `CHANGES.md`.

---

## Git History Notice
The ~75MB sample media files previously committed in the root repository history have been untracked from the working tree. If you wish to purge them completely from past git commit objects to reduce repository clone size, you can run:

```bash
git filter-repo --path-glob '*.mp4' --path-glob 'sample_*.mp3' --invert-paths
```
*(Ensure all collaborators coordinate before running history rewriting tools).*
