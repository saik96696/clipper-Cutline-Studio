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


PROMPT_FILE_PATH = os.path.abspath(
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts", "clip_selector_system_prompt.md")
)


def load_prompt_templates() -> Tuple[str, str]:
    """Load system instruction and user message template from app/prompts/clip_selector_system_prompt.md."""
    default_sys = (
        "You are a senior Shorts editor and retention analyst for inspirational, self-improvement and storytelling content. "
        "Select self-contained 30-40s clips using start_segment_id and end_segment_id."
    )
    default_user = (
        "VIDEO TITLE: {{VIDEO_TITLE}}\n"
        "CHANNEL: {{CHANNEL_NAME}}\n"
        "TRANSCRIPT LANGUAGE: {{TRANSCRIPT_LANGUAGE}}\n"
        "COPY LANGUAGE: {{COPY_LANGUAGE}}\n\n"
        "TRANSCRIPT:\n{{TRANSCRIPT}}"
    )
    if not os.path.exists(PROMPT_FILE_PATH):
        return default_sys, default_user

    try:
        with open(PROMPT_FILE_PATH, "r", encoding="utf-8") as f:
            content = f.read()

        sys_match = re.search(
            r"## SYSTEM INSTRUCTION[^\n]*\n(.*?)\n## END OF SYSTEM INSTRUCTION",
            content,
            re.DOTALL
        )
        sys_inst = sys_match.group(1).strip() if sys_match else default_sys

        user_match = re.search(
            r"## USER MESSAGE TEMPLATE.*?```\s*\n(.*?)\n```",
            content,
            re.DOTALL
        )
        user_tpl = user_match.group(1).strip() if user_match else default_user
        return sys_inst, user_tpl
    except Exception as e:
        print(f"[RetentionAnalyzer] Failed to load prompt template: {e}")
        return default_sys, default_user


class OnScreenTextItem(BaseModel):
    segment_id: int
    text: str


class BRollItem(BaseModel):
    segment_id: int
    idea: str


class EditNoteItem(BaseModel):
    segment_id: int
    note: str


class ContentRisk(BaseModel):
    level: str = Field(description="low, medium, or high")
    reason: str = ""


class ClipScores(BaseModel):
    hook_strength: int = Field(ge=0, le=20)
    story_arc: int = Field(ge=0, le=25)
    standalone_clarity: int = Field(ge=0, le=15)
    relatability: int = Field(ge=0, le=15)
    share_comment_potential: int = Field(ge=0, le=10)
    replay_value: int = Field(ge=0, le=10)
    title_thumbnail_potential: int = Field(ge=0, le=5)


class GeminiSelectedClip(BaseModel):
    clip_id: Optional[str] = Field(default=None)
    rank: Optional[int] = Field(default=None)
    start_segment_id: int = Field(description="First segment ID of the clip")
    end_segment_id: int = Field(description="Last segment ID of the clip")
    start_time_seconds: Optional[float] = Field(default=None)
    end_time_seconds: Optional[float] = Field(default=None)
    duration_seconds: Optional[float] = Field(default=None)
    asr_risk: bool = Field(default=False)
    scores: ClipScores
    total_score: int = Field(ge=0, le=100)
    hook_text: str = Field(description="Punchy hook headline (<=10 words) with emoji")
    on_screen_text: List[OnScreenTextItem] = Field(default_factory=list)
    emphasis_words: List[str] = Field(default_factory=list)
    thumbnail_text: str = Field(default="")
    title_options: List[str] = Field(default_factory=list)
    description: str = Field(default="")
    hashtags: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    pinned_comment: str = Field(default="")
    target_audience: str = Field(default="")
    share_reason: str = Field(default="")
    replay_line_segment_id: Optional[int] = Field(default=None)
    broll: List[BRollItem] = Field(default_factory=list)
    music_mood: str = Field(default="")
    edit_notes: List[EditNoteItem] = Field(default_factory=list)
    verify_before_publishing: bool = Field(default=False)
    verify_reason: str = Field(default="")
    content_risk: Optional[ContentRisk] = Field(default=None)
    style_preset: Optional[str] = Field(default="inspire_gold", description="Visual preset: inspire_gold, crimson_energy, emerald_growth, royal_purple, neon_cyan")


class GeminiClipSelectorResponse(BaseModel):
    video_title: Optional[str] = Field(default=None)
    channel_name: Optional[str] = Field(default=None)
    transcript_language: Optional[str] = Field(default=None)
    copy_language: Optional[str] = Field(default=None)
    best_clip_to_upload_first: Optional[str] = Field(default=None)
    upload_order: List[str] = Field(default_factory=list)
    coverage_note: Optional[str] = Field(default=None)
    clips: List[GeminiSelectedClip] = Field(default_factory=list)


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
        caption_mode: str = "native",
        channel_name: str = ""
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
                    caption_mode=caption_mode,
                    channel_name=channel_name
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
        engine_tag = "heuristic"
        if self.api_key:
            prompt_mtime = str(int(os.path.getmtime(PROMPT_FILE_PATH))) if os.path.exists(PROMPT_FILE_PATH) else "0"
            model_tag = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            engine_tag = f"gemini_{model_tag}_{prompt_mtime}"
        sample_subs = "".join([s.get("text", "") for s in transcript_segments[:100]])
        hash_seed = f"{engine_tag}_{video_id}_{video_duration}_{video_title}_{len(transcript_segments)}_{sample_subs}_{max_duration}"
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
                        if self.api_key and all(c.get("source") == "heuristic" for c in data):
                            return None
                        if any(float(c.get("duration") or 0.0) > 58.0 for c in data):
                            return None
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
            if self.api_key and clip_text.strip():
                ai_hook = self.generate_hook_with_gemini(clip_text, video_title=video_title, lang=lang)
                if ai_hook:
                    hook_data["top_hook"] = ai_hook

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

    def generate_hook_with_gemini(
        self,
        clip_text: str,
        video_title: str = "",
        lang: str = "te"
    ) -> Optional[str]:
        """Generate a 100% transcript-relevant 4-8 word hook headline using Gemini."""
        if not self.api_key or not clip_text or not clip_text.strip():
            return None
        try:
            from google import genai
            from google.genai import types

            model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            client = genai.Client(api_key=self.api_key)
            lang_label = {"te": "Telugu", "ta": "Tamil", "en": "English"}.get(lang, "Telugu")
            prompt = (
                f"Write ONE punchy, emotionally engaging YouTube Shorts top hook headline (4 to 8 words max, plus 1 relevant emoji at the end) "
                f"in {lang_label} language.\n"
                f"CRITICAL: It MUST be 100% specific to what the speaker is talking about in this exact clip transcript below. "
                f"Never use generic phrases like 'లైఫ్ లెసన్', '99% మందికి తెలియని నిజం', or 'వైరల్ ఇన్‌సైట్'.\n"
                f"Return ONLY the headline text, nothing else.\n\n"
                f"VIDEO TITLE: {video_title}\n"
                f"CLIP TRANSCRIPT:\n{clip_text[:2000]}"
            )
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.3)
            )
            hook = (resp.text or "").strip().strip('"').strip("'")
            if hook and len(hook) <= 90:
                return hook
        except Exception as e:
            print(f"[RetentionAnalyzer] generate_hook_with_gemini error: {e}")
        return None

    def translate_subtitles_to_telugu_with_gemini(
        self,
        subtitles: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Translate English/Tanglish subtitle lines into natural concise Telugu script."""
        if not self.api_key or not subtitles:
            return subtitles
        try:
            from google import genai
            from google.genai import types

            model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            client = genai.Client(api_key=self.api_key)

            lines = [str(s.get("text", "")).strip() for s in subtitles]
            numbered = "\n".join([f"{i}: {t}" for i, t in enumerate(lines)])
            prompt = (
                "Translate each numbered subtitle line below into natural, conversational Telugu script "
                "(short and crisp for mobile Shorts captions). Preserve the exact count and order of lines.\n"
                "Return a JSON array of strings with the exact same length as the input.\n\n"
                f"{numbered}"
            )
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=list[str],
                    temperature=0.2
                )
            )
            translated = json.loads(resp.text or "[]")
            if isinstance(translated, list) and len(translated) == len(subtitles):
                out = []
                for s, t_txt in zip(subtitles, translated):
                    ns = dict(s)
                    clean_t = str(t_txt or "").strip() or s.get("text", "")
                    ns["text"] = clean_t
                    ns["words"] = clean_t.split()
                    out.append(ns)
                return out
        except Exception as e:
            print(f"[RetentionAnalyzer] translate_subtitles_to_telugu_with_gemini error: {e}")
        return subtitles

    def transcribe_clip_audio_with_gemini(
        self,
        audio_path: str,
        clip_duration: float
    ) -> List[Dict[str, Any]]:
        """Transcribe clip audio directly via Gemini multimodal for accurate Telugu + English voice-synced captions."""
        if not self.api_key or not audio_path or not os.path.exists(audio_path):
            return []
        try:
            from google import genai
            from google.genai import types
            from pydantic import BaseModel

            class _AudioSeg(BaseModel):
                start: float
                end: float
                text: str

            with open(audio_path, "rb") as af:
                audio_bytes = af.read()
            if not audio_bytes:
                return []

            ext = os.path.splitext(audio_path)[1].lower()
            mime = "audio/wav" if ext == ".wav" else "audio/mp3"
            model_name = os.getenv("GEMINI_AUDIO_MODEL") or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            client = genai.Client(api_key=self.api_key)

            prompt = (
                f"Listen carefully to this {clip_duration:.1f}-second audio clip and transcribe EVERY spoken phrase "
                f"with accurate start and end timestamps in seconds (from 0.0 to {clip_duration:.2f}).\n"
                "CRITICAL LANGUAGE RULES:\n"
                "- Write Telugu speech in native Telugu script (తెలుగు).\n"
                "- Write English speech in English.\n"
                "- For mixed Telugu + English (code-switching), keep Telugu words in Telugu script and English words in English.\n"
                "- Do NOT translate Telugu to English or English to Telugu.\n"
                "- Keep each segment short (2 to 6 words) so captions sync tightly with the speaker's voice.\n"
                "Return a JSON array of objects with start, end, and text."
            )

            resp = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=list[_AudioSeg],
                    temperature=0.1,
                ),
            )
            raw_list = json.loads(resp.text or "[]")
            out: List[Dict[str, Any]] = []
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                txt = str(item.get("text", "")).strip()
                if not txt:
                    continue
                s = max(0.0, min(clip_duration, float(item.get("start", 0.0))))
                e = max(s + 0.2, min(clip_duration, float(item.get("end", s + 1.0))))
                out.append({
                    "start": round(s, 2),
                    "end": round(e, 2),
                    "duration": round(e - s, 2),
                    "text": txt,
                    "words": txt.split(),
                })
            out.sort(key=lambda x: x["start"])
            return out
        except Exception as e:
            print(f"[RetentionAnalyzer] transcribe_clip_audio_with_gemini error: {e}")
            return []

    def _analyze_with_gemini(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str,
        video_description: str,
        max_duration: float,
        caption_mode: str = "native",
        channel_name: str = ""
    ) -> List[Dict[str, Any]]:
        from google import genai
        from google.genai import types

        model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        max_gemini_calls = int(os.getenv("MAX_GEMINI_CALLS", "12"))
        client = genai.Client(api_key=self.api_key)

        lang = self._detect_dominant_lang(transcript_segments, video_title)
        lang_label = {"te": "Telugu", "ta": "Tamil", "en": "English"}.get(lang, "Telugu")
        copy_lang = lang_label

        min_sec = 25 if max_duration < 35 else 30
        max_sec = int(round(max_duration))
        ideal_min = min(31, max_sec - 4)
        ideal_max = min(36, max_sec)

        sys_tpl, user_tpl = load_prompt_templates()

        def fill_vars(tpl: str, extra: Optional[Dict[str, str]] = None) -> str:
            replacements = {
                "{{MIN_SECONDS}}": str(min_sec),
                "{{MAX_SECONDS}}": str(max_sec),
                "{{IDEAL_MIN}}": str(ideal_min),
                "{{IDEAL_MAX}}": str(ideal_max),
                "{{MIN_CLIPS}}": "5",
                "{{MAX_CLIPS}}": "8",
                "{{COPY_LANGUAGE}}": copy_lang,
                "{{VIDEO_TITLE}}": video_title or "Untitled Video",
                "{{CHANNEL_NAME}}": channel_name or "Unknown",
                "{{TRANSCRIPT_LANGUAGE}}": lang_label,
            }
            if extra:
                replacements.update(extra)
            out = tpl
            for k, v in replacements.items():
                out = out.replace(k, v)
            return out

        system_instruction = fill_vars(sys_tpl)

        # Build segment ID map: [#ID | start-end] text
        seg_map: Dict[int, Dict[str, Any]] = {}
        formatted_lines: List[str] = []
        for idx, s in enumerate(transcript_segments, start=1):
            seg_map[idx] = s
            st = float(s.get("start", 0.0))
            en = float(s.get("end", st + 1.0))
            tx = str(s.get("text", "")).strip()
            formatted_lines.append(f"[#{idx} | {st:.2f}-{en:.2f}] {tx}")

        full_transcript_str = "\n".join(formatted_lines)

        # Windowing: If total text > 120,000 chars, split into ~12 min (720s) windows with 45s overlap
        windows: List[Tuple[float, float, str]] = []
        if len(full_transcript_str) > 120000:
            window_len = 720.0
            overlap = 45.0
            w_start = 0.0
            while w_start < video_duration and len(windows) < max_gemini_calls:
                w_end = min(video_duration, w_start + window_len)
                w_lines = [
                    formatted_lines[idx - 1]
                    for idx, s in seg_map.items()
                    if float(s.get("start", 0)) >= w_start and float(s.get("start", 0)) < w_end
                ]
                if w_lines:
                    windows.append((w_start, w_end, "\n".join(w_lines)))
                w_start += (window_len - overlap)
        else:
            windows.append((0.0, video_duration, full_transcript_str))

        raw_items: List[Dict[str, Any]] = []

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=GeminiClipSelectorResponse,
            temperature=0.3
        )

        for w_start, w_end, w_transcript in windows:
            user_prompt = fill_vars(user_tpl, {"{{TRANSCRIPT}}": w_transcript})
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=config
                )
                if response.text:
                    parsed = json.loads(response.text)
                    if isinstance(parsed, dict) and isinstance(parsed.get("clips"), list):
                        raw_items.extend(parsed["clips"])
                    elif isinstance(parsed, list):
                        raw_items.extend(parsed)
            except Exception as e:
                print(f"Gemini call failed for window {w_start}-{w_end}: {e}")

        if not raw_items:
            return []

        return self.format_gemini_items(
            raw_items=raw_items,
            transcript_segments=transcript_segments,
            seg_map=seg_map,
            video_duration=video_duration,
            video_title=video_title,
            channel_name=channel_name,
            max_duration=max_duration,
            caption_mode=caption_mode,
            lang=lang
        )

    def format_gemini_items(
        self,
        raw_items: List[Dict[str, Any]],
        transcript_segments: List[Dict[str, Any]],
        seg_map: Optional[Dict[int, Dict[str, Any]]] = None,
        video_duration: float = 0.0,
        video_title: str = "",
        channel_name: str = "",
        max_duration: float = 40.0,
        caption_mode: str = "native",
        lang: str = "te"
    ) -> List[Dict[str, Any]]:
        if seg_map is None:
            seg_map = {idx: s for idx, s in enumerate(transcript_segments, start=1)}

        valid_candidates = []
        max_seg_id = len(transcript_segments)
        for item in raw_items:
            try:
                if item.get("start_time_seconds") is not None and item.get("end_time_seconds") is not None:
                    start = float(item["start_time_seconds"])
                    end = float(item["end_time_seconds"])
                else:
                    s_id = int(item.get("start_segment_id", 0))
                    e_id = int(item.get("end_segment_id", 0))
                    if s_id >= 1 and e_id >= s_id and s_id <= max_seg_id and max_seg_id > 0:
                        e_id = min(e_id, max_seg_id)
                        start = float(seg_map[s_id].get("start", 0.0))
                        end = float(seg_map[e_id].get("end", start + 34.0))
                    else:
                        start = float(item.get("start_time", 0.0))
                        end = float(item.get("end_time", start + 34.0))
            except (ValueError, TypeError):
                continue

            if (end - start) < 15.0 or start >= end:
                continue

            if video_duration > 0:
                start = max(0.0, min(start, video_duration))
                end = max(start + 15.0, min(end, video_duration))

            scores_obj = item.get("scores") if isinstance(item.get("scores"), dict) else item
            hook_s = int(scores_obj.get("hook_strength") or 14)
            arc_s = int(scores_obj.get("story_arc") or 18)
            clar_s = int(scores_obj.get("standalone_clarity") or 11)
            rel_s = int(scores_obj.get("relatability") or 11)
            share_s = int(scores_obj.get("share_comment_potential") or 7)
            rep_s = int(scores_obj.get("replay_value") or 7)
            thumb_s = int(scores_obj.get("title_thumbnail_potential") or 4)
            if item.get("total_score") is not None:
                total_score = min(100, max(0, int(item["total_score"])))
            else:
                total_score = min(100, max(0, hook_s + arc_s + clar_s + rel_s + share_s + rep_s + thumb_s))
                if item.get("asr_risk"):
                    total_score = max(0, total_score - 10)

            rank_val = int(item.get("rank") or 999)
            valid_candidates.append({
                "item": item,
                "start": start,
                "end": end,
                "virality": total_score,
                "rank": rank_val,
                "hook_pct": min(100, round((hook_s / 20.0) * 100)),
                "retention_pct": min(100, round(((arc_s + rep_s) / 35.0) * 100)),
                "info_pct": min(100, round(((clar_s + rel_s) / 30.0) * 100)),
            })

        valid_candidates.sort(key=lambda x: (x["rank"], -x["virality"]))

        selected_candidates = []
        for cand in valid_candidates:
            overlaps = False
            for s in selected_candidates:
                if not (cand["end"] <= s["start"] or cand["start"] >= s["end"]):
                    overlap_dur = min(cand["end"], s["end"]) - max(cand["start"], s["start"])
                    if overlap_dur > 5.0:
                        overlaps = True
                        break
            if not overlaps:
                selected_candidates.append(cand)
            if len(selected_candidates) >= 8:
                break

        formatted_clips: List[Dict[str, Any]] = []
        for idx, cand in enumerate(selected_candidates):
            item = cand["item"]
            if transcript_segments:
                raw_subs, snapped_s, snapped_e = slice_and_rebase(
                    transcript_segments,
                    cand["start"],
                    cand["end"],
                    max_duration=max_duration,
                    video_duration=video_duration or None
                )
            else:
                raw_subs = []
                snapped_s = round(cand["start"], 2)
                snapped_e = round(min(cand["end"], cand["start"] + max_duration), 2)

            if (snapped_e - snapped_s) > 58.0:
                snapped_e = round(snapped_s + min(40.0, max_duration), 2)
                raw_subs = [s for s in raw_subs if float(s.get("start", 0.0)) < (snapped_e - snapped_s)]

            clip_dur = round(snapped_e - snapped_s, 2)
            if clip_dur < 15.0:
                continue

            if not raw_subs and item.get("transcript_excerpt"):
                raw_subs = [{
                    "start": 0.0,
                    "end": clip_dur,
                    "text": item["transcript_excerpt"]
                }]

            optimized_subs = optimize_subtitle_segments_for_shorts(raw_subs, caption_mode=caption_mode, lang=lang)
            clip_text = " ".join([s.get("text", "") for s in raw_subs])
            hook_fallback = generate_onscreen_hook_text(video_title, text_content=clip_text, lang=lang, clip_index=idx)

            top_banner = (item.get("hook_text") or item.get("top_banner_text") or "").strip()
            if not top_banner or "వైరల్ ఇన్‌సైట్" in top_banner or "VIRAL INSIGHT" in top_banner:
                top_banner = hook_fallback["top_hook"]

            titles = item.get("title_options") or []
            clip_title = titles[0] if titles else (item.get("title") or f"Clip #{idx + 1}: {top_banner}")
            badge_text = f"source: @{channel_name}" if channel_name and channel_name != "Unknown" else hook_fallback["badge_text"]

            # Map on_screen_text segment IDs to clip-relative start/end timestamps
            ost_list = []
            raw_ost = item.get("on_screen_text") or []
            for o_idx, ost in enumerate(raw_ost):
                if not isinstance(ost, dict) or not ost.get("text"):
                    continue
                seg_id = ost.get("segment_id")
                if seg_id and seg_id in seg_map:
                    o_s = max(0.0, round(float(seg_map[seg_id].get("start", snapped_s)) - snapped_s, 2))
                    o_e = min(clip_dur, round(float(seg_map[seg_id].get("end", snapped_s + 4.0)) - snapped_s, 2))
                else:
                    slot = clip_dur / max(1, len(raw_ost))
                    o_s = round(o_idx * slot, 2)
                    o_e = round((o_idx + 1) * slot, 2)
                if o_e <= o_s:
                    o_e = min(clip_dur, round(o_s + 3.0, 2))
                ost_list.append({
                    "segment_id": seg_id,
                    "start": o_s,
                    "end": o_e,
                    "text": ost["text"].strip()
                })

            formatted_clips.append({
                "id": item.get("clip_id") or f"clip_{idx + 1:02d}",
                "rank": item.get("rank") or (idx + 1),
                "title": clip_title,
                "start": snapped_s,
                "end": snapped_e,
                "duration": clip_dur,
                "virality_score": cand["virality"],
                "retention_score": cand["retention_pct"],
                "info_density_score": cand["info_pct"],
                "hook_strength": cand["hook_pct"],
                "hook_reason": item.get("share_reason") or item.get("hook_reason") or "Strong story arc with emotional payoff.",
                "value_takeaway": item.get("description") or item.get("value_takeaway") or "Self-contained inspiring moment.",
                "top_banner_text": top_banner,
                "badge_text": badge_text,
                "callout_text": hook_fallback["callout_text"],
                "style_preset": item.get("style_preset") or hook_fallback.get("style_preset", "inspire_gold"),
                "subtitles": optimized_subs,
                "on_screen_text": ost_list,
                "emphasis_words": item.get("emphasis_words", []),
                "thumbnail_text": item.get("thumbnail_text", ""),
                "title_options": titles,
                "description": item.get("description", ""),
                "hashtags": item.get("hashtags", []),
                "tags": item.get("tags", []),
                "pinned_comment": item.get("pinned_comment", ""),
                "target_audience": item.get("target_audience", ""),
                "share_reason": item.get("share_reason", ""),
                "broll": item.get("broll", []),
                "music_mood": item.get("music_mood", ""),
                "edit_notes": item.get("edit_notes", []),
                "verify_before_publishing": bool(item.get("verify_before_publishing", False)),
                "verify_reason": item.get("verify_reason", ""),
                "content_risk": item.get("content_risk") or {"level": "low", "reason": ""},
                "source": "gemini"
            })

        return formatted_clips
