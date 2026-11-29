"""
Phase 2 Unit Tests: Broken and Misleading Features (B0-B6)
Tests JSON error responses, video upload, Tanglish conversion,
Gemini windowing/schema/rebasing, score realism, and Telugu engine.
"""

import os
import io
import json
import pytest
from unittest.mock import MagicMock, patch

from app.backend.tanglish_engine import (
    detect_script,
    telugu_to_tanglish,
    tamil_to_tanglish,
    optimize_subtitle_segments_for_shorts,
    generate_onscreen_hook_text,
    HOOKS
)
from app.backend.retention_analyzer import (
    RetentionAnalyzer,
    slice_and_rebase,
    count_keyword_hits
)


# B0: Error Handlers return JSON
def test_b0_error_handlers_return_json(client):
    # 404 for unknown api route
    res = client.get("/api/non-existent-endpoint")
    assert res.status_code == 404
    assert res.is_json
    data = res.get_json()
    assert data["success"] is False
    assert "error" in data

    # 405 Method Not Allowed
    res = client.post("/api/settings")  # GET only
    assert res.status_code == 405
    assert res.is_json
    data = res.get_json()
    assert data["success"] is False


# B1: Upload Video Endpoint
def test_b1_upload_video_validation(client):
    # Missing video field
    res = client.post("/api/upload-video", data={})
    assert res.status_code == 400
    assert res.get_json()["success"] is False

    # Disallowed file extension (.txt)
    txt_file = (io.BytesIO(b"Hello world"), "test.txt")
    res = client.post("/api/upload-video", data={"video": txt_file}, content_type="multipart/form-data")
    assert res.status_code == 400
    assert res.get_json()["success"] is False
    assert "Invalid video extension" in res.get_json()["error"]


def test_b1_upload_sample_video_success(client, sample_video):
    with open(sample_video, "rb") as f:
        video_data = io.BytesIO(f.read())

    res = client.post(
        "/api/upload-video",
        data={"video": (video_data, "sample.mp4")},
        content_type="multipart/form-data"
    )
    assert res.status_code == 200
    assert res.is_json
    data = res.get_json()
    assert data["success"] is True
    assert "video_info" in data
    vinfo = data["video_info"]
    assert vinfo["filename"].startswith("upload_")
    assert vinfo["has_captions"] is False
    assert vinfo["channel"] == "Local Upload"
    assert vinfo["duration"] > 0
    assert len(data["clips"]) > 0
    assert data["clips"][0]["source"] == "heuristic"


# B2: Tanglish Conversion Endpoint
def test_b2_convert_tanglish_chunking_and_order(client):
    # 12-word line to test chunking into max 5 words
    twelve_word_text = "one two three four five six seven eight nine ten eleven twelve"
    subtitles = [{
        "start": 10.0,
        "end": 20.0,
        "text": twelve_word_text
    }]

    res = client.post("/api/convert-tanglish", json={"subtitles": subtitles, "caption_mode": "roman"})
    assert res.status_code == 200
    assert res.is_json
    data = res.get_json()
    assert data["success"] is True
    chunks = data["subtitles"]

    # 12 words / 5 = 3 chunks (5, 5, 2)
    assert len(chunks) == 3
    for c in chunks:
        words = c["text"].split()
        assert len(words) <= 5
        assert c["start"] < c["end"]

    # Strictly increasing, non-overlapping times
    for i in range(len(chunks) - 1):
        assert chunks[i]["end"] <= chunks[i + 1]["start"] + 0.05
        assert chunks[i]["start"] < chunks[i + 1]["start"]


def test_b2_convert_tanglish_invalid_payload(client):
    res = client.post("/api/convert-tanglish", json={"subtitles": "not-a-list"})
    assert res.status_code == 400
    assert res.get_json()["success"] is False


# B3 & B4: slice_and_rebase & Gemini Subtitle Timing
def test_b4_slice_and_rebase_rebases_to_zero_and_bounds():
    segments = [
        {"start": 100.0, "end": 105.0, "text": "Segment A"},
        {"start": 105.0, "end": 112.0, "text": "Segment B"},
        {"start": 112.0, "end": 120.0, "text": "Segment C"},
        {"start": 120.0, "end": 135.0, "text": "Segment D"}
    ]

    rebased, snapped_s, snapped_e = slice_and_rebase(
        segments,
        start=103.0,
        end=118.0,
        max_duration=35.0,
        video_duration=200.0
    )

    # Snaps start to segment at/before 103.0 -> 100.0
    assert snapped_s == 100.0
    # Snaps end to segment at/after 118.0 -> 120.0
    assert snapped_e == 120.0

    # Subtitles must all start >= 0.0 and end <= (snapped_e - snapped_s)
    clip_duration = snapped_e - snapped_s
    for sub in rebased:
        assert sub["start"] >= 0.0
        assert sub["end"] <= clip_duration + 0.05
        assert sub["start"] < sub["end"]


def test_b4_gemini_mocked_rebasing(monkeypatch, tmp_path):
    analyzer = RetentionAnalyzer(gemini_api_key="dummy_key", cache_dir=str(tmp_path))

    transcript_segments = [
        {"start": 50.0, "end": 55.0, "text": "This is absolute start at 50s."},
        {"start": 55.0, "end": 65.0, "text": "Continuing the thought until 65s."},
        {"start": 65.0, "end": 82.0, "text": "Concludes here at 82 seconds."}
    ]

    mock_gemini_response = MagicMock()
    mock_gemini_response.text = json.dumps([{
        "title": "Mocked High Viral Clip",
        "start_time": 50.0,
        "end_time": 82.0,
        "virality_score": 88,
        "retention_score": 85,
        "info_density_score": 90,
        "hook_strength": 92,
        "hook_reason": "Curiosity hook",
        "value_takeaway": "Insight",
        "top_banner_text": "🔥 TOP SECRET",
        "badge_text": "💡 TIP",
        "callout_text": "Watch this"
    }])

    with patch("google.genai.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_gemini_response
        mock_client_cls.return_value = mock_client

        clips = analyzer._analyze_with_gemini(
            video_duration=120.0,
            transcript_segments=transcript_segments,
            video_title="Test Video",
            video_description="",
            max_duration=38.0
        )

        assert len(clips) == 1
        clip = clips[0]
        assert clip["source"] == "gemini"
        assert clip["start"] == 50.0
        assert clip["end"] == 82.0
        assert clip["duration"] == 32.0

        # Subtitles must all lie strictly within [0, clip.duration]
        for sub in clip["subtitles"]:
            assert sub["start"] >= 0.0
            assert sub["end"] <= clip["duration"] + 0.1
            assert sub["start"] < sub["end"]


# B5: Realistic Scoring without Fabricated Floors
def test_b5_heuristic_scores_and_hook_reason(tmp_path):
    analyzer = RetentionAnalyzer(cache_dir=str(tmp_path))

    # Low virality text without question mark, numbers, or keywords
    segments = [
        {"start": 0.0, "end": 5.0, "text": "um yeah hello there"},
        {"start": 5.0, "end": 10.0, "text": "just walked along the street"},
        {"start": 10.0, "end": 16.0, "text": "nothing much happened"}
    ]

    clips = analyzer._heuristic_analysis(
        video_duration=16.0,
        transcript_segments=segments,
        video_title="Quiet walk",
        max_duration=35.0
    )

    assert len(clips) >= 1
    clip = clips[0]
    assert clip["source"] == "heuristic"
    # Previously hardcoded at 95 or floored at 65; now should reflect lower score
    assert clip["virality_score"] < 65
    assert clip["virality_score"] >= 0


# B6: Telugu-First Engine, Transliteration, Tamil Fixes & Hooks
def test_b6_script_detection():
    assert detect_script("నమస్కారం ఎలా ఉన్నారు?") == "telugu"
    assert detect_script("வணக்கம் எப்படி இருக்கிறீர்கள்?") == "tamil"
    assert detect_script("Hello how are you?") == "latin"


def test_b6_telugu_transliteration_and_modes():
    telugu_text = "జీవితం లో భయం వదిలేయండి"

    # Native mode preserves Telugu
    assert detect_script(telugu_text) == "telugu"
    opt_native = optimize_subtitle_segments_for_shorts(
        [{"start": 0, "end": 3, "text": telugu_text}],
        caption_mode="native"
    )
    assert any("జీవితం" in sub["text"] for sub in opt_native)

    # Roman mode transliterates and removes all Telugu code points (U+0C00-0C7F)
    romanized = telugu_to_tanglish(telugu_text)
    assert not any(0x0C00 <= ord(c) <= 0x0C7F for c in romanized)
    assert "jeevitam" in romanized.lower() or "jivitam" in romanized.lower()


def test_b6_tamil_fixes():
    # பறவை -> paravai
    paravai = tamil_to_tanglish("பறவை")
    assert not any(0x0B80 <= ord(c) <= 0x0BFF for c in paravai)
    assert "paravai" in paravai.lower()

    # றெண்டு -> rendu (Tamil word for 2: \u0bb1\u0bc6\u0ba3\u0bcd\u0b9f\u0bc1)
    rendu = tamil_to_tanglish("\u0bb1\u0bc6\u0ba3\u0bcd\u0b9f\u0bc1")
    assert not any(0x0B80 <= ord(c) <= 0x0BFF for c in rendu)
    assert "rendu" in rendu.lower()


def test_b6_english_does_not_produce_tamil_hooks():
    hook_data = generate_onscreen_hook_text(title="Did you know this secret?", lang="en")
    # Must NOT produce Tamil phrases like 'Ungalukku theriyuma?'
    assert "ungalukku" not in hook_data["top_hook"].lower()
    assert "paarunga" not in hook_data["callout_text"].lower()


def test_b6_keyword_scoring_word_boundary():
    # Word boundary: 'free' must not match inside 'carefree'
    text_with_carefree = "He was completely carefree all day."
    hits_carefree = count_keyword_hits(text_with_carefree, lang="en")
    assert hits_carefree == 0

    text_with_free = "Get this product completely free today."
    hits_free = count_keyword_hits(text_with_free, lang="en")
    assert hits_free >= 1
