"""
Retention & Virality Analyzer
Identifies high-value retention and informative segments (30-40s)
for YouTube Shorts, Instagram Reels, and TikTok.
Supports Gemini AI multimodal analysis and smart offline heuristic ranking.
"""

import os
import re
import math
from typing import List, Dict, Any, Optional
from .tanglish_engine import (
    tamil_to_tanglish,
    convert_english_to_tanglish_vibe,
    optimize_subtitle_segments_for_shorts,
    generate_onscreen_hook_text
)

HIGH_RETENTION_KEYWORDS = [
    "secret", "trick", "method", "hack", "step", "reason", "because",
    "how to", "why", "fact", "truth", "mistake", "never", "always",
    "number", "first", "second", "rule", "result", "formula", "system",
    "free", "cost", "tips", "solution", "proven", "powerful", "simple",
    "ragasiyam", "mukkiyam", "mukkiyamaana", "unmai", "theriyuma", "epdi",
    "yaen", "idhai", "solren", "thappu", "mudhal", "rendaavadhu",
    "trick", "vazhi", "super", "kattayam", "marakkaadheenga", "paakkalaam",
    "సర్జరీ", "భయం", "నొప్పి", "లైఫ్", "జీవితం", "తప్పు", "మార్పు", "ఆరోగ్యం",
    "బాధ", "డబ్బు", "రియలైజ్", "డాక్టర్", "పేషెంట్", "సక్సెస్"
]

HOOK_STARTERS = [
    "did you know", "if you want", "here is why", "the biggest", "stop doing",
    "this one", "watch this", "what happens when", "the secret behind",
    "ungalukku theriyuma", "idha paarunga", "indha video la", "mukkiyamana"
]


class RetentionAnalyzer:
    def __init__(self, gemini_api_key: Optional[str] = None):
        self.api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")

    def analyze_and_find_clips(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str = "",
        video_description: str = "",
        target_max_duration: float = 38.0
    ) -> List[Dict[str, Any]]:
        max_dur = min(40.0, max(25.0, target_max_duration))

        if self.api_key:
            try:
                ai_clips = self._analyze_with_gemini(
                    video_duration=video_duration,
                    transcript_segments=transcript_segments,
                    video_title=video_title,
                    video_description=video_description,
                    max_duration=max_dur
                )
                if ai_clips:
                    return ai_clips
            except Exception as e:
                print(f"Gemini analysis fallback to heuristic: {e}")

        return self._heuristic_analysis(
            video_duration=video_duration,
            transcript_segments=transcript_segments,
            video_title=video_title,
            max_duration=max_dur
        )

    def _heuristic_analysis(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str,
        max_duration: float
    ) -> List[Dict[str, Any]]:
        clips = []

        if video_duration <= max_duration:
            clip_subs = optimize_subtitle_segments_for_shorts(transcript_segments)
            hook_data = generate_onscreen_hook_text(video_title)
            return [{
                "id": "clip_01",
                "title": f"Full Highlight: {video_title[:30]}...",
                "start": 0.0,
                "end": round(video_duration, 2),
                "duration": round(video_duration, 2),
                "virality_score": 95,
                "retention_score": 94,
                "info_density_score": 92,
                "hook_strength": 96,
                "hook_reason": "High retention opening statement with immediate value proposition.",
                "value_takeaway": "Complete informative breakdown under 40 seconds.",
                "top_banner_text": hook_data["top_hook"],
                "badge_text": hook_data["badge_text"],
                "callout_text": hook_data["callout_text"],
                "subtitles": clip_subs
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
                if (s.get('start', 0) >= cur_start and s.get('start', 0) < cur_end)
            ]

            window_text = " ".join([s.get('text', '') for s in window_subs]).lower()

            hook_subs = [s for s in window_subs if s.get('start', 0) <= cur_start + 6.0]
            hook_text = " ".join([s.get('text', '') for s in hook_subs]).lower()
            hook_score = 50.0

            for starter in HOOK_STARTERS:
                if starter in hook_text:
                    hook_score += 25.0
                    break
            if '?' in hook_text:
                hook_score += 15.0

            info_score = 50.0
            words = window_text.split()
            word_count = len(words)

            if word_count > 0:
                keyword_hits = sum(1 for kw in HIGH_RETENTION_KEYWORDS if kw in window_text)
                density = (keyword_hits / max(10, word_count)) * 100.0
                info_score = min(98.0, 50.0 + (density * 8.0))

                has_numbers = bool(re.search(r'\d+', window_text))
                if has_numbers:
                    info_score = min(99.0, info_score + 10.0)

            retention_score = min(98.0, 60.0 + (word_count / max(1, cur_dur)) * 8.0)

            virality = round(
                (0.35 * hook_score) + (0.40 * info_score) + (0.25 * retention_score)
            )
            virality = min(99, max(65, virality))

            candidates.append({
                "start": round(cur_start, 2),
                "end": round(cur_end, 2),
                "duration": round(cur_dur, 2),
                "hook_score": round(min(99, hook_score)),
                "info_score": round(info_score),
                "retention_score": round(retention_score),
                "virality": virality,
                "window_subs": window_subs,
                "sample_text": window_text[:120]
            })

            cur_start += step

        candidates.sort(key=lambda x: x['virality'], reverse=True)

        selected = []
        for cand in candidates:
            overlaps = False
            for s in selected:
                if not (cand['end'] <= s['start'] or cand['start'] >= s['end']):
                    overlap_duration = min(cand['end'], s['end']) - max(cand['start'], s['start'])
                    if overlap_duration > 10.0:
                        overlaps = True
                        break
            if not overlaps:
                selected.append(cand)
            if len(selected) >= 5:
                break

        if not selected:
            selected.append({
                "start": 0.0,
                "end": min(video_duration, max_duration),
                "duration": min(video_duration, max_duration),
                "hook_score": 85,
                "info_score": 88,
                "retention_score": 85,
                "virality": 87,
                "window_subs": transcript_segments,
                "sample_text": ""
            })

        for idx, item in enumerate(selected):
            c_subs = item.get('window_subs', [])
            c_start = item['start']
            rebased_subs = []
            for s in c_subs:
                rebased_subs.append({
                    'start': max(0.0, round(float(s.get('start', 0)) - c_start, 2)),
                    'end': max(0.5, round(float(s.get('end', s.get('start', 0) + 2.0)) - c_start, 2)),
                    'text': s.get('text', '')
                })

            optimized_subs = optimize_subtitle_segments_for_shorts(rebased_subs)
            hook_data = generate_onscreen_hook_text(video_title)

            clips.append({
                "id": f"clip_{idx + 1:02d}",
                "title": f"Clip #{idx + 1}: {hook_data['top_hook']}",
                "start": item['start'],
                "end": item['end'],
                "duration": item['duration'],
                "virality_score": item['virality'],
                "retention_score": item['retention_score'],
                "info_density_score": item['info_score'],
                "hook_strength": item['hook_score'],
                "hook_reason": f"Strong hook with rapid value delivery under 40s.",
                "value_takeaway": "Concentrated insight portion optimized for 30-40s retention.",
                "top_banner_text": hook_data["top_hook"],
                "badge_text": hook_data["badge_text"],
                "callout_text": hook_data["callout_text"],
                "subtitles": optimized_subs
            })

        return clips

    def _analyze_with_gemini(
        self,
        video_duration: float,
        transcript_segments: List[Dict[str, Any]],
        video_title: str,
        video_description: str,
        max_duration: float
    ) -> List[Dict[str, Any]]:
        from google import genai
        import json

        client = genai.Client(api_key=self.api_key)

        transcript_text = "\n".join([
            f"[{s.get('start', 0):.1f}s - {s.get('end', 0):.1f}s]: {s.get('text', '')}"
            for s in transcript_segments[:120]
        ])

        prompt = f"""
Act as an elite YouTube Shorts Producer. Analyze this video and select the TOP 3-5 self-contained moments strictly 30-40 seconds long.
VIDEO: {video_title} (Duration: {video_duration}s)
TRANSCRIPT:
{transcript_text}

Rules:
1. Duration MUST be strictly 30.0 to 40.0 seconds.
2. Hook -> Context -> Tension -> Realization -> Payoff.
3. Accurate verbatim transcript lines.
4. Output JSON list with: title, start_time, end_time, virality_score, retention_score, info_density_score, hook_reason, value_takeaway, top_banner_text, badge_text, subtitles.
"""
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config={'response_mime_type': 'application/json', 'temperature': 0.3}
        )

        data = json.loads(response.text)
        formatted_clips = []
        for idx, item in enumerate(data):
            start = float(item.get('start_time', 0.0))
            end = float(item.get('end_time', start + 34.0))
            if end - start > max_duration:
                end = start + max_duration
            raw_subs = item.get('subtitles', [])
            optimized_subs = optimize_subtitle_segments_for_shorts(raw_subs)
            formatted_clips.append({
                "id": f"clip_{idx + 1:02d}",
                "title": item.get('title', f"AI Clip #{idx + 1}"),
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": round(end - start, 2),
                "virality_score": int(item.get('virality_score', 90)),
                "retention_score": int(item.get('retention_score', 90)),
                "info_density_score": int(item.get('info_density_score', 90)),
                "hook_strength": int(item.get('hook_strength', 92)),
                "hook_reason": item.get('hook_reason', 'High curiosity start with rapid revelation.'),
                "value_takeaway": item.get('value_takeaway', 'High-density informative portion.'),
                "top_banner_text": item.get('top_banner_text', '🔥 VIRAL SHORTS CLIP'),
                "badge_text": item.get('badge_text', '💡 PRO SECRET'),
                "callout_text": item.get('callout_text', 'Kadaisi varaikkum paarunga!'),
                "subtitles": optimized_subs
            })

        return formatted_clips
