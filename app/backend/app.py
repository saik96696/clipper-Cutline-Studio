"""
ClipMax Tanglish AI - Web Application Backend
Flask Server orchestrating YouTube Clipping, Retention Analysis,
Subtitling, and 9:16 Video Rendering.
"""

import os
import sys
import uuid
import re
import threading
from typing import Dict, Any
from flask import Flask, request, jsonify, send_from_directory, send_file
from dotenv import load_dotenv

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

load_dotenv()

from app.backend.youtube_downloader import YouTubeDownloader
from app.backend.retention_analyzer import RetentionAnalyzer
from app.backend.transcriber import transcribe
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

TASKS: Dict[str, Dict[str, Any]] = {}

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


@app.route("/api/sample-videos", methods=["GET"])
def get_sample_videos():
    samples = []
    for f in os.listdir(WORKSPACE_DIR):
        if f.endswith(".mp4"):
            p = os.path.join(WORKSPACE_DIR, f)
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
                srt_file = os.path.splitext(f)[0] + ".srt"
                has_srt = os.path.exists(os.path.join(OUTPUT_DIR, srt_file))
                shorts.append({
                    "filename": f,
                    "title": f.replace("Clip_", "Clip ").replace("_", " ").replace(".mp4", ""),
                    "size_mb": size_mb,
                    "video_url": f"/api/download/{f}",
                    "srt_url": f"/api/download/{srt_file}" if has_srt else None,
                    "created_at": os.path.getmtime(full_path)
                })
    return jsonify({"shorts": shorts})


@app.route("/api/analyze-url", methods=["POST"])
def analyze_url():
    data = request.json or {}
    url = data.get("url", "").strip()
    target_duration = float(data.get("target_duration", 38.0))

    if not url:
        return jsonify({"success": False, "error": "URL is required"}), 400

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
        caption_mode=caption_mode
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


@app.route("/api/render-short", methods=["POST"])
def render_short():
    data = request.json or {}
    task_id = str(uuid.uuid4())

    url = data.get("url")
    filename = data.get("filename")
    start_time = float(data.get("start_time", 0.0))
    end_time = float(data.get("end_time", 35.0))
    top_hook_banner = data.get("top_hook_banner", "🔥 VIRAL SHORTS CLIP")
    badge_text = data.get("badge_text", "💡 PRO SECRET")
    subtitles = data.get("subtitles", [])
    layout_mode = data.get("layout_mode", "blur_bg")
    style_preset = data.get("style_preset", "beast_yellow")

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

    if not video_path and not url:
        return jsonify({"success": False, "error": "Either video URL or valid filename is required."}), 400

    TASKS[task_id] = {
        "status": "queued",
        "progress": 5,
        "message": "Initializing render task...",
        "result": None,
        "error": None
    }

    def run_render_task():
        try:
            resolved_video_path = video_path
            if not resolved_video_path and url:
                TASKS[task_id]["progress"] = 10
                TASKS[task_id]["message"] = "Downloading YouTube video stream..."
                resolved_video_path = downloader.download_video(url, output_filename=f"{task_id}.mp4")

            if not resolved_video_path or not os.path.exists(resolved_video_path):
                raise FileNotFoundError(f"Video source could not be resolved.")

            def update_progress(p, msg):
                TASKS[task_id]["progress"] = p
                TASKS[task_id]["message"] = msg

            out_filename = f"short_{task_id[:8]}.mp4"
            render_res = renderer.render_short_video(
                input_video_path=resolved_video_path,
                start_time=start_time,
                end_time=end_time,
                top_hook_banner=top_hook_banner,
                badge_text=badge_text,
                subtitles=subtitles,
                layout_mode=layout_mode,
                style_preset=style_preset,
                output_filename=out_filename,
                progress_callback=update_progress
            )

            TASKS[task_id]["status"] = "done"
            TASKS[task_id]["progress"] = 100
            TASKS[task_id]["message"] = "Short video rendering complete!"
            TASKS[task_id]["result"] = render_res

        except Exception as e:
            TASKS[task_id]["status"] = "error"
            TASKS[task_id]["error"] = str(e)
            TASKS[task_id]["message"] = f"Rendering error: {e}"

    thread = threading.Thread(target=run_render_task, daemon=True)
    thread.start()
    return jsonify({"success": True, "task_id": task_id})


@app.route("/api/progress/<task_id>", methods=["GET"])
def get_progress(task_id):
    task = TASKS.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "Task not found"}), 404
    return jsonify(task)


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
