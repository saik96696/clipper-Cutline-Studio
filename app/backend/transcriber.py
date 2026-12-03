"""
Transcriber Module
Provides local Whisper (whisper.cpp / whisper-cli) audio transcription
for local videos and automatic gap-filling for YouTube clips where
auto-captions drop code-switched English, Telugu, or other languages.
"""

import os
import re
import shutil
import tempfile
import subprocess
from typing import List, Dict, Any, Optional

from .tanglish_engine import optimize_subtitle_segments_for_shorts, clean_and_deoverlap_subtitles

DEFAULT_WHISPER_MODEL = os.path.abspath(
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "ggml-large-v3-turbo-q5_0.bin")
)


def _parse_srt_segments(srt_path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(srt_path):
        return []
    with open(srt_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    time_re = re.compile(
        r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
    )

    def to_sec(h, m, s, ms):
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

    segments: List[Dict[str, Any]] = []
    blocks = re.split(r"\r?\n\r?\n", content.strip())
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = None
        for idx, ln in enumerate(lines):
            m = time_re.search(ln)
            if m:
                ts_idx = idx
                g = m.groups()
                start = to_sec(g[0], g[1], g[2], g[3])
                end = to_sec(g[4], g[5], g[6], g[7])
                break
        if ts_idx is None:
            continue
        text = " ".join(lines[ts_idx + 1 :]).strip()
        if not text:
            continue
        dur = max(0.2, end - start)
        clean_low = re.sub(r"[^a-z0-9\u0c00-\u0c7f\u0b80-\u0bff]+", "", text.lower())
        # Filter out classic Whisper silence hallucinations (e.g., "Thank you." over a 25s silent span, or pure punctuation)
        if not clean_low:
            continue
        if dur >= 10.0 and clean_low in ("thankyou", "thanksforwatching", "you", "bye", "subtitlesby"):
            continue
        segments.append({
            "start": round(start, 2),
            "end": round(max(start + 0.2, end), 2),
            "duration": round(dur, 2),
            "text": text,
            "words": text.split()
        })
    return segments


def transcribe(
    video_path: str,
    language: str = "auto",
    start_time: float = 0.0,
    end_time: Optional[float] = None,
    model_path: str = DEFAULT_WHISPER_MODEL
) -> List[Dict[str, Any]]:
    """
    Transcribe speech from a video/audio file using whisper-cli (whisper.cpp).
    Supports auto-detection across Telugu, English, Tamil, Hindi, and mixed speech.
    """
    if not os.path.exists(video_path):
        return []
    whisper_bin = shutil.which("whisper-cli")
    if not whisper_bin or not os.path.exists(model_path):
        return []

    temp_dir = tempfile.mkdtemp(prefix="cutline_whisper_")
    wav_path = os.path.join(temp_dir, "audio.wav")
    out_base = os.path.join(temp_dir, "transcript")

    try:
        ff_cmd = ["ffmpeg", "-y"]
        if start_time > 0:
            ff_cmd.extend(["-ss", f"{start_time:.3f}"])
        if end_time is not None and end_time > start_time:
            ff_cmd.extend(["-t", f"{(end_time - start_time):.3f}"])
        ff_cmd.extend([
            "-i", video_path,
            "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            wav_path
        ])
        subprocess.run(ff_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 1000:
            return []

        w_cmd = [
            whisper_bin,
            "-m", model_path,
            "-l", language or "auto",
            "-mc", "0",
            "-ml", "38",
            "-sow",
            "-f", wav_path,
            "-osrt",
            "-of", out_base
        ]
        subprocess.run(w_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        return _parse_srt_segments(out_base + ".srt")
    except Exception as e:
        print(f"[Transcriber] whisper-cli error: {e}")
        return []
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def fill_subtitle_gaps(
    video_path: str,
    start_time: float,
    end_time: float,
    subtitles: List[Dict[str, Any]],
    min_gap_sec: float = 1.8,
    caption_mode: str = "native"
) -> List[Dict[str, Any]]:
    """
    Detects any missing speech gaps (>= min_gap_sec) in a clip's subtitle track
    and uses Whisper auto-language detection to transcribe every spoken word
    (Telugu, English, or any other language) inside those gaps.
    """
    clip_dur = max(0.0, float(end_time) - float(start_time))
    if clip_dur <= 0.5 or not os.path.exists(video_path):
        return subtitles

    whisper_bin = shutil.which("whisper-cli")
    if not whisper_bin or not os.path.exists(DEFAULT_WHISPER_MODEL):
        return subtitles

    existing = sorted(
        [dict(s) for s in (subtitles or []) if str(s.get("text", "")).strip()],
        key=lambda x: float(x.get("start", 0.0))
    )

    gaps = []
    if not existing:
        gaps.append((0.0, clip_dur))
    else:
        first_s = float(existing[0].get("start", 0.0))
        if first_s >= min_gap_sec:
            gaps.append((0.0, first_s))
        for i in range(len(existing) - 1):
            cur_e = float(existing[i].get("end", 0.0))
            nxt_s = float(existing[i + 1].get("start", 0.0))
            if nxt_s - cur_e >= min_gap_sec:
                gaps.append((cur_e, nxt_s))
        last_e = float(existing[-1].get("end", 0.0))
        if clip_dur - last_e >= min_gap_sec:
            gaps.append((last_e, clip_dur))

    if not gaps:
        return clean_and_deoverlap_subtitles(existing)

    merged = list(existing)
    for g_start, g_end in gaps:
        abs_s = float(start_time) + g_start
        abs_e = float(start_time) + g_end
        raw_gap_subs = transcribe(
            video_path=video_path,
            language="auto",
            start_time=abs_s,
            end_time=abs_e
        )
        if not raw_gap_subs:
            continue

        rebased_gap = []
        for gs in raw_gap_subs:
            rs = round(g_start + float(gs["start"]), 2)
            re_ = round(min(g_end, g_start + float(gs["end"])), 2)
            if re_ <= rs + 0.15:
                continue
            rebased_gap.append({
                "start": rs,
                "end": re_,
                "duration": round(re_ - rs, 2),
                "text": gs["text"],
                "words": gs["text"].split()
            })

        if rebased_gap:
            formatted_gap = optimize_subtitle_segments_for_shorts(
                rebased_gap,
                max_words_per_screen=5,
                caption_mode=caption_mode or "native"
            )
            merged.extend(formatted_gap)

    return clean_and_deoverlap_subtitles(merged)
