"""
ClipMax Tanglish AI - Web Application Backend
Flask Server orchestrating YouTube Clipping, Retention Analysis,
Subtitling, and 9:16 Video Rendering.
"""

import os
import sys
import uuid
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
from app.backend.tanglish_engine import (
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

UPLOAD_DIR = os.path.abspath("app/uploads")
OUTPUT_DIR = os.path.abspath("app/outputs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

TASKS: Dict[str, Dict[str, Any]] = {}

downloader = YouTubeDownloader(download_dir=UPLOAD_DIR)
renderer = VideoRenderer(output_dir=OUTPUT_DIR)


def get_retention_analyzer() -> RetentionAnalyzer:
    api_key = os.getenv("GEMINI_API_KEY")
    return RetentionAnalyzer(gemini_api_key=api_key)


@app.route("/")
def index():
    return send_from_directory("../static", "index.html")


@app.route("/<path:path>")
def static_proxy(path):
    return send_from_directory("../static", path)


@app.route("/api/settings", methods=["GET"])
def get_settings():
    has_gemini = bool(os.getenv("GEMINI_API_KEY"))
    has_cookies = bool(downloader.get_cookie_file())
    return jsonify({
        "has_gemini_api_key": has_gemini,
        "has_cookies": has_cookies,
        "cookie_path": downloader.get_cookie_file(),
        "default_max_duration": 40.0
    })


@app.route("/api/save-cookies", methods=["POST"])
def save_cookies():
    data = request.json or {}
    cookies_content = data.get("cookies", "").strip()
    if not cookies_content:
        return jsonify({"success": False, "error": "No cookies content provided"}), 400

    cookie_path = os.path.join(UPLOAD_DIR, "cookies.txt")
    with open(cookie_path, "w", encoding="utf-8") as f:
        f.write(cookies_content)

    return jsonify({"success": True, "message": "Cookies saved successfully to app/uploads/cookies.txt"})


@app.route("/api/save-settings", methods=["POST"])
def save_settings():
    data = request.json or {}
    api_key = data.get("gemini_api_key", "").strip()

    env_path = os.path.join(WORKSPACE_DIR, ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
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

    with open(env_path, "w") as f:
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
    clips = analyzer.analyze_and_find_clips(
        video_duration=info.get("duration", 60.0),
        transcript_segments=subs,
        video_title=info.get("title", ""),
        video_description=info.get("description", ""),
        target_max_duration=target_duration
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

    TASKS[task_id] = {
        "status": "queued",
        "progress": 5,
        "message": "Initializing render task...",
        "result": None,
        "error": None
    }

    def run_render_task():
        try:
            video_path = None
            if filename:
                p1 = os.path.join(WORKSPACE_DIR, filename)
                p2 = os.path.join(UPLOAD_DIR, filename)
                if os.path.exists(p1):
                    video_path = p1
                elif os.path.exists(p2):
                    video_path = p2

            if not video_path and url:
                TASKS[task_id]["progress"] = 10
                TASKS[task_id]["message"] = "Downloading YouTube video stream..."
                video_path = downloader.download_video(url, output_filename=f"{task_id}.mp4")

            if not video_path or not os.path.exists(video_path):
                raise FileNotFoundError(f"Video source could not be resolved.")

            def update_progress(p, msg):
                TASKS[task_id]["progress"] = p
                TASKS[task_id]["message"] = msg

            out_filename = f"short_{task_id[:8]}.mp4"
            render_res = renderer.render_short_video(
                input_video_path=video_path,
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
    candidates = [
        os.path.join(OUTPUT_DIR, safe_name),
        os.path.join(UPLOAD_DIR, safe_name),
        os.path.join(WORKSPACE_DIR, safe_name),
    ]
    target_path = next((p for p in candidates if os.path.isfile(p)), None)
    if not target_path:
        return jsonify({"success": False, "error": f"File '{filename}' not found."}), 404
    return send_file(target_path, conditional=True)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"🚀 ClipMax Tanglish AI server running at http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
