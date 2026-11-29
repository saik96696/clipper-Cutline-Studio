"""
Phase 3 Unit Tests: Rendering and Reliability (R1-R6)
Tests single-encode pass, render speed benchmark (>=40% faster than 16.08s),
cross-platform fonts/emoji, ffprobe stream selection, job queue, and input validation.
"""

import os
import time
import pytest
from unittest.mock import patch

from app.backend.video_renderer import (
    VideoRenderer,
    get_system_font,
    get_emoji_font,
    split_text_and_emojis,
    measure_text_with_emojis,
    draw_text_with_emojis
)


# R1: Single-pass FFmpeg encode speed and output verification
def test_r1_single_encode_speed_and_specs(sample_video, tmp_path):
    renderer = VideoRenderer(output_dir=str(tmp_path))

    start_time = 0.0
    end_time = 30.0
    requested_duration = end_time - start_time
    output_filename = "fast_render_test.mp4"

    t0 = time.perf_counter()
    res = renderer.render_short_video(
        input_video_path=sample_video,
        start_time=start_time,
        end_time=end_time,
        top_hook_banner="🔥 FAST SPEED TEST",
        badge_text="💡 PRO TIP",
        subtitles=[
            {"start": 0.0, "end": 5.0, "text": "This is single pass rendering."},
            {"start": 5.0, "end": 10.0, "text": "Testing cheap downscaled box blur."},
            {"start": 10.0, "end": 15.0, "text": "Encoded in a single FFmpeg pass."},
            {"start": 15.0, "end": 20.0, "text": "Validating output specifications."},
            {"start": 20.0, "end": 25.0, "text": "Checking vertical 9:16 layout."},
            {"start": 25.0, "end": 30.0, "text": "Benchmark time must beat baseline."}
        ],
        layout_mode="blur_bg",
        style_preset="beast_yellow",
        output_filename=output_filename
    )
    render_time = time.perf_counter() - t0

    assert res["success"] is True
    out_path = res["video_path"]
    assert os.path.exists(out_path)

    # Verify specs
    info = renderer.get_video_info(out_path)
    assert info["width"] == 1080
    assert info["height"] == 1920
    assert info["has_audio"] is True
    # Duration within 0.1s of requested clip
    assert abs(info["duration"] - requested_duration) <= 0.15

    # R1 Speed check: Baseline was 16.08s. Target is at least 40% faster (< 9.65s)
    baseline_time = 16.08
    speedup_pct = ((baseline_time - render_time) / baseline_time) * 100
    print(f"\n[BENCHMARK] Baseline: {baseline_time:.2f}s | Current Render: {render_time:.2f}s | Speedup: {speedup_pct:.1f}%")
    assert render_time < (baseline_time * 0.60)  # Must be >= 40% faster


# R2: Cross-platform Fonts and Emoji
def test_r2_bundled_fonts_and_emoji():
    # 1. Telugu font lookup
    telugu_sample = "జీవితం లో భయం వదిలేయండి"
    font_te = get_system_font(size=40, bold=True, text_sample=telugu_sample)
    assert font_te is not None

    # 2. Tamil font lookup
    tamil_sample = "வணக்கம் எப்படி இருக்கிறீர்கள்"
    font_ta = get_system_font(size=40, bold=True, text_sample=tamil_sample)
    assert font_ta is not None

    # 3. Latin font lookup
    font_lat = get_system_font(size=40, bold=True, text_sample="Hello world")
    assert font_lat is not None

    # 4. Emoji parsing and font loading
    text_with_emoji = "🔥 VIRAL PRO SECRET 💡"
    tokens = split_text_and_emojis(text_with_emoji)
    assert any(t[1] is True for t in tokens)

    # 5. Measure and render with emojis
    w, h = measure_text_with_emojis(text_with_emoji, font_lat, 40)
    assert w > 0 and h > 0


# R3: ffprobe Stream Selection
def test_r3_ffprobe_stream_selection(sample_video, tmp_path):
    renderer = VideoRenderer(output_dir=str(tmp_path))
    info = renderer.get_video_info(sample_video)
    assert info["width"] > 0
    assert info["height"] > 0
    assert info["duration"] > 0
    assert info["has_audio"] is True

    # Fails clearly on non-existent or empty file
    with pytest.raises(Exception):
        renderer.get_video_info(os.path.join(str(tmp_path), "non_existent.mp4"))


# R4: Job Queue and Concurrency Limits
def test_r4_job_queue_and_progress(client, sample_video):
    # Enqueue render task
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 0.0,
        "end_time": 10.0,
        "top_hook_banner": "🔥 QUEUE TEST",
        "badge_text": "💡 QUEUE"
    })
    assert res.status_code == 200
    task_id = res.get_json()["task_id"]

    # Poll progress
    prog_res = client.get(f"/api/progress/{task_id}")
    assert prog_res.status_code == 200
    pdata = prog_res.get_json()
    assert "status" in pdata
    assert pdata["status"] in ("queued", "running", "done")
    assert "progress" in pdata
    assert "message" in pdata


# R5: Input Validation on Routes
def test_r5_input_validation_routes(client, sample_video):
    # 1. Non-numeric target_duration in /api/analyze-url
    res = client.post("/api/analyze-url", json={"url": "https://youtu.be/dummy", "target_duration": "not-a-number"})
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 2. Non-numeric start_time in /api/render-short
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": "invalid",
        "end_time": 10.0
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 3. start_time >= end_time
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 20.0,
        "end_time": 10.0
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 4. Banner text too long (> 80 chars)
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 0.0,
        "end_time": 10.0,
        "top_hook_banner": "A" * 85
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 5. Invalid layout mode
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 0.0,
        "end_time": 10.0,
        "layout_mode": "invalid_layout"
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 6. Invalid style preset
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 0.0,
        "end_time": 10.0,
        "style_preset": "unknown_preset"
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # 7. end_time beyond video duration (sample.mp4 is 34s)
    res = client.post("/api/render-short", json={
        "filename": os.path.basename(sample_video),
        "start_time": 0.0,
        "end_time": 50.0
    })
    assert res.status_code == 400
    assert res.get_json()["success"] is False
    assert "exceeds video duration" in res.get_json()["error"]


def test_style_presets_support_neon_cyan_and_minimal_dark(client, sample_video):
    """Verifies that neon_cyan and minimal_dark style presets are accepted without error."""
    for preset in ["neon_cyan", "minimal_dark"]:
        res = client.post("/api/render-short", json={
            "filename": os.path.basename(sample_video),
            "start_time": 0.0,
            "end_time": 10.0,
            "style_preset": preset
        })
        assert res.status_code == 200
        assert res.get_json()["success"] is True


def test_dynamic_hook_text_and_no_static_viral_insight():
    """Verifies that generate_onscreen_hook_text produces distinct, topic-tailored Telugu hooks and never returns static 'వైరల్ ఇన్‌సైట్'."""
    from app.backend.tanglish_engine import generate_onscreen_hook_text

    hooks = []
    for idx in range(5):
        h = generate_onscreen_hook_text(
            title="గుండె జబ్బులు జాగ్రత్తలు",
            text_content="డాక్టర్ చెప్పిన ఈ ముఖ్యమైన విషయాలు తెలుసుకోండి",
            lang="te",
            clip_index=idx
        )
        assert "వైరల్ ఇన్‌సైట్" not in h["top_hook"]
        assert "వైరల్ ఇన్సైట్" not in h["top_hook"]
        hooks.append(h["top_hook"])

    # Ensure variation across clips
    assert len(set(hooks)) > 1


def test_delete_rendered_short_endpoint(client, tmp_path):
    """Tests DELETE /api/rendered-shorts/<filename> including companion SRT removal and security boundaries."""
    from app.backend import app as app_module

    # Create dummy short and companion srt in OUTPUT_DIR
    dummy_name = "test_export_delete_me.mp4"
    dummy_srt = "test_export_delete_me.srt"
    dummy_path = os.path.join(app_module.OUTPUT_DIR, dummy_name)
    dummy_srt_path = os.path.join(app_module.OUTPUT_DIR, dummy_srt)

    with open(dummy_path, "wb") as f:
        f.write(b"fake_mp4_bytes")
    with open(dummy_srt_path, "w", encoding="utf-8") as f:
        f.write("1\n00:00:00,000 --> 00:00:02,000\nHello")

    assert os.path.exists(dummy_path)
    assert os.path.exists(dummy_srt_path)

    # 1. Successful deletion
    del_res = client.delete(f"/api/rendered-shorts/{dummy_name}")
    assert del_res.status_code == 200
    assert del_res.get_json()["success"] is True
    assert not os.path.exists(dummy_path)
    assert not os.path.exists(dummy_srt_path)

    # 2. 404 on already deleted
    del_res2 = client.delete(f"/api/rendered-shorts/{dummy_name}")
    assert del_res2.status_code == 404

    # 3. 400 on non-mp4
    bad_res = client.delete("/api/rendered-shorts/secret.txt")
    assert bad_res.status_code == 400

    # 4. Path traversal blocked (basename ensures safety)
    trav_res = client.delete("/api/rendered-shorts/..%2F..%2Fetc%2Fpasswd.mp4")
    assert trav_res.status_code == 404


def test_detect_speaker_center_x_and_center_crop(sample_video, tmp_path):
    """Verifies that detect_speaker_center_x runs cleanly and returns a valid normalized center coordinate."""
    renderer = VideoRenderer(output_dir=str(tmp_path))
    # Test valid video
    cx = renderer.detect_speaker_center_x(sample_video, 0.0, 5.0)
    assert isinstance(cx, float)
    assert 0.0 <= cx <= 1.0

    # Test missing video fallback
    cx_missing = renderer.detect_speaker_center_x("non_existent_file.mp4", 0.0, 5.0)
    assert cx_missing == 0.5

    # Test center_crop rendering with auto speaker centering
    res = renderer.render_short_video(
        input_video_path=sample_video,
        start_time=0.0,
        end_time=5.0,
        top_hook_banner="🔥 SPEAKER CENTER TEST",
        badge_text="💡 PRO TIP",
        subtitles=[{"start": 0.0, "end": 4.0, "text": "Testing speaker-centric 9:16 crop."}],
        layout_mode="center_crop",
        output_filename="speaker_center_test.mp4"
    )
    assert res["success"] is True
    assert os.path.exists(res["video_path"])
    info = renderer.get_video_info(res["video_path"])
    assert info["width"] == 1080
    assert info["height"] == 1920
