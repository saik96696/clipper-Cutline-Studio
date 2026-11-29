# Cutline Studio: Fix Plan for Antigravity
Prompt document · based on a code review of commit 6e9a80e · prepared November 29, 2026

## How to use this document
Save it in the repo root as FIX_PLAN.md (or paste it whole) and tell the agent: Read FIX_PLAN.md and execute it phase by phase, following the rules below. Do Phases 0 to 4 first. Phase 5 is feature work to run afterwards, one item at a time.

## Rules for the agent
You are fixing a Flask + vanilla JS app called Cutline Studio (some code still labels it ClipMax Tanglish AI). Follow these rules throughout:
- **Scope.** Edit only `app/`, `render_top_clips.py`, `requirements-clipmax.txt`, `.gitignore`, `README.md`, and new files you add (tests, docs, scripts). Do not edit the upstream template folders: `shorts/`, `ai-shorts/`, `vox-shorts/`, `remotion/`, `tools/`, `media/`, `.claude/`, `.agents/`, `brand.md`, `IDEAS.md`, `LICENSE`.
- **Commits.** One phase = one or more small commits, message prefix `fix(phase-N):`. Never push. Never rewrite git history (no filter-repo, no force push, no rebase of existing commits).
- **Verify every item.** Run the item's acceptance check and report pass or fail. If a check needs a Gemini key or live YouTube access, write a unit test with mocks instead and say so.
- **Secrets.** Never print, log or commit .env or cookie contents. Use dummy values in tests.
- **No deleting user files.** Untracking from git (`git rm --cached`) is fine. Deleting videos, transcripts or SRTs from disk is not.
- **Ambiguity.** Choose the safest option, record the assumption in CHANGES.md, and continue.
- **Compatibility.** Keep the current UI look and API response shapes unless an item says otherwise.

## Project context
Run from the repo root: `python -m app.backend.app` (port 8080, PORT env overrides). Needs ffmpeg and ffprobe on PATH. Dependencies are in requirements-clipmax.txt.
Backend: `app/backend/app.py` (routes), `youtube_downloader.py` (yt-dlp and transcripts), `retention_analyzer.py` (Gemini plus heuristic clip finder), `tanglish_engine.py` (transliteration, caption chunking, hook text), `video_renderer.py` (ffmpeg and Pillow).
Frontend: `app/static/index.html`, `app/static/js/app.js`, `app/static/css/style.css`.
Audience: creators making Telugu and Telugu-English shorts. Telugu is the priority language. Tamil support is secondary.
Line numbers below refer to commit 6e9a80e and are approximate. Re-read the code before editing.

## Phase 0: Baseline
- 0.1 Create a virtualenv, install requirements-clipmax.txt plus pytest. Add requirements-dev.txt containing pytest.
- 0.2 Add tests/ with a Flask test-client fixture that points upload, output and workspace paths at a temp directory, so tests never touch the real .env or real uploads.
- 0.3 Generate a test video for later checks (do not commit it): `ffmpeg -f lavfi -i testsrc2=size=1280x720:rate=30:duration=34 -f lavfi -i sine=frequency=440:duration=34 -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest tests/fixtures/sample.mp4`
- 0.4 Record a baseline render time for a 30 s clip with the current code (time the render) so Phase 3 can be compared against it.

## Phase 1: Security
- **S1. Arbitrary file download (app.py, download_file, ~lines 292-303)**
  - Problem. The route searches OUTPUT_DIR, UPLOAD_DIR and the repo root by file name. GET /api/download/.env returns the API key file and GET /api/download/cookies.txt returns the user's YouTube session cookies. This was reproduced.
  - Change.
    - `/api/download/<filename>` serves only from OUTPUT_DIR, only .mp4 and .srt, rejects any name that starts with a dot, and uses send_from_directory.
    - Add `/api/media/<filename>` for source-video preview. It serves only from UPLOAD_DIR and the samples folder (see H2), only .mp4 .mov .webm .mkv, same checks. Update app.js (~line 419, const videoSrc = ...) to use /api/media/.
    - Keep the static route, but make sure unknown /api/... paths return a JSON 404.
  - Acceptance. With a dummy .env in the repo root and a dummy app/uploads/cookies.txt: /api/download/.env, /api/download/cookies.txt and /api/media/cookies.txt all return 404, while a real rendered .mp4 in the outputs folder returns 200. Add these as pytest cases.
- **S2. Network exposure and unauthenticated writes (app.py ~75-116 and ~306-309)**
  - Problem. The server binds to 0.0.0.0, and /api/save-settings and /api/save-cookies accept writes from anyone who can reach the port.
  - Change.
    - Default host is 127.0.0.1. A HOST env var overrides it.
    - If HOST is not loopback, require a CUTLINE_TOKEN env var, refuse to start without it, and require header X-Cutline-Token on every POST route.
    - In save-settings, strip CR and LF from the key value (prevents injecting extra lines into .env). Write .env and cookies.txt with file mode 0600.
    - Never return key or cookie contents in any response.
  - Acceptance. Default start listens on 127.0.0.1 only. Posting a key value containing a newline followed by EVIL=1 produces exactly one GEMINI_API_KEY= line in .env.
- **S3. Secrets and generated files can be committed (.gitignore)**
  - Problem. .gitignore lists app/cookies.txt, but the app writes app/uploads/cookies.txt.
  - Change.
    - Ignore app/uploads/* and app/outputs/* (keep !app/uploads/.gitkeep and !app/outputs/.gitkeep, and add those files), plus .env, *.env, cookies*.txt.
    - Run git ls-files app/uploads app/outputs. For everything generated that is tracked (transcript JSON, SRTs, test PNGs) run git rm --cached and leave the files on disk.
  - Acceptance. git check-ignore -v app/uploads/cookies.txt matches a rule, and git status stays clean after creating a dummy cookies file.
- **S4. Path traversal in render (app.py ~214 and ~235-241)**
  - Problem. The client-supplied filename is joined into the workspace and upload folders unchecked, so ../../../etc/passwd resolves to a real file.
  - Change. Reduce to os.path.basename, require an allowed video extension, resolve with os.path.realpath, and require the result to be inside UPLOAD_DIR or the samples folder. Otherwise return 400 JSON and start no thread.
  - Acceptance. A render request with filename ../../../etc/passwd returns 400 and no render task is created.
- **S5. HTML injection in the frontend (app.js ~460, ~479 and library cards ~698-715)**
  - Problem. Caption text (from YouTube or Gemini) is inserted with innerHTML unescaped in the live preview. Library cards insert filename and video_url into attributes unescaped.
  - Change. Build these with createElement and textContent, or pass values through escapeHtml, and use encodeURIComponent for URLs.
  - Acceptance. A caption whose text is an img tag with an onerror handler is displayed as literal text and nothing executes.

## Phase 2: Broken and misleading features
- **B0. Every API error must be JSON**
  - Add Flask error handlers for 400, 404, 405, 413 and 500 (and a generic exception handler) returning {success: false, error: ...}. The frontend calls res.json() and currently fails with an HTML error page.
- **B1. Missing /api/upload-video (frontend calls it at app.js ~256)**
  - Change. Implement POST /api/upload-video, multipart field video.
  - Validate extension (.mp4 .mov .mkv .webm) and size (MAX_UPLOAD_MB, default 2048, via MAX_CONTENT_LENGTH).
  - Save to UPLOAD_DIR under a uuid file name; keep the original name only as the display title.
  - Read info with renderer.get_video_info.
  - Uploads have no transcript. Add transcribe(path) in a new app/backend/transcriber.py that returns [] for now (Phase 5.1 fills it in). If the result is empty, return heuristic clips with empty subtitles, has_captions: false, and a message the UI shows (for example: No captions found. Enable AI transcription).
  - Response shape must match /api/analyze-url: {success, video_info: {id, title, duration, thumbnail, channel, url, filename, has_captions}, clips}.
  - Acceptance. Uploading the test video returns success: true; uploading a text file returns 400 JSON; the Upload tab shows clips with no console errors.
- **B2. Missing /api/convert-tanglish (frontend calls it at app.js ~562)**
  - Change. POST {subtitles: [{start, end, text}], caption_mode?: ...} returns {success: true, subtitles: [...]} using the updated optimize_subtitle_segments_for_shorts (see B6). Make the frontend handle success: false with a visible message.
  - Acceptance. A 12-word line is split into chunks of at most 5 words with strictly increasing, non-overlapping times.
- **B3. Gemini only sees the first 120 segments (retention_analyzer.py ~245)**
  - Problem. transcript_segments[:120] means long videos are only analyzed at the start (the sample interview has roughly 3,500 segments).
  - Change.
    - Send the full transcript. If the formatted text is longer than about 120k characters, split into overlapping windows (about 8 minutes, 30 s overlap), analyze each, merge, and drop clips that overlap by more than 10 s (keep the higher score).
    - Cap the number of calls with MAX_GEMINI_CALLS (default 12).
    - Cache results in app/uploads/analysis_<videoid>_<hash>.json.
- **B4. Gemini-written subtitles have unreliable timing (retention_analyzer.py ~248-291)**
  - Problem. The prompt never says whether subtitle times are absolute or relative to the clip, and the Gemini path does not rebase them (the heuristic path does), so captions can fall outside the clip and never show.
  - Change.
    - Stop asking Gemini for subtitles. Ask only for: title, start_time, end_time, virality_score, retention_score, info_density_score, hook_strength, hook_reason, value_takeaway, top_banner_text, badge_text, callout_text. Use the SDK's structured output (response_schema) instead of free-form JSON.
    - Build subtitles locally with a shared helper slice_and_rebase(segments, start, end) that slices the real transcript and rebases times to t - start. Use it in both the Gemini and heuristic paths.
    - Snap start to the start of the nearest segment at or before it, and end to the end of the nearest segment at or after it. If the clip exceeds the max duration, drop trailing segments rather than cutting mid-segment.
    - Clamp to [0, video_duration], discard clips shorter than 15 s, and make the model name configurable (GEMINI_MODEL env, keep the current value as default).
  - Acceptance. A unit test with a mocked Gemini response using absolute times yields subtitles that all lie within [0, clip duration].
- **B5. Fabricated scores (retention_analyzer.py ~85-95, ~151, ~281-284)**
  - Problem. Short videos get hard-coded 95/94/92/96, the heuristic floors at 65, and the Gemini path fills missing fields with 90/92.
  - Change.
    - Remove hard-coded numbers and defaults. If a score is missing, return null and have the UI hide that meter.
    - Heuristic path: clamp scores to 0-100 only (no 65 floor), and build hook_reason from the signals that actually fired (question mark, hook starter, numbers, keyword hits).
    - Add source: 'heuristic' or source: 'gemini' to each clip and show a small badge on the clip card.
- **B6. Telugu-first caption engine (tanglish_engine.py, retention_analyzer.py)**
  - Problems.
    - Telugu text passes through unchanged; there is no Telugu romanization.
    - English phrase replacements, on-screen hooks and callouts are Tamil (for example Ungalukku theriyuma?, Kadaisi varaikkum paarunga!) and get injected into Telugu videos.
    - Tamil bug: the dictionary keys ற் and க்ஷ are multi-character, so ற never matches and raw Tamil letters leak (பறவை becomes paறvai). Also ஓ maps to oa.
    - Keyword scoring uses substring matching (kw in window_text), so short keywords match inside unrelated words.
  - Change.
    - Add detect_script(text) returning telugu, tamil, latin or mixed (Unicode blocks U+0C00-0C7F and U+0B80-0BFF).
    - Add a caption_mode option end to end (UI dropdown next to Layout, API, renderer): native (default, keep original script), roman (romanize Telugu and Tamil to Latin), mixed (native script, English words left as is).
    - Telugu romanization: use the indic-transliteration package (pin it in requirements) and simplify its output to casual spelling (no diacritics or macrons). Do not invent translations or slang entries you cannot verify.
    - Fix Tamil: match 3- and 2-character sequences before single characters, handle ற, map ஓ to o. Tests: the output for பறவை and றெண்டு must contain no Tamil code points.
    - Replace the Tamil-only hook data with a language-keyed structure HOOKS = {'te': ..., 'ta': ..., 'en': ...} selected by the detected language of the transcript (majority script) or a UI language field defaulting to Telugu. Remove Tamil defaults from callout_text fallbacks, HOOK_STARTERS and the default keyword list (keep them only under ta). Starter Telugu entries (the owner must verify the wording before release): మీకు తెలుసా? (Meeku telusaa?), చివరి వరకు చూడండి! (Chivari varaku choodandi!), ఇది చాలా ముఖ్యం (Idi chaala mukhyam).
    - Keyword scoring: use word-boundary matching for Latin text, token matching for Telugu, count hits with a cap per keyword.
  - Acceptance. Unit tests: Telugu input in native mode is unchanged; in roman mode no Telugu code points remain; the English phrase 'did you know' no longer produces Tamil; Tamil tests above pass.

## Phase 3: Rendering and reliability
- **R1. Single encode and cheaper blur (video_renderer.py ~229-345 and ~512-545)**
  - Problem. The video is encoded twice (crf 20, then crf 19 with overlays). Measured on a 30 s test clip: the full-resolution boxblur=25:5 pass took 42.5 s versus 17.4 s when blurring a downscaled copy; the second encode took about 20 s. The number of caption overlays barely mattered (8 overlays 64.6 s, 40 overlays 65.5 s).
  - Change.
    - Merge into one ffmpeg command: input seek, build the 1080x1920 base, overlay chain, encode once (libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -movflags +faststart, aac 192k).
    - Background blur: scale to 135x240 (increase + crop), boxblur=4:2, scale up to 1080x1920 (bicubic). Scale the foreground with scale=1080:-2 so heights stay even.
    - Report real progress by parsing -progress pipe:1 instead of the fixed 25/50/75 steps.
  - Acceptance. Output is 1080x1920 H.264 yuv420p with audio, duration within 0.1 s of the request, and render time is at least 40% lower than the Phase 0 baseline.
- **R2. Cross-platform fonts and emoji (video_renderer.py ~18-100)**
  - Problem. Latin and emoji fonts are macOS paths only. On Linux and Windows the emoji render as empty boxes and Latin text falls back to a thin default font.
  - Change.
    - Bundle in app/fonts/ (download from official Noto or Google Fonts sources, OFL licensed): a bold Latin font, Noto Sans Telugu Bold, and Noto Color Emoji. Add app/fonts/LICENSES.md. Look up bundled fonts first, system fonts second.
    - For Noto Color Emoji open the font at size 109 and scale the rendered glyph.
    - At startup check PIL.features.check('raqm') and log a clear warning if it is False, because Telugu conjunct shaping needs it.
  - Acceptance. In a python:3.12-slim container with ffmpeg installed, a render shows the banner emoji and shapes the Telugu string జీవితం లో భయం వదిలేయండి correctly.
- **R3. ffprobe stream selection (get_video_info ~196-227)**
  - Use -select_streams v:0 for video, detect audio separately, raise a clear error when there is no video stream. The current code picks the first non-AAC stream, which breaks files with opus or mp3 audio.
- **R4. Job queue (app.py, TASKS and the thread per request, ~232-281)**
  - Problem. Unlimited parallel ffmpeg threads, an in-memory dict that is never cleaned, lost on restart.
  - Change. Use ThreadPoolExecutor(max_workers=RENDER_WORKERS, default 1). Guard the task dict with a lock and purge finished tasks older than one hour. Include the queue position in the progress message. Keep the /api/progress/<id> response shape.
  - Acceptance. With RENDER_WORKERS=1, three simultaneous render requests run one after another.
- **R5. Input validation**
  - A non-numeric target_duration currently returns a 500 (reproduced). Add validation that returns 400 JSON for: non-numeric or out-of-range numbers, start >= end, end beyond the video duration, banner or badge text longer than 80 characters, more than 500 subtitles, and layout_mode or style_preset values outside the allowed lists.
- **R6. Accurate claims**
  - The video_renderer.py header says animated word highlighting, but the code only alternates the colour of whole caption lines, and the preview highlights only the first word. Until Phase 5.1 is done, correct the docstring and any README text, and label the preview behaviour honestly.

## Phase 4: Repo hygiene
- **H1. README.** The README and CLAUDE.md currently describe the upstream template. Move the old README to docs/UPSTREAM_README.md and write a new README.md for Cutline Studio: what it does (accurately), requirements (Python 3.10+, ffmpeg, optional Gemini key), install, run, an env var table (GEMINI_API_KEY, GEMINI_MODEL, PORT, HOST, CUTLINE_TOKEN, RENDER_WORKERS, MAX_UPLOAD_MB), security notes (local use, cookie handling), troubleshooting (ffmpeg, raqm, yt-dlp bot check), and a short Built on section crediting the upstream MIT template. Use the name Cutline Studio in every user-visible place (server banner ~line 308 of app.py, app.js header, page title).
- **H2. Sample media.** About 75 MB of .mp4 files and sample_*.mp3 sit in the repo root, and /api/sample-videos scans the root. Create app/samples/, move them there on disk, untrack them (git rm --cached), add them to .gitignore, and point /api/sample-videos at the new folder. Do not rewrite history. In CHANGES.md note that history still contains the files, and list the git filter-repo commands the owner can run manually if they want a smaller repo.
- **H3. Third-party content.** A transcript and SRTs from a third-party interview are tracked, and youtube_downloader.py (~lines 132-134) special-cases that video ID with a hard-coded title and channel. Untrack the files (S3 covers this), remove the special case, and instead write a transcript_<id>.meta.json sidecar (title, channel, duration) when info is first extracted and read it in the cache fallback. Move render_top_clips.py to scripts/render_top_clips_example.py and make it read the video ID and clip list from a JSON config passed as an argument.
- **H4. Cleanup.** Remove the empty root .gitkeep. Check whether requests is used (grep) and drop it if not. Use compatible-range pins in requirements-clipmax.txt.
- **H5. CHANGES.md.** List every item in this document as done, skipped or changed, with assumptions.

## Phase 5: Feature improvements (run after Phases 1-4 pass)
Do these one at a time, each as its own commit with tests.
- **5.1 Word-level captions and transcription for uploads**
  - Implement transcriber.py with faster-whisper as an optional dependency (WHISPER_MODEL env, default small, word_timestamps=True, language te when Telugu is selected). Cache results as [{word, start, end}] in app/uploads/words_<hash>.json. Use it for uploads (B1) and offer it as an option for YouTube videos whose captions are missing or low quality.
  - Group words into 2-5 word caption chunks by punctuation and pauses (over 0.35 s) instead of equal time splits. Keep per-word times in each subtitle.
  - Render captions as an ASS file burned in with ffmpeg's ass filter, using karaoke tags (\\k) to highlight the active word in the preset's accent colour. Use fontsdir=app/fonts so the bundled Telugu font is used. Check that the local ffmpeg has libass and that Telugu conjuncts shape correctly in an output frame. Keep the PNG overlay path as a fallback. The hook banner can stay a PNG.
  - Update the live preview to highlight the active word from per-word times.
  - Acceptance. On a 30 s Telugu clip the highlighted word follows speech closely (manual check), and the app degrades with a clear message when faster-whisper is not installed.
- **5.2 Speaker-aware reframing (optional, larger)**
  - Add layout_mode = smart_crop. Sample frames at 1 fps, detect faces (MediaPipe or OpenCV), choose the most prominent face, smooth the crop position (exponential moving average with a maximum pan speed), and render the 9:16 crop. Fall back to blur_bg when no face is found. Keep dependencies optional.
- **5.3 Better clip selection**
  - Snap boundaries to sentence ends, avoid starting on filler words, enforce a 20 s minimum, allow no more than 5 s overlap between clips, show why each clip was chosen (from the signals), and add a free-text focus box (for example: find emotional stories) appended to the Gemini prompt.
- **5.4 Batch render**
  - A Render all selected clips button that queues jobs, shows a progress list, and offers a zip download.
- **5.5 Docker**
  - Add a Dockerfile (python:3.12-slim, ffmpeg, bundled fonts) and docker-compose.yml that publishes 127.0.0.1:8080 only, with volumes for uploads and outputs and the env file passed in.

## Definition of done
- [ ] pytest passes
- [ ] S1 to S4 checks pass (download of .env and cookies returns 404, traversal returns 400, default bind is loopback)
- [ ] Upload tab and Re-convert button work end to end with no console errors
- [ ] Telugu text renders correctly in an output video, emoji visible
- [ ] A Telugu-only run shows no Tamil strings anywhere
- [ ] git ls-files shows no .env, cookies, transcripts, SRTs or mp4 files under app/
- [ ] New README and CHANGES.md are complete
