"""
Retention & Virality Analyzer
Identifies high-value retention and informative segments (30-40s)
for YouTube Shorts, Instagram Reels, and TikTok.
Supports Gemini AI structured analysis and smart offline heuristic ranking.
"""

import os
import re
import math
import json
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from pydantic import BaseModel, Field

from .tanglish_engine import (
    detect_script,
    telugu_to_tanglish,
    tamil_to_tanglish,
    optimize_subtitle_segments_for_shorts,
    generate_onscreen_hook_text,
    HOOKS
)

LATIN_KEYWORDS = [
    "inspire", "inspiration", "motivation", "success", "dream", "goals", "discipline",
    "hard work", "never give up", "mindset", "struggle", "failure", "courage",
    "strength", "believe", "focus", "habits", "lesson", "wisdom", "change",
    "transformation", "powerful", "growth", "purpose", "destiny", "truth",
    "secret", "trick", "method", "rule", "result", "doctor", "life", "money", "free"
]

TELUGU_KEYWORDS = [
    "ప్రేరణ", "విజయం", "లక్ష్యం", "ఆశ", "జీవితం", "పాఠం", "కష్టం", "మార్పు",
    "ఆలోచన", "శక్తి", "నమ్మకం", "ధైర్యం", "ఓటమి", "భయం", "సాధన", "కల",
    "పరిశ్రమ", "క్రమశిక్షణ", "గెలుపు", "సవాలు", "ఆత్మవిశ్వాసం", "గుండె",
    "మారాలి", "ఆలోచించండి", "సక్సెస్", "సాధించాలి", "లైఫ్", "విలువైన", "రహస్యం",
    "నిజం", "ముఖ్యమైన", "భవిష్యత్తు", "డాక్టర్", "ఆరోగ్యం", "డబ్బు"
]

TAMIL_KEYWORDS = [
    "vetri", "vazhkai", "nambikkai", "kanavu", "ragasiyam", "mukkiyam", "mukkiyamaana",
    "unmai", "theriyuma", "epdi", "yaen", "idhai", "solren", "thappu", "mudhal",
    "vazhi", "super", "kattayam", "marakkaadheenga", "paakkalaam"
]

HOOK_STARTERS_MAP = {
    "te": [
        "మీకు తెలుసా", "ఇది చూడండి", "ముఖ్యమైన", "రహస్యం", "ఎందుకు", "ఎలా",
        "జీవితంలో", "ఒక్క విషయం గుర్తుపెట్టుకోండి", "ఎప్పటికీ మర్చిపోవద్దు",
        "did you know", "if you want", "here is why", "the biggest", "stop doing",
        "watch this", "what happens when"
    ],
    "ta": [
        "ungalukku theriyuma", "idha paarunga", "indha video la", "mukkiyamana",
        "did you know", "if you want", "here is why"
    ],
    "en": [
        "did you know", "if you want", "here is why", "the biggest", "stop doing",
        "never forget", "the secret to", "watch this", "what happens when", "the secret behind"
    ]
}


class GeminiClipItem(BaseModel):
    title: str = Field(description="Catchy title for the 30-40s short clip")
    start_time: float = Field(description="Start time of the clip in seconds relative to the full video")
    end_time: float = Field(description="End time of the clip in seconds relative to the full video")
    virality_score: Optional[int] = Field(default=None, ge=0, le=100, description="Overall virality score 0-100")
    retention_score: Optional[int] = Field(default=None, ge=0, le=100, description="Expected retention flow score 0-100")
    info_density_score: Optional[int] = Field(default=None, ge=0, le=100, description="Information density score 0-100")
    hook_strength: Optional[int] = Field(default=None, ge=0, le=100, description="Hook strength score 0-100")
    hook_reason: Optional[str] = Field(default=None, description="Why this hook works based on content")
    value_takeaway: Optional[str] = Field(default=None, description="Key inspirational value takeaway for viewer")
    top_banner_text: Optional[str] = Field(default=None, description="Punchy upper banner text with emoji")
    badge_text: Optional[str] = Field(default=None, description="Sub-badge chip text")
    callout_text: Optional[str] = Field(default=None, description="Call-to-action text")
    style_preset: Optional[str] = Field(default="inspire_gold", description="Visual preset: inspire_gold, crimson_energy, emerald_growth, royal_purple, neon_cyan")


def slice_and_rebase(
    segments: List[Dict[str, Any]],
    start: float,
    end: float,
    max_duration: Optional[float] = None,
    video_duration: Optional[float] = None
) -> Tuple[List[Dict[str, Any]], float, float]:
    """
    Slices segments falling within [start, end] and rebases times to t - snapped_start.
    1. Snaps start to the start of the nearest segment at or before it.
    2. Snaps end to the end of the nearest segment at or after it.
    3. Clamps start >= 0 and end <= video_duration (if provided).
    4. If end - start exceeds max_duration, drops trailing segments rather than cutting mid-segment.
    5. Rebases all segment start/end times to t - snapped_start.
    Returns (rebased_segments, snapped_start, snapped_end).
    """
    if not segments:
        snapped_s = max(0.0, float(start))
        snapped_e = max(snapped_s, float(end))
        if video_duration:
            snapped_s = min(snapped_s, float(video_duration))
            snapped_e = min(snapped_e, float(video_duration))
        return [], round(snapped_s, 2), round(snapped_e, 2)

    sorted_segs = sorted(segments, key=lambda s: float(s.get("start", 0.0)))

    # 1. Snap start to nearest segment at or before it
    before_candidates = [s for s in sorted_segs if float(s.get("start", 0.0)) <= start]
    if before_candidates:
        snapped_start = float(before_candidates[-1].get("start", 0.0))
    else:
        snapped_start = float(sorted_segs[0].get("start", 0.0))

    # 2. Snap end to nearest segment at or after it
    after_candidates = [s for s in sorted_segs if float(s.get("end", s.get("start", 0.0))) >= end]
    if after_candidates:
        snapped_end = float(after_candidates[0].get("end", after_candidates[0].get("start", 0.0)))
    else:
        snapped_end = float(sorted_segs[-1].get("end", sorted_segs[-1].get("start", 0.0)))

    # 3. Clamp bounds
    snapped_start = max(0.0, snapped_start)
    if video_duration and video_duration > 0:
        snapped_start = min(snapped_start, float(video_duration))
        snapped_end = min(max(snapped_start, snapped_end), float(video_duration))
    else:
        snapped_end = max(snapped_start, snapped_end)

    # 4. Filter segments in window
    clip_segments = [
        s for s in sorted_segs
        if float(s.get("start", 0.0)) >= snapped_start - 0.01 and
           float(s.get("end", s.get("start", 0.0))) <= snapped_end + 0.01
    ]
    if not clip_segments:
        clip_segments = [
            s for s in sorted_segs
            if float(s.get("end", s.get("start", 0.0))) > snapped_start and
               float(s.get("start", 0.0)) < snapped_end
        ]

    # 5. Drop trailing segments if duration exceeds max_duration
    if max_duration and max_duration > 0:
        while len(clip_segments) > 1 and (
            float(clip_segments[-1].get("end", clip_segments[-1].get("start", 0.0))) -
            float(clip_segments[0].get("start", 0.0))
        ) > max_duration:
            clip_segments.pop()

        if clip_segments:
            snapped_end = float(clip_segments[-1].get("end", clip_segments[-1].get("start", 0.0)))

    # 6. Rebase segment times to (t - snapped_start)
    rebased_subs: List[Dict[str, Any]] = []
    for s in clip_segments:
        seg_s = max(0.0, round(float(s.get("start", 0.0)) - snapped_start, 2))
        raw_e = float(s.get("end", s.get("start", 0.0) + 1.5))
        seg_e = max(seg_s + 0.1, round(raw_e - snapped_start, 2))

        sub_dict = dict(s)
        sub_dict["start"] = seg_s
        sub_dict["end"] = seg_e
        sub_dict["duration"] = round(seg_e - seg_s, 2)
        rebased_subs.append(sub_dict)

    return rebased_subs, round(snapped_start, 2), round(snapped_end, 2)


def count_keyword_hits(text: str, lang: str = "te") -> int:
    """Matches keywords using word boundaries for Latin and substring/token for Indic."""
    text_lower = text.lower()
    total_hits = 0

    # Latin keywords with regex word boundaries
    for kw in LATIN_KEYWORDS:
        matches = len(re.findall(rf"\b{re.escape(kw)}\b", text_lower))
        total_hits += min(2, matches)

    # Indic keywords
    if lang == "te":
        for kw in TELUGU_KEYWORDS:
            matches = text_lower.count(kw.lower())
            total_hits += min(2, matches)
    elif lang == "ta":
        for kw in TAMIL_KEYWORDS:
            matches = len(re.findall(rf"\b{re.escape(kw)}\b", text_lower))
            total_hits += min(2, matches)

    return total_hits


class RetentionAnalyzer:
    def __init__(self, gemini_api_key: Optional[str] = None, cache_dir: Optional[str] = None):
        self.api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        self.cache_dir = cache_dir or os.path.abspath("app/uploads")
        os.makedirs(self.cache_dir, exist_ok=True)

    def analyze_and_find_clips(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str = "",
        video_description: str = "",
        video_id: str = "",
        target_max_duration: float = 38.0,
        caption_mode: str = "native"
    ) -> List[Dict[str, Any]]:
        max_dur = min(40.0, max(25.0, target_max_duration))

        # Check Cache
        cached_clips = self._read_cache(video_id, video_duration, video_title, transcript_segments, max_dur)
        if cached_clips is not None:
            return cached_clips

        clips: List[Dict[str, Any]] = []

        if self.api_key and transcript_segments:
            try:
                ai_clips = self._analyze_with_gemini(
                    video_duration=video_duration,
                    transcript_segments=transcript_segments,
                    video_title=video_title,
                    video_description=video_description,
                    max_duration=max_dur,
                    caption_mode=caption_mode
                )
                if ai_clips:
                    clips = ai_clips
            except Exception as e:
                print(f"Gemini analysis fallback to heuristic: {e}")

        if not clips:
            clips = self._heuristic_analysis(
                video_duration=video_duration,
                transcript_segments=transcript_segments,
                video_title=video_title,
                max_duration=max_dur,
                caption_mode=caption_mode
            )

        # Write Cache
        self._write_cache(video_id, video_duration, video_title, transcript_segments, max_dur, clips)
        return clips

    def _get_cache_path(
        self,
        video_id: str,
        video_duration: float,
        video_title: str,
        transcript_segments: List[Dict[str, Any]],
        max_duration: float
    ) -> str:
        sample_subs = "".join([s.get("text", "") for s in transcript_segments[:100]])
        hash_seed = f"{video_id}_{video_duration}_{video_title}_{len(transcript_segments)}_{sample_subs}_{max_duration}"
        content_hash = hashlib.sha256(hash_seed.encode("utf-8")).hexdigest()[:12]
        sanitized_id = re.sub(r"[^a-zA-Z0-9_-]", "_", video_id) if video_id else "clip"
        return os.path.join(self.cache_dir, f"analysis_{sanitized_id}_{content_hash}.json")

    def _read_cache(
        self,
        video_id: str,
        video_duration: float,
        video_title: str,
        transcript_segments: List[Dict[str, Any]],
        max_duration: float
    ) -> Optional[List[Dict[str, Any]]]:
        try:
            cache_path = self._get_cache_path(video_id, video_duration, video_title, transcript_segments, max_duration)
            if os.path.exists(cache_path):
                with open(cache_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        lang = self._detect_dominant_lang(transcript_segments, video_title)
                        for idx, clip in enumerate(data):
                            banner = clip.get("top_banner_text", "")
                            if not banner or "వైరల్ ఇన్‌సైట్" in banner or "వైరల్ ఇన్సైట్" in banner or "VIRAL INSIGHT" in banner:
                                subs = clip.get("subtitles", [])
                                clip_text = " ".join([s.get("text", "") for s in subs])
                                hook_data = generate_onscreen_hook_text(video_title, text_content=clip_text, lang=lang, clip_index=idx)
                                clip["top_banner_text"] = hook_data["top_hook"]
                                clip["badge_text"] = hook_data["badge_text"]
                                clip["title"] = f"Clip #{idx + 1}: {hook_data['top_hook']}"
                            if not clip.get("style_preset"):
                                subs = clip.get("subtitles", [])
                                clip_text = " ".join([s.get("text", "") for s in subs])
                                hook_data = generate_onscreen_hook_text(video_title, text_content=clip_text, lang=lang, clip_index=idx)
                                clip["style_preset"] = hook_data.get("style_preset", "inspire_gold")
                        return data
        except Exception as e:
            print(f"Cache read error: {e}")
        return None

    def _write_cache(
        self,
        video_id: str,
        video_duration: float,
        video_title: str,
        transcript_segments: List[Dict[str, Any]],
        max_duration: float,
        clips: List[Dict[str, Any]]
    ):
        try:
            cache_path = self._get_cache_path(video_id, video_duration, video_title, transcript_segments, max_duration)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(clips, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Cache write error: {e}")

    def _detect_dominant_lang(self, transcript_segments: List[Dict[str, Any]], title: str = "") -> str:
        sample_text = title + " " + " ".join([s.get("text", "") for s in transcript_segments[:50]])
        script = detect_script(sample_text)
        if script == "telugu":
            return "te"
        elif script == "tamil":
            return "ta"
        elif script == "latin":
            return "en"
        return "te"

    def _heuristic_analysis(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str,
        max_duration: float,
        caption_mode: str = "native"
    ) -> List[Dict[str, Any]]:
        lang = self._detect_dominant_lang(transcript_segments, video_title)
        hook_starters = HOOK_STARTERS_MAP.get(lang, HOOK_STARTERS_MAP["te"])
        clips: List[Dict[str, Any]] = []

        if video_duration <= max_duration:
            rebased, s_start, s_end = slice_and_rebase(
                transcript_segments, 0.0, video_duration, max_duration=max_duration, video_duration=video_duration
            )
            clip_subs = optimize_subtitle_segments_for_shorts(rebased, caption_mode=caption_mode, lang=lang)
            full_text = " ".join([s.get("text", "") for s in transcript_segments])
            hook_data = generate_onscreen_hook_text(video_title, text_content=full_text, lang=lang, clip_index=0)
            kw_hits = count_keyword_hits(full_text, lang=lang)
            has_q = "?" in full_text
            has_num = bool(re.search(r"\d+", full_text))

            fired_signals = []
            hook_score = 45.0
            if has_q:
                hook_score += 20.0
                fired_signals.append("Curiosity question in speech")
            if any(starter in full_text.lower() for starter in hook_starters):
                hook_score += 25.0
                fired_signals.append("Direct hook starter phrase")
            if has_num:
                fired_signals.append("Specific numbers and data")
            if kw_hits > 0:
                fired_signals.append(f"High-interest topic keywords ({kw_hits} matches)")

            hook_reason = "; ".join(fired_signals) + "." if fired_signals else "Direct continuous highlight under 40 seconds."

            words = full_text.split()
            word_count = len(words)
            density = (kw_hits / max(10, word_count)) * 100.0 if word_count else 0.0
            info_score = min(100.0, max(0.0, 45.0 + (density * 8.0) + (10.0 if has_num else 0.0)))
            retention_score = min(100.0, max(0.0, 50.0 + ((word_count / max(1.0, video_duration)) * 8.0)))
            virality = round((0.35 * hook_score) + (0.40 * info_score) + (0.25 * retention_score))
            virality = min(100, max(0, virality))

            return [{
                "id": "clip_01",
                "title": f"Highlight: {video_title[:35]}..." if video_title else "Full Video Highlight",
                "start": 0.0,
                "end": round(video_duration, 2),
                "duration": round(video_duration, 2),
                "virality_score": virality,
                "retention_score": round(retention_score),
                "info_density_score": round(info_score),
                "hook_strength": round(min(100.0, hook_score)),
                "hook_reason": hook_reason,
                "value_takeaway": "Complete informative breakdown under 40 seconds.",
                "top_banner_text": hook_data["top_hook"],
                "badge_text": hook_data["badge_text"],
                "callout_text": hook_data["callout_text"],
                "subtitles": clip_subs,
                "source": "heuristic"
            }]

        window_duration = min(max_duration, max(30.0, 34.0))
        step = max(5.0, window_duration * 0.3)
        candidates = []
        cur_start = 0.0

        while cur_start + 15.0 <= video_duration:
            cur_end = min(video_duration, cur_start + window_duration)
            cur_dur = cur_end - cur_start
            if cur_dur < 15.0:
                break

            window_subs = [
                s for s in transcript_segments
                if (float(s.get("start", 0)) >= cur_start and float(s.get("start", 0)) < cur_end)
            ]
            window_text = " ".join([s.get("text", "") for s in window_subs]).lower()

            hook_subs = [s for s in window_subs if float(s.get("start", 0)) <= cur_start + 6.0]
            hook_text = " ".join([s.get("text", "") for s in hook_subs]).lower()

            fired_signals = []
            hook_score = 40.0
            matched_starter = None
            for starter in hook_starters:
                if starter in hook_text:
                    hook_score += 25.0
                    matched_starter = starter
                    fired_signals.append(f"Hook opener ('{starter}')")
                    break
            if "?" in hook_text:
                hook_score += 20.0
                fired_signals.append("Curiosity question in opening")

            words = window_text.split()
            word_count = len(words)
            kw_hits = count_keyword_hits(window_text, lang=lang)
            if kw_hits > 0:
                fired_signals.append(f"{kw_hits} high-retention keyword matches")

            has_numbers = bool(re.search(r"\d+", window_text))
            if has_numbers:
                fired_signals.append("Specific concrete numbers/stats")

            density = (kw_hits / max(10, word_count)) * 100.0 if word_count else 0.0
            info_score = min(100.0, max(0.0, 45.0 + (density * 8.0) + (10.0 if has_numbers else 0.0)))
            pace = (word_count / max(1.0, cur_dur))
            if pace > 2.5:
                fired_signals.append("Rapid information pacing")
            retention_score = min(100.0, max(0.0, 45.0 + (pace * 8.0)))

            virality = round((0.35 * hook_score) + (0.40 * info_score) + (0.25 * retention_score))
            virality = min(100, max(0, virality))

            hook_reason = "; ".join(fired_signals) + "." if fired_signals else "Engaging continuous narrative segment."

            candidates.append({
                "start": round(cur_start, 2),
                "end": round(cur_end, 2),
                "duration": round(cur_dur, 2),
                "hook_score": round(min(100.0, hook_score)),
                "info_score": round(info_score),
                "retention_score": round(retention_score),
                "virality": virality,
                "hook_reason": hook_reason,
                "window_subs": window_subs,
                "sample_text": window_text[:120]
            })

            cur_start += step

        candidates.sort(key=lambda x: x["virality"], reverse=True)

        selected = []
        for cand in candidates:
            overlaps = False
            for s in selected:
                if not (cand["end"] <= s["start"] or cand["start"] >= s["end"]):
                    overlap_duration = min(cand["end"], s["end"]) - max(cand["start"], s["start"])
                    if overlap_duration > 10.0:
                        overlaps = True
                        break
            if not overlaps:
                selected.append(cand)
            if len(selected) >= 5:
                break

        if not selected and candidates:
            selected.append(candidates[0])
        elif not selected:
            selected.append({
                "start": 0.0,
                "end": min(video_duration, max_duration),
                "duration": min(video_duration, max_duration),
                "hook_score": None,
                "info_score": None,
                "retention_score": None,
                "virality": None,
                "hook_reason": "Continuous video segment.",
                "window_subs": transcript_segments
            })

        for idx, item in enumerate(selected):
            raw_subs, c_start, c_end = slice_and_rebase(
                transcript_segments, item["start"], item["end"], max_duration=max_duration, video_duration=video_duration
            )
            optimized_subs = optimize_subtitle_segments_for_shorts(raw_subs, caption_mode=caption_mode, lang=lang)
            clip_text = " ".join([s.get("text", "") for s in raw_subs])
            hook_data = generate_onscreen_hook_text(video_title, text_content=clip_text, lang=lang, clip_index=idx)

            actual_dur = round(c_end - c_start, 2)
            clips.append({
                "id": f"clip_{idx + 1:02d}",
                "title": f"Clip #{idx + 1}: {hook_data['top_hook']}",
                "start": c_start,
                "end": c_end,
                "duration": actual_dur,
                "virality_score": item["virality"],
                "retention_score": item["retention_score"],
                "info_density_score": item["info_score"],
                "hook_strength": item["hook_score"],
                "hook_reason": item.get("hook_reason", "High retention opening statement."),
                "value_takeaway": "Concentrated insight portion optimized for 30-40s retention.",
                "top_banner_text": hook_data["top_hook"],
                "badge_text": hook_data["badge_text"],
                "callout_text": hook_data["callout_text"],
                "style_preset": hook_data.get("style_preset", "inspire_gold"),
                "subtitles": optimized_subs,
                "source": "heuristic"
            })

        return clips

    def _analyze_with_gemini(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str,
        video_description: str,
        max_duration: float,
        caption_mode: str = "native"
    ) -> List[Dict[str, Any]]:
        from google import genai
        from google.genai import types

        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        max_gemini_calls = int(os.getenv("MAX_GEMINI_CALLS", "12"))
        client = genai.Client(api_key=self.api_key)

        lang = self._detect_dominant_lang(transcript_segments, video_title)

        # Format full transcript lines
        formatted_lines = [
            f"[{s.get('start', 0):.1f}s - {s.get('end', 0):.1f}s]: {s.get('text', '')}"
            for s in transcript_segments
        ]
        full_transcript_str = "\n".join(formatted_lines)

        # B3 Windowing: If total text > 120,000 chars, split into ~8 min (480s) windows with 30s overlap
        windows: List[Tuple[float, float, str]] = []
        if len(full_transcript_str) > 120000:
            window_len = 480.0
            overlap = 30.0
            w_start = 0.0
            while w_start < video_duration and len(windows) < max_gemini_calls:
                w_end = min(video_duration, w_start + window_len)
                w_lines = [
                    f"[{s.get('start', 0):.1f}s - {s.get('end', 0):.1f}s]: {s.get('text', '')}"
                    for s in transcript_segments
                    if float(s.get("start", 0)) >= w_start and float(s.get("start", 0)) < w_end
                ]
                if w_lines:
                    windows.append((w_start, w_end, "\n".join(w_lines)))
                w_start += (window_len - overlap)
        else:
            windows.append((0.0, video_duration, full_transcript_str))

        raw_items: List[Dict[str, Any]] = []

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=list[GeminiClipItem],
            temperature=0.3
        )

        for w_start, w_end, w_transcript in windows:
            prompt = f"""
Act as an elite YouTube Shorts Producer for the channel @inspirewithsai (Inspiring, motivational, mindset, life wisdom, success lessons, personal growth).
Analyze this video transcript segment ({w_start:.0f}s to {w_end:.0f}s) and identify the TOP 2-4 self-contained inspiring viral moments strictly 30.0 to {max_duration:.0f} seconds long.
VIDEO TITLE: {video_title}
DESCRIPTION: {video_description}

TRANSCRIPT:
{w_transcript}

Rules:
1. Clip duration (end_time - start_time) MUST be strictly between 25.0 and {max_duration:.1f} seconds.
2. Select inspiring moments with strong curiosity hooks, clear narrative arc, life lessons, and satisfying emotional or intellectual payoff.
3. Top banner hook text must be unique, impactful, and directly relatable to the transcript of that clip. NEVER output generic phrases like "వైరల్ ఇన్‌సైట్".
4. Choose an appropriate style_preset (inspire_gold, crimson_energy, emerald_growth, royal_purple, neon_cyan).
5. Accurate verbatim start_time and end_time matching the transcript.
6. Output structured JSON adhering to the provided schema. Do not generate subtitles; timestamps will be sliced locally.
"""
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config
                )
                if response.text:
                    parsed = json.loads(response.text)
                    if isinstance(parsed, list):
                        raw_items.extend(parsed)
            except Exception as e:
                print(f"Gemini call failed for window {w_start}-{w_end}: {e}")

        if not raw_items:
            return []

        # Deduplicate & filter candidate clips
        valid_candidates = []
        for item in raw_items:
            try:
                start = float(item.get("start_time", 0.0))
                end = float(item.get("end_time", start + 34.0))
            except (ValueError, TypeError):
                continue

            # Discard clips shorter than 15s or invalid
            if (end - start) < 15.0 or start >= end:
                continue

            # Clamp to video bounds
            start = max(0.0, min(start, video_duration))
            end = max(start + 15.0, min(end, video_duration))

            v_score = item.get("virality_score")
            v_score = int(v_score) if v_score is not None else 85

            valid_candidates.append({
                "item": item,
                "start": start,
                "end": end,
                "virality": v_score
            })

        valid_candidates.sort(key=lambda x: x["virality"], reverse=True)

        selected_candidates = []
        for cand in valid_candidates:
            overlaps = False
            for s in selected_candidates:
                if not (cand["end"] <= s["start"] or cand["start"] >= s["end"]):
                    overlap_dur = min(cand["end"], s["end"]) - max(cand["start"], s["start"])
                    if overlap_dur > 10.0:
                        overlaps = True
                        break
            if not overlaps:
                selected_candidates.append(cand)
            if len(selected_candidates) >= 5:
                break

        formatted_clips: List[Dict[str, Any]] = []
        for idx, cand in enumerate(selected_candidates):
            item = cand["item"]
            raw_subs, snapped_s, snapped_e = slice_and_rebase(
                transcript_segments,
                cand["start"],
                cand["end"],
                max_duration=max_duration,
                video_duration=video_duration
            )

            # Re-verify clip duration after snapping
            clip_dur = round(snapped_e - snapped_s, 2)
            if clip_dur < 15.0:
                continue

            optimized_subs = optimize_subtitle_segments_for_shorts(raw_subs, caption_mode=caption_mode, lang=lang)
            clip_text = " ".join([s.get("text", "") for s in raw_subs])
            hook_fallback = generate_onscreen_hook_text(video_title, text_content=clip_text, lang=lang, clip_index=idx)

            top_banner = item.get("top_banner_text") or ""
            if not top_banner or "వైరల్ ఇన్‌సైట్" in top_banner or "వైరల్ ఇన్సైట్" in top_banner or "VIRAL INSIGHT" in top_banner:
                top_banner = hook_fallback["top_hook"]

            badge_text = item.get("badge_text") or ""
            if not badge_text:
                badge_text = hook_fallback["badge_text"]

            callout_text = item.get("callout_text") or ""
            if not callout_text:
                callout_text = hook_fallback["callout_text"]

            formatted_clips.append({
                "id": f"clip_{idx + 1:02d}",
                "title": item.get("title") or f"Clip #{idx + 1}: {top_banner}",
                "start": snapped_s,
                "end": snapped_e,
                "duration": clip_dur,
                "virality_score": int(item["virality_score"]) if item.get("virality_score") is not None else None,
                "retention_score": int(item["retention_score"]) if item.get("retention_score") is not None else None,
                "info_density_score": int(item["info_density_score"]) if item.get("info_density_score") is not None else None,
                "hook_strength": int(item["hook_strength"]) if item.get("hook_strength") is not None else None,
                "hook_reason": item.get("hook_reason") or "Strong hook opening with immediate revelation.",
                "value_takeaway": item.get("value_takeaway") or "High-density informative portion.",
                "top_banner_text": top_banner,
                "badge_text": badge_text,
                "callout_text": callout_text,
                "style_preset": item.get("style_preset") or hook_fallback.get("style_preset", "inspire_gold"),
                "subtitles": optimized_subs,
                "source": "gemini"
            })

        return formatted_clips
