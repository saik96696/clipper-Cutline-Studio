"""
Batch Short Form Video Producer for Dr. Naresh Babu YouTube Video (BQO7qvAxLxg)
Extracts, formats to 9:16, burns top hook banner & subtitles for top ranked clips.
"""

import os
import sys
import json
import subprocess
from app.backend.video_renderer import VideoRenderer

TOP_CLIPS = [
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
    },
    {
        "id": "clip_03",
        "name": "Clip_03_Healing_Before_Billing",
        "start": 5325.15,
        "end": 5358.95,
        "duration": 33.8,
        "banner": "🔥 ZERO UPFRONT COST",
        "badge": "💡 HEAL FIRST BILL LATER"
    },
    {
        "id": "clip_04",
        "name": "Clip_04_The_Spinal_Trap",
        "start": 4028.34,
        "end": 4061.84,
        "duration": 33.5,
        "banner": "🚨 THE SPINAL TRAP",
        "badge": "💡 WALKING IS NOT ENOUGH"
    },
    {
        "id": "clip_05",
        "name": "Clip_05_Stop_The_Excuse",
        "start": 4988.05,
        "end": 5021.55,
        "duration": 33.5,
        "banner": "⚡ STOP THE EXCUSE",
        "badge": "💡 THE NO TIME MYTH"
    }
]


def render_clip(clip_data):
    cid = clip_data["id"]
    name = clip_data["name"]
    s_time = clip_data["start"]
    e_time = clip_data["end"]
    dur = round(e_time - s_time, 2)
    banner = clip_data["banner"]
    badge = clip_data["badge"]

    print(f"\n==========================================")
    print(f"🎬 Processing {name} ({s_time}s - {e_time}s, {dur}s)")
    print(f"==========================================")

    raw_file = f"app/uploads/{cid}_raw.mp4"
    out_file = f"{name}.mp4"

    # 1. Download specific section if not already downloaded
    if not os.path.exists(raw_file):
        print(f"Downloading stream segment for {cid}...")
        cmd = [
            "yt-dlp",
            "--extractor-args", "youtube:player_client=android,mweb",
            "--download-sections", f"*{s_time - 0.5}-{e_time + 0.5}",
            "-f", "18/best[height<=720]",
            "-o", raw_file,
            "https://www.youtube.com/watch?v=BQO7qvAxLxg"
        ]
        subprocess.run(cmd, check=True)

    # 2. Extract & Rebase Subtitles
    with open("app/uploads/transcript_BQO7qvAxLxg.json") as f:
        full_ts = json.load(f)

    clip_subs = [s for s in full_ts if s["start"] >= s_time - 0.5 and s["end"] <= e_time + 1.0]
    rebased = []
    for s in clip_subs:
        st = max(0.0, round(s["start"] - s_time, 2))
        en = min(dur, round(s["end"] - s_time, 2))
        if en > st:
            rebased.append({"start": st, "end": en, "text": s["text"]})

    # 3. Render 9:16 Short Video
    renderer = VideoRenderer(output_dir="app/outputs")
    res = renderer.render_short_video(
        input_video_path=raw_file,
        start_time=0.0,
        end_time=dur,
        top_hook_banner=banner,
        badge_text=badge,
        subtitles=rebased,
        layout_mode="blur_bg",
        style_preset="beast_yellow",
        output_filename=out_file,
        progress_callback=lambda p, msg: print(f"[{p}%] {msg}")
    )

    print(f"✅ Finished {name}! Video saved to: {res['video_path']}")
    return res


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "all"
    if target == "all":
        for c in TOP_CLIPS:
            render_clip(c)
    else:
        matched = next((c for c in TOP_CLIPS if c["id"] == target or c["name"] == target), None)
        if matched:
            render_clip(matched)
        else:
            print(f"Clip {target} not found. Available: {[c['id'] for c in TOP_CLIPS]}")
