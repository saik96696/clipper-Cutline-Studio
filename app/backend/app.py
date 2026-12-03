"""
ClipMax Tanglish AI - Web Application Backend
Flask Server orchestrating YouTube Clipping, Retention Analysis,
Subtitling, and 9:16 Video Rendering.
"""

import os
import sys
import json
import uuid
import re
import time
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any
from flask import Flask, request, jsonify, send_from_directory, send_file
from dotenv import load_dotenv

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

load_dotenv()

from app.backend.youtube_downloader import YouTubeDownloader
from app.backend.retention_analyzer import RetentionAnalyzer, PROMPT_FILE_PATH
from app.backend.transcriber import transcribe, fill_subtitle_gaps
from app.backend.tanglish_engine import (
    detect_script,
    telugu_to_tanglish,
    tamil_to_tanglish,
    convert_english_to_tanglish_vibe,
    optimize_subtitle_segments_for_shorts,
    generate_onscreen_hook_text
)
from app.backend.video_renderer import VideoRenderer

app = Flask(
    __name__,
    static_folder="../static",
    template_folder="../templates"
)

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", 2048))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}

UPLOAD_DIR = os.path.abspath("app/uploads")
OUTPUT_DIR = os.path.abspath("app/outputs")
SAMPLES_DIR = os.path.abspath("app/samples")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(SAMPLES_DIR, exist_ok=True)

RENDER_WORKERS = int(os.environ.get("RENDER_WORKERS", "1"))
render_executor = ThreadPoolExecutor(max_workers=RENDER_WORKERS)
tasks_lock = threading.Lock()
TASKS: Dict[str, Dict[str, Any]] = {}


def purge_old_tasks():
    now = time.time()
    with tasks_lock:
        to_del = [tid for tid, t in TASKS.items() if (now - t.get("created_at", now)) > 3600]
        for tid in to_del:
            del TASKS[tid]

downloader = YouTubeDownloader(download_dir=UPLOAD_DIR)
renderer = VideoRenderer(output_dir=OUTPUT_DIR)


def is_loopback(host: str) -> bool:
    return host in ("127.0.0.1", "localhost", "::1")


@app.before_request
def enforce_token_if_non_loopback():
    host = os.environ.get("HOST", "127.0.0.1")
    if not is_loopback(host):
        expected_token = os.environ.get("CUTLINE_TOKEN")
        if request.method == "POST":
            token = request.headers.get("X-Cutline-Token")
            if not token or token != expected_token:
                return jsonify({"success": False, "error": "Unauthorized: Missing or invalid X-Cutline-Token"}), 401


@app.errorhandler(400)
def handle_400(e):
    msg = getattr(e, "description", "Bad request")
    return jsonify({"success": False, "error": msg}), 400


@app.errorhandler(404)
def handle_404(e):
    msg = getattr(e, "description", "Not found")
    return jsonify({"success": False, "error": msg}), 404


@app.errorhandler(405)
def handle_405(e):
    return jsonify({"success": False, "error": "Method not allowed"}), 405


@app.errorhandler(413)
def handle_413(e):
    return jsonify({"success": False, "error": "File exceeds maximum upload size"}), 413


@app.errorhandler(500)
def handle_500(e):
    return jsonify({"success": False, "error": "Internal server error"}), 500


@app.errorhandler(Exception)
def handle_generic_exception(e):
    return jsonify({"success": False, "error": str(e)}), 500


def get_retention_analyzer() -> RetentionAnalyzer:
    api_key = os.getenv("GEMINI_API_KEY")
    return RetentionAnalyzer(gemini_api_key=api_key, cache_dir=UPLOAD_DIR)


@app.route("/")
def index():
    return send_from_directory("../static", "index.html")


@app.route("/<path:path>")
def static_proxy(path):
    if path.startswith("api/"):
        return jsonify({"success": False, "error": "API endpoint not found"}), 404
    return send_from_directory("../static", path)


@app.route("/api/settings", methods=["GET"])
def get_settings():
    has_gemini = bool(os.getenv("GEMINI_API_KEY"))
    has_cookies = bool(downloader.get_cookie_file())
    return jsonify({
        "has_gemini_api_key": has_gemini,
        "has_cookies": has_cookies,
        "default_max_duration": 40.0
    })


@app.route("/api/save-cookies", methods=["POST"])
def save_cookies():
    data = request.json or {}
    cookies_content = data.get("cookies", "").strip()
    if not cookies_content:
        return jsonify({"success": False, "error": "No cookies content provided"}), 400

    lines = [ln.strip() for ln in cookies_content.splitlines() if ln.strip()]
    has_tab_cookie = any(not ln.startswith("#") and "\t" in ln and len(ln.split("\t")) >= 6 for ln in lines)
    if not has_tab_cookie:
        return jsonify({
            "success": False,
            "error": "Invalid format: This is not a Netscape cookies.txt file (do not paste your email/password). Please export cookies from YouTube using a browser extension like 'Get cookies.txt LOCALLY'."
        }), 400

    cookie_path = os.path.join(UPLOAD_DIR, "cookies.txt")
    fd = os.open(cookie_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "w", encoding="utf-8") as f:
        f.write(cookies_content)

    return jsonify({"success": True, "message": "Cookies saved successfully to app/uploads/cookies.txt"})


@app.route("/api/save-settings", methods=["POST"])
def save_settings():
    data = request.json or {}
    api_key = data.get("gemini_api_key", "")
    api_key = re.sub(r'[\r\n]+', '', api_key).strip()

    env_path = os.path.join(WORKSPACE_DIR, ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    found = False
    new_lines = []
    for l in lines:
        if l.startswith("GEMINI_API_KEY="):
            new_lines.append(f"GEMINI_API_KEY={api_key}\n")
            found = True
        else:
            new_lines.append(l)

    if not found:
        new_lines.append(f"GEMINI_API_KEY={api_key}\n")

    fd = os.open(env_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    os.environ["GEMINI_API_KEY"] = api_key
    return jsonify({"success": True, "has_gemini_api_key": bool(api_key)})


@app.route("/api/prompt", methods=["GET", "POST"])
def manage_gemini_prompt():
    if request.method == "GET":
        content = ""
        if os.path.exists(PROMPT_FILE_PATH):
            with open(PROMPT_FILE_PATH, "r", encoding="utf-8") as f:
                content = f.read()
        return jsonify({"success": True, "prompt": content, "path": PROMPT_FILE_PATH})

    data = request.json or {}
    new_prompt = data.get("prompt", "")
    if not isinstance(new_prompt, str) or not new_prompt.strip():
        return jsonify({"success": False, "error": "Prompt content cannot be empty"}), 400
    os.makedirs(os.path.dirname(PROMPT_FILE_PATH), exist_ok=True)
    with open(PROMPT_FILE_PATH, "w", encoding="utf-8") as f:
        f.write(new_prompt)
    return jsonify({"success": True, "message": "Clip selector prompt updated successfully", "path": PROMPT_FILE_PATH})


@app.route("/api/sample-videos", methods=["GET"])
def get_sample_videos():
    samples = []
    if os.path.isdir(SAMPLES_DIR):
        for f in os.listdir(SAMPLES_DIR):
            if f.endswith(".mp4") and not f.startswith("."):
                p = os.path.join(SAMPLES_DIR, f)
                try:
                    v_info = renderer.get_video_info(p)
                    samples.append({
                        "id": f,
                        "title": f.replace(".mp4", "").replace("_", " "),
                        "filename": f,
                        "duration": round(v_info["duration"], 2),
                        "width": v_info["width"],
                        "height": v_info["height"],
                        "type": "local"
                    })
                except Exception:
                    continue
    return jsonify({"samples": samples})


@app.route("/api/rendered-shorts", methods=["GET"])
def get_rendered_shorts():
    shorts = []
    if os.path.exists(OUTPUT_DIR):
        for f in sorted(os.listdir(OUTPUT_DIR)):
            if f.endswith(".mp4"):
                full_path = os.path.join(OUTPUT_DIR, f)
                size_mb = round(os.path.getsize(full_path) / (1024 * 1024), 2)
                base_name = os.path.splitext(f)[0]
                srt_file = base_name + ".srt"
                meta_file = base_name + ".meta.json"
                has_srt = os.path.exists(os.path.join(OUTPUT_DIR, srt_file))
                meta_path = os.path.join(OUTPUT_DIR, meta_file)
                meta = {}
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, "r", encoding="utf-8") as mf:
                            meta = json.load(mf)
                    except Exception:
                        meta = {}
                display_title = (
                    (meta.get("title_options") or [None])[0]
                    or meta.get("top_hook_banner")
                    or f.replace("Clip_", "Clip ").replace("_", " ").replace(".mp4", "")
                )
                shorts.append({
                    "filename": f,
                    "title": display_title,
                    "size_mb": size_mb,
                    "video_url": f"/api/download/{f}",
                    "srt_url": f"/api/download/{srt_file}" if has_srt else None,
                    "created_at": max(os.path.getmtime(full_path), os.path.getctime(full_path)),
                    "meta": meta
                })
    shorts.sort(key=lambda x: x["created_at"], reverse=True)
    return jsonify({"shorts": shorts})


@app.route("/api/rendered-shorts/bulk-delete", methods=["POST"])
def bulk_delete_rendered_shorts():
    """Deletes multiple exported short MP4s and their companion files from OUTPUT_DIR."""
    data = request.json or {}
    filenames = data.get("filenames", [])
    if not isinstance(filenames, list) or not filenames:
        return jsonify({"success": False, "error": "No filenames provided"}), 400

    output_dir_abs = os.path.abspath(OUTPUT_DIR)
    deleted = []
    for fname in filenames:
        safe_name = os.path.basename(str(fname))
        if not safe_name.endswith(".mp4") or safe_name.startswith("."):
            continue
        target_path = os.path.abspath(os.path.join(OUTPUT_DIR, safe_name))
        if not target_path.startswith(output_dir_abs) or not os.path.exists(target_path):
            continue
        try:
            os.remove(target_path)
            for ext in (".srt", ".meta.json"):
                side_path = os.path.join(OUTPUT_DIR, os.path.splitext(safe_name)[0] + ext)
                if os.path.exists(side_path):
                    os.remove(side_path)
            deleted.append(safe_name)
        except Exception:
            pass

    return jsonify({"success": True, "deleted_count": len(deleted), "deleted": deleted})


@app.route("/api/rendered-shorts/bulk-download", methods=["POST"])
def bulk_download_rendered_shorts():
    """Bundles multiple selected exported MP4s (+ SRTs) into a single ZIP download."""
    import zipfile
    import tempfile

    data = request.json or {}
    filenames = data.get("filenames", [])
    if not isinstance(filenames, list) or not filenames:
        return jsonify({"success": False, "error": "No filenames provided"}), 400

    output_dir_abs = os.path.abspath(OUTPUT_DIR)
    valid_files = []
    for fname in filenames:
        safe_name = os.path.basename(str(fname))
        if not safe_name.endswith(".mp4") or safe_name.startswith("."):
            continue
        target_path = os.path.abspath(os.path.join(OUTPUT_DIR, safe_name))
        if target_path.startswith(output_dir_abs) and os.path.exists(target_path):
            valid_files.append((safe_name, target_path))

    if not valid_files:
        return jsonify({"success": False, "error": "No valid MP4 files found"}), 404

    tmp_zip = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp_zip.close()
    with zipfile.ZipFile(tmp_zip.name, "w", compression=zipfile.ZIP_STORED) as zf:
        for safe_name, target_path in valid_files:
            zf.write(target_path, arcname=safe_name)
            srt_name = os.path.splitext(safe_name)[0] + ".srt"
            srt_path = os.path.join(OUTPUT_DIR, srt_name)
            if os.path.exists(srt_path):
                zf.write(srt_path, arcname=srt_name)

    return send_file(
        tmp_zip.name,
        as_attachment=True,
        download_name="cutline_shorts_bundle.zip",
        mimetype="application/zip"
    )


@app.route("/api/rendered-shorts/<path:filename>", methods=["DELETE"])
def delete_rendered_short(filename: str):
    """Deletes an exported short MP4 and its companion SRT subtitle from OUTPUT_DIR."""
    safe_name = os.path.basename(filename)
    if not safe_name.endswith(".mp4") or safe_name.startswith("."):
        return jsonify({"success": False, "error": "Invalid filename. Only .mp4 exports can be deleted."}), 400

    target_path = os.path.abspath(os.path.join(OUTPUT_DIR, safe_name))
    output_dir_abs = os.path.abspath(OUTPUT_DIR)
    if not target_path.startswith(output_dir_abs):
        return jsonify({"success": False, "error": "Access denied"}), 403

    if not os.path.exists(target_path):
        return jsonify({"success": False, "error": f"File '{safe_name}' not found."}), 404

    try:
        os.remove(target_path)
        for ext in (".srt", ".meta.json"):
            side_path = os.path.join(OUTPUT_DIR, os.path.splitext(safe_name)[0] + ext)
            if os.path.exists(side_path):
                try:
                    os.remove(side_path)
                except Exception:
                    pass
        return jsonify({"success": True, "message": f"Successfully deleted {safe_name}"})
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to delete file: {str(e)}"}), 500


@app.route("/api/analyze-url", methods=["POST"])
def analyze_url():
    data = request.json or {}
    url = data.get("url", "").strip()

    if not url:
        return jsonify({"success": False, "error": "URL is required"}), 400

    try:
        target_duration = float(data.get("target_duration", 38.0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "target_duration must be numeric"}), 400

    if target_duration < 15.0 or target_duration > 65.0:
        return jsonify({"success": False, "error": "target_duration must be between 15.0 and 65.0 seconds"}), 400

    info = downloader.extract_info(url)
    if not info.get("success"):
        err = info.get("error", "Failed to extract YouTube details.")
        if "Sign in to confirm you’re not a bot" in err or "bot" in err.lower():
            err_msg = (
                "YouTube requires authentication ('Sign in to confirm you’re not a bot'). "
                "You can upload or paste your YouTube cookies.txt in Settings ⚙️ to authenticate, "
                "or use the 'Upload Video' / 'Instant Demo' tabs to process your video directly."
            )
            return jsonify({"success": False, "error": err_msg, "is_bot_blocked": True}), 400
        return jsonify({"success": False, "error": err}), 400

    subs = downloader.fetch_subtitles(url)
    analyzer = get_retention_analyzer()
    caption_mode = data.get("caption_mode", "native")
    clips = analyzer.analyze_and_find_clips(
        video_duration=info.get("duration", 60.0),
        transcript_segments=subs,
        video_title=info.get("title", ""),
        video_description=info.get("description", ""),
        video_id=info.get("id", ""),
        target_max_duration=target_duration,
        caption_mode=caption_mode,
        channel_name=info.get("channel", "")
    )

    return jsonify({
        "success": True,
        "video_info": {
            "id": info.get("id"),
            "title": info.get("title"),
            "duration": info.get("duration"),
            "thumbnail": info.get("thumbnail"),
            "channel": info.get("channel"),
            "url": url,
            "has_captions": len(subs) > 0
        },
        "raw_subtitles_count": len(subs),
        "clips": clips
    })


@app.route("/api/import-gemini-json", methods=["POST"])
def import_gemini_json():
    data = request.json or {}
    raw_json = data.get("gemini_json")
    url = (data.get("url") or "").strip()
    caption_mode = data.get("caption_mode", "native")

    if isinstance(raw_json, str):
        try:
            raw_json = json.loads(raw_json)
        except Exception as e:
            return jsonify({"success": False, "error": f"Invalid JSON format: {e}"}), 400

    if not isinstance(raw_json, dict) or not isinstance(raw_json.get("clips"), list):
        return jsonify({"success": False, "error": "JSON must be an object containing a 'clips' array"}), 400

    video_info = {
        "id": "custom_json",
        "title": raw_json.get("video_title", "Imported Gemini Analysis"),
        "duration": 0.0,
        "thumbnail": "",
        "channel": raw_json.get("channel_name", "inspirewithsai"),
        "url": url or None,
        "has_captions": False
    }
    subs = []

    if url:
        info = downloader.extract_info(url)
        if info.get("success"):
            video_info = {
                "id": info.get("id"),
                "title": raw_json.get("video_title") or info.get("title"),
                "duration": info.get("duration", 0.0),
                "thumbnail": info.get("thumbnail", ""),
                "channel": raw_json.get("channel_name") or info.get("channel", ""),
                "url": url,
                "has_captions": True
            }
            subs = downloader.fetch_subtitles(url)
            video_info["has_captions"] = len(subs) > 0

    analyzer = get_retention_analyzer()
    lang_str = (raw_json.get("transcript_language") or "Telugu").lower()
    lang = "ta" if "tamil" in lang_str else ("en" if "english" in lang_str else "te")
    clips = analyzer.format_gemini_items(
        raw_items=raw_json["clips"],
        transcript_segments=subs,
        video_duration=float(video_info.get("duration") or 0.0),
        video_title=video_info.get("title", ""),
        channel_name=video_info.get("channel", ""),
        max_duration=45.0,
        caption_mode=caption_mode,
        lang=lang
    )

    return jsonify({
        "success": True,
        "video_info": video_info,
        "raw_subtitles_count": len(subs),
        "coverage_note": raw_json.get("coverage_note", ""),
        "best_clip_to_upload_first": raw_json.get("best_clip_to_upload_first"),
        "clips": clips
    })


@app.route("/api/upload-video", methods=["POST"])
def upload_video():
    if "video" not in request.files:
        return jsonify({"success": False, "error": "No video file provided"}), 400

    file = request.files["video"]
    if not file or not file.filename:
        return jsonify({"success": False, "error": "No video file selected"}), 400

    orig_filename = file.filename
    ext = os.path.splitext(orig_filename)[1].lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        return jsonify({
            "success": False,
            "error": f"Invalid video extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}"
        }), 400

    unique_id = uuid.uuid4().hex[:10]
    saved_filename = f"upload_{unique_id}{ext}"
    saved_path = os.path.join(UPLOAD_DIR, saved_filename)
    file.save(saved_path)

    display_title = os.path.splitext(os.path.basename(orig_filename))[0]

    try:
        info = renderer.get_video_info(saved_path)
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to probe uploaded video: {str(e)}"}), 400

    duration = float(info.get("duration", 0.0))
    if duration <= 0:
        return jsonify({"success": False, "error": "Uploaded video has zero or invalid duration"}), 400

    subs = []
    try:
        subs = transcribe(saved_path)
    except Exception as e:
        print(f"Transcription error: {e}")
        subs = []

    has_captions = bool(subs and len(subs) > 0)
    caption_mode = request.form.get("caption_mode", "native")

    analyzer = get_retention_analyzer()
    clips = analyzer.analyze_and_find_clips(
        video_duration=duration,
        transcript_segments=subs,
        video_title=display_title,
        video_description=f"Local upload: {orig_filename}",
        video_id=unique_id,
        target_max_duration=38.0,
        caption_mode=caption_mode
    )

    return jsonify({
        "success": True,
        "video_info": {
            "id": unique_id,
            "title": display_title,
            "duration": round(duration, 2),
            "thumbnail": None,
            "channel": "Local Upload",
            "url": f"/api/media/{saved_filename}",
            "filename": saved_filename,
            "has_captions": has_captions
        },
        "raw_subtitles_count": len(subs),
        "clips": clips,
        "message": None if has_captions else "No captions found in uploaded video. Heuristic retention segments generated."
    })


@app.route("/api/convert-tanglish", methods=["POST"])
def convert_tanglish():
    data = request.json or {}
    subtitles = data.get("subtitles")
    if subtitles is None or not isinstance(subtitles, list):
        return jsonify({"success": False, "error": "Missing or invalid 'subtitles' array"}), 400

    caption_mode = data.get("caption_mode", "native")
    max_words = int(data.get("max_words_per_screen", 5))

    optimized = optimize_subtitle_segments_for_shorts(
        subtitles,
        max_words_per_screen=max_words,
        caption_mode=caption_mode
    )
    return jsonify({"success": True, "subtitles": optimized})


def _extract_clip_audio_mp3(video_path: str, start_time: float, end_time: float) -> str:
    """Extract clip audio slice to a temporary 16kHz mono MP3 for Gemini audio transcription."""
    dur = max(0.5, float(end_time) - float(start_time))
    fd, out_mp3 = tempfile.mkstemp(prefix="cutline_audio_", suffix=".mp3")
    os.close(fd)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(max(0.0, float(start_time))),
        "-t", str(dur),
        "-i", video_path,
        "-vn", "-acodec", "libmp3lame", "-ar", "16000", "-ac", "1", "-b:a", "64k",
        out_mp3,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0 or not os.path.exists(out_mp3) or os.path.getsize(out_mp3) == 0:
        if os.path.exists(out_mp3):
            os.remove(out_mp3)
        raise RuntimeError("Failed to extract audio slice with ffmpeg")
    return out_mp3


@app.route("/api/transcribe-clip-audio", methods=["POST"])
def transcribe_clip_audio():
    data = request.json or {}
    url = (data.get("url") or "").strip()
    filename = (data.get("filename") or "").strip()
    try:
        start_time = float(data.get("start_time", 0.0))
        end_time = float(data.get("end_time", 0.0))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Invalid start_time or end_time"}), 400

    if end_time <= start_time:
        return jsonify({"success": False, "error": "end_time must be greater than start_time"}), 400

    analyzer = get_retention_analyzer()
    if not analyzer.api_key:
        return jsonify({
            "success": False,
            "error": "Google Gemini API key is not configured in Settings. Please save your Gemini API key in Settings first."
        }), 400

    video_path = None
    if filename:
        safe_name = os.path.basename(filename)
        cand = os.path.realpath(os.path.join(UPLOAD_DIR, safe_name))
        if cand.startswith(os.path.realpath(UPLOAD_DIR) + os.sep) and os.path.exists(cand):
            video_path = cand
    if not video_path and url:
        video_id_m = re.search(r'(?:v=|\/shorts\/|youtu\.be\/|embed\/)([a-zA-Z0-9_-]{11})', url)
        if video_id_m:
            cached_vid = os.path.join(UPLOAD_DIR, f"{video_id_m.group(1)}.mp4")
            if os.path.exists(cached_vid):
                video_path = cached_vid
        if not video_path:
            video_path = downloader.download_video(url)

    if not video_path or not os.path.exists(video_path):
        return jsonify({"success": False, "error": "Could not resolve video file for audio transcription"}), 404

    mp3_path = None
    try:
        mp3_path = _extract_clip_audio_mp3(video_path, start_time, end_time)
        gemini_subs = analyzer.transcribe_clip_audio_with_gemini(mp3_path, end_time - start_time)
        if not gemini_subs:
            return jsonify({"success": False, "error": "Gemini did not return any speech segments for this clip"}), 500
        optimized = optimize_subtitle_segments_for_shorts(
            gemini_subs,
            max_words_per_screen=5,
            caption_mode="native"
        )
        return jsonify({"success": True, "subtitles": optimized})
    finally:
        if mp3_path and os.path.exists(mp3_path):
            try:
                os.remove(mp3_path)
            except Exception:
                pass


@app.route("/api/generate-hook", methods=["POST"])
def generate_hook():
    data = request.json or {}
    subtitles = data.get("subtitles", [])
    video_title = data.get("video_title", "")
    clip_text = " ".join([str(s.get("text", "")).strip() for s in subtitles if isinstance(s, dict)]).strip()
    if not clip_text:
        return jsonify({"success": False, "error": "No transcript text available for this clip"}), 400

    analyzer = get_retention_analyzer()
    if not analyzer.api_key:
        return jsonify({"success": False, "error": "Google Gemini API key is not configured in Settings"}), 400

    lang = analyzer._detect_dominant_lang(subtitles, video_title)
    hook = analyzer.generate_hook_with_gemini(clip_text, video_title=video_title, lang=lang)
    if not hook:
        return jsonify({"success": False, "error": "Gemini could not generate a hook for this transcript"}), 500
    return jsonify({"success": True, "hook_text": hook})


@app.route("/api/render-short", methods=["POST"])
def render_short():
    data = request.json or {}

    # R5: Validate time parameters
    try:
        start_time = float(data.get("start_time", 0.0))
        end_time = float(data.get("end_time", 35.0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "start_time and end_time must be numeric"}), 400

    if start_time < 0 or start_time >= end_time:
        return jsonify({"success": False, "error": "Invalid time range: start_time must be non-negative and less than end_time"}), 400

    clip_duration = end_time - start_time
    if clip_duration < 5.0 or clip_duration > 65.0:
        return jsonify({"success": False, "error": f"Clip duration ({clip_duration:.1f}s) must be between 5.0 and 65.0 seconds"}), 400

    # R5: Validate text lengths
    top_hook_banner = str(data.get("top_hook_banner", "🔥 VIRAL SHORTS CLIP")).strip()
    badge_text = str(data.get("badge_text", "💡 PRO SECRET")).strip()
    if len(top_hook_banner) > 80:
        return jsonify({"success": False, "error": "top_hook_banner exceeds maximum length of 80 characters"}), 400
    if len(badge_text) > 80:
        return jsonify({"success": False, "error": "badge_text exceeds maximum length of 80 characters"}), 400

    # R5: Validate subtitles
    subtitles = data.get("subtitles", [])
    if not isinstance(subtitles, list):
        return jsonify({"success": False, "error": "subtitles must be a list"}), 400
    if len(subtitles) > 500:
        return jsonify({"success": False, "error": "Exceeded maximum subtitle count (500)"}), 400

    # If caption_mode == "roman", ensure subtitle lines are transliterated
    caption_mode = data.get("caption_mode")
    if caption_mode == "roman":
        for sub in subtitles:
            txt = sub.get("text", "")
            if any('\u0c00' <= ch <= '\u0c7f' for ch in txt):
                trans = telugu_to_tanglish(txt)
                sub["text"] = trans
                sub["words"] = trans.split()

    # R5: Validate layout & preset
    layout_mode = data.get("layout_mode", "square_black")
    if layout_mode not in ("square_black", "blur_bg", "center_crop", "black_bg"):
        return jsonify({"success": False, "error": f"Invalid layout_mode '{layout_mode}'. Allowed: square_black, blur_bg, center_crop, black_bg"}), 400

    style_preset = data.get("style_preset", "inspire_gold")
    allowed_presets = (
        "inspire_gold", "crimson_energy", "emerald_growth", "royal_purple",
        "beast_yellow", "neon_cyan", "cyber_glow", "minimal_dark", "clean_glass", "neon_magenta", "fire_gradient"
    )
    if style_preset not in allowed_presets:
        return jsonify({"success": False, "error": f"Invalid style_preset '{style_preset}'. Allowed presets: {', '.join(allowed_presets)}"}), 400

    url = data.get("url")
    filename = data.get("filename")

    video_path = None
    if filename:
        safe_name = os.path.basename(filename)
        allowed_exts = ('.mp4', '.mov', '.mkv', '.webm')
        if not any(safe_name.lower().endswith(ext) for ext in allowed_exts) or safe_name.startswith('.'):
            return jsonify({"success": False, "error": f"Invalid video filename: {filename}"}), 400

        resolved_candidates = [
            os.path.realpath(os.path.join(UPLOAD_DIR, safe_name)),
            os.path.realpath(os.path.join(SAMPLES_DIR, safe_name)),
            os.path.realpath(os.path.join(WORKSPACE_DIR, safe_name)),
        ]
        real_upload = os.path.realpath(UPLOAD_DIR)
        real_samples = os.path.realpath(SAMPLES_DIR)
        real_workspace = os.path.realpath(WORKSPACE_DIR)

        found = None
        for cand in resolved_candidates:
            if (cand.startswith(real_upload) or cand.startswith(real_samples) or cand.startswith(real_workspace)) and os.path.isfile(cand):
                found = cand
                break

        if not found:
            return jsonify({"success": False, "error": f"Video source '{safe_name}' could not be resolved."}), 400
        video_path = found

        # R5: Check end_time against video duration
        try:
            v_info = renderer.get_video_info(video_path)
            v_dur = float(v_info.get("duration", 0.0))
            if v_dur > 0 and end_time > v_dur + 1.0:
                return jsonify({"success": False, "error": f"end_time ({end_time:.1f}s) exceeds video duration ({v_dur:.1f}s)"}), 400
        except Exception as e:
            return jsonify({"success": False, "error": f"Failed to probe video file: {str(e)}"}), 400

    if not video_path and not url:
        return jsonify({"success": False, "error": "Either video URL or valid filename is required."}), 400

    task_id = str(uuid.uuid4())
    purge_old_tasks()

    # R4: Enqueue task under thread lock with queue position calculation
    with tasks_lock:
        queued_count = sum(1 for t in TASKS.values() if t.get("status") in ("queued", "running"))
        msg = f"Queued (position {queued_count + 1})..." if queued_count > 0 else "Initializing render task..."
        TASKS[task_id] = {
            "task_id": task_id,
            "status": "queued",
            "progress": 5,
            "message": msg,
            "result": None,
            "error": None,
            "created_at": time.time()
        }

    def run_render_task():
        try:
            with tasks_lock:
                TASKS[task_id]["status"] = "running"
                TASKS[task_id]["message"] = "Processing video source..."

            resolved_video_path = video_path
            if not resolved_video_path and url:
                with tasks_lock:
                    TASKS[task_id]["progress"] = 10
                    TASKS[task_id]["message"] = "Downloading YouTube video stream..."
                resolved_video_path = downloader.download_video(url, output_filename=f"{task_id}.mp4")

            if not resolved_video_path or not os.path.exists(resolved_video_path):
                raise FileNotFoundError(f"Video source could not be resolved.")

            def update_progress(p, msg):
                with tasks_lock:
                    TASKS[task_id]["progress"] = p
                    TASKS[task_id]["message"] = msg

            active_subtitles = subtitles
            if caption_mode != "roman" and not data.get("gemini_audio_synced"):
                all_sub_text = " ".join(str(s.get("text", "")) for s in (subtitles or []) if isinstance(s, dict))
                has_telugu = any("\u0c00" <= c <= "\u0c7f" for c in all_sub_text)
                analyzer = get_retention_analyzer()
                if not has_telugu and analyzer.api_key:
                    update_progress(10, "Transcribing clip audio with Gemini (Telugu + English)...")
                    mp3_path = None
                    try:
                        mp3_path = _extract_clip_audio_mp3(resolved_video_path, start_time, end_time)
                        gemini_subs = analyzer.transcribe_clip_audio_with_gemini(mp3_path, end_time - start_time)
                        if gemini_subs:
                            active_subtitles = optimize_subtitle_segments_for_shorts(
                                gemini_subs,
                                max_words_per_screen=5,
                                caption_mode="native"
                            )
                    except Exception as ge:
                        print(f"[RenderWorker] Gemini audio transcription fallback notice: {ge}")
                    finally:
                        if mp3_path and os.path.exists(mp3_path):
                            try:
                                os.remove(mp3_path)
                            except Exception:
                                pass

            update_progress(12, "Checking & transcribing any missing speech (Telugu/English)...")
            filled_subtitles = fill_subtitle_gaps(
                video_path=resolved_video_path,
                start_time=start_time,
                end_time=end_time,
                subtitles=active_subtitles,
                min_gap_sec=1.8,
                caption_mode=caption_mode or "native"
            )

            out_filename = f"short_{task_id[:8]}.mp4"
            crop_focus = data.get("crop_focus")
            on_screen_text = data.get("on_screen_text") or []
            emphasis_words = data.get("emphasis_words") or []
            english_font = data.get("english_font", "arial_black")
            if english_font not in ("arial_black", "futura", "helvetica_neue", "avenir_next", "sf_rounded", "noto_bold"):
                english_font = "arial_black"
            render_res = renderer.render_short_video(
                input_video_path=resolved_video_path,
                start_time=start_time,
                end_time=end_time,
                top_hook_banner=top_hook_banner,
                badge_text=badge_text,
                subtitles=filled_subtitles,
                layout_mode=layout_mode,
                style_preset=style_preset,
                output_filename=out_filename,
                progress_callback=update_progress,
                crop_focus=crop_focus,
                on_screen_text=on_screen_text,
                emphasis_words=emphasis_words,
                english_font=english_font
            )

            # Save companion metadata sidecar for Archive Full Details modal
            try:
                meta_payload = dict(data.get("clip_metadata") or {})
                meta_payload.update({
                    "top_hook_banner": top_hook_banner,
                    "badge_text": badge_text,
                    "layout_mode": layout_mode,
                    "style_preset": style_preset,
                    "start_time": start_time,
                    "end_time": end_time,
                    "duration": round(end_time - start_time, 2),
                    "on_screen_text": on_screen_text,
                    "emphasis_words": emphasis_words,
                    "subtitles": filled_subtitles,
                })
                meta_path = os.path.join(OUTPUT_DIR, os.path.splitext(out_filename)[0] + ".meta.json")
                with open(meta_path, "w", encoding="utf-8") as mf:
                    json.dump(meta_payload, mf, ensure_ascii=False, indent=2)
            except Exception as me:
                print(f"[Archive] Failed to save metadata sidecar: {me}")

            with tasks_lock:
                TASKS[task_id]["status"] = "done"
                TASKS[task_id]["progress"] = 100
                TASKS[task_id]["message"] = "Short video rendering complete!"
                TASKS[task_id]["result"] = render_res

        except Exception as e:
            with tasks_lock:
                TASKS[task_id]["status"] = "error"
                TASKS[task_id]["error"] = str(e)
                TASKS[task_id]["message"] = f"Rendering error: {e}"

    # R4: Submit to bounded ThreadPoolExecutor
    render_executor.submit(run_render_task)
    return jsonify({"success": True, "task_id": task_id})


@app.route("/api/progress/<task_id>", methods=["GET"])
def get_progress(task_id):
    with tasks_lock:
        task = TASKS.get(task_id)
        if not task:
            return jsonify({"success": False, "error": "Task not found"}), 404
        return jsonify(dict(task))


@app.route("/api/download/<path:filename>", methods=["GET"])
def download_file(filename):
    safe_name = os.path.basename(filename)
    if safe_name.startswith("."):
        return jsonify({"success": False, "error": "Access denied"}), 404

    allowed_exts = (".mp4", ".srt")
    if not any(safe_name.lower().endswith(ext) for ext in allowed_exts):
        return jsonify({"success": False, "error": "Invalid file type"}), 404

    target_path = os.path.join(OUTPUT_DIR, safe_name)
    if not os.path.isfile(target_path):
        return jsonify({"success": False, "error": f"File '{safe_name}' not found."}), 404

    return send_from_directory(OUTPUT_DIR, safe_name, as_attachment=False)


@app.route("/api/media/<path:filename>", methods=["GET"])
def media_file(filename):
    safe_name = os.path.basename(filename)
    if safe_name.startswith("."):
        return jsonify({"success": False, "error": "Access denied"}), 404

    allowed_exts = (".mp4", ".mov", ".webm", ".mkv")
    if not any(safe_name.lower().endswith(ext) for ext in allowed_exts):
        return jsonify({"success": False, "error": "Invalid media type"}), 404

    candidates = [
        (UPLOAD_DIR, os.path.join(UPLOAD_DIR, safe_name)),
        (SAMPLES_DIR, os.path.join(SAMPLES_DIR, safe_name)),
        (WORKSPACE_DIR, os.path.join(WORKSPACE_DIR, safe_name)),
    ]
    for directory, full_path in candidates:
        if os.path.isfile(full_path):
            return send_from_directory(directory, safe_name)

    return jsonify({"success": False, "error": f"Media '{safe_name}' not found."}), 404


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    if not is_loopback(host):
        token = os.environ.get("CUTLINE_TOKEN")
        if not token:
            sys.exit("Error: Non-loopback HOST requires CUTLINE_TOKEN environment variable.")
    port = int(os.environ.get("PORT", 8080))
    print(f"🚀 Cutline Studio server running at http://{host}:{port}")
    app.run(host=host, port=port, debug=False)
