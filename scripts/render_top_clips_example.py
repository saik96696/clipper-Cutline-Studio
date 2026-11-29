"""
Batch Short Form Video Producer Example Script
Reads a video ID and clip list from a JSON configuration file,
extracts, formats to 9:16 vertical ratio, burns hook headers and subtitles,
and renders outputs using Cutline Studio's VideoRenderer.

Usage:
    python scripts/render_top_clips_example.py [path_to_config.json]
"""

import os
import sys
import json
import argparse
from typing import Dict, Any, List

# Ensure repo root is on sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.backend.video_renderer import VideoRenderer
from app.backend.tanglish_engine import optimize_subtitle_segments_for_shorts


DEFAULT_CONFIG: Dict[str, Any] = {
    "video_id": "BQO7qvAxLxg",
    "video_title": "Dr. Naresh Babu - Spine & Neuro Surgeon Interview",
    "clips": [
        {
            "id": "clip_01",
            "name": "Clip_01_I_Am_Only_A_Vehicle",
            "start": 5582.25,
            "end": 5615.85,
            "duration": 33.6,
            "banner": "🔥 NOT MY SUCCESS",
            "badge": "💡 I AM ONLY A VEHICLE"
        },
        {
            "id": "clip_02",
            "name": "Clip_02_Total_Surrender",
            "start": 5366.95,
            "end": 5400.05,
            "duration": 33.1,
            "banner": "🔥 TOTAL SURRENDER",
            "badge": "📜 LIFE IN YOUR HANDS"
        }
    ]
}


def load_config(config_path: str) -> Dict[str, Any]:
    if not os.path.exists(config_path):
        print(f"Config file not found at '{config_path}'. Using default configuration.")
        return DEFAULT_CONFIG
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description="Batch render top clips from a JSON config.")
    parser.add_argument("config", nargs="?", default=None, help="Path to JSON configuration file")
    parser.add_argument("--output-dir", default="app/outputs", help="Directory for rendered MP4 clips")
    args = parser.parse_args()

    config = load_config(args.config) if args.config else DEFAULT_CONFIG
    video_id = config.get("video_id", "sample")
    clips = config.get("clips", [])

    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)
    renderer = VideoRenderer(output_dir=output_dir)

    # Locate source video
    source_candidates = [
        config.get("video_path", ""),
        os.path.join("app/uploads", f"{video_id}.mp4"),
        os.path.join("app/samples", f"{video_id}.mp4"),
        os.path.join("tests/fixtures", "sample.mp4")
    ]
    source_video = next((p for p in source_candidates if p and os.path.exists(p)), None)
    if not source_video:
        print(f"Error: Could not locate source video for ID '{video_id}'. Checked: {source_candidates}")
        sys.exit(1)

    print(f"Rendering {len(clips)} clips for video '{video_id}' from source '{source_video}'...")

    for idx, clip in enumerate(clips):
        c_id = clip.get("id", f"clip_{idx+1:02d}")
        out_name = f"{c_id}.mp4"
        start_t = float(clip["start"])
        end_t = float(clip["end"])
        banner = clip.get("banner", "🔥 VIRAL SHORTS CLIP")
        badge = clip.get("badge", "💡 PRO SECRET")
        subs = clip.get("subtitles", [])

        print(f"\n[{idx+1}/{len(clips)}] Rendering {c_id} ({start_t:.1f}s - {end_t:.1f}s)...")
        res = renderer.render_short_video(
            input_video_path=source_video,
            start_time=start_t,
            end_time=end_t,
            top_hook_banner=banner,
            badge_text=badge,
            subtitles=subs,
            output_filename=out_name,
            progress_callback=lambda p, msg: print(f"  Progress: {p}% - {msg}")
        )
        print(f"  Done: {res['video_path']} ({res['size_bytes'] / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
