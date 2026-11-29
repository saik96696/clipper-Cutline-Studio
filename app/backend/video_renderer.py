"""
Video Renderer Engine
Converts video clips to vertical 9:16 short form video (1080x1920),
renders Tanglish/Telugu subtitles with animated word highlighting,
burns high-retention onscreen hook headers, and exports social-ready MP4.
"""

import os
import re
import json
import shutil
import tempfile
import subprocess
from typing import List, Dict, Any, Optional, Callable
from PIL import Image, ImageDraw, ImageFont


def get_system_font(size: int = 48, bold: bool = True, text_sample: str = "") -> ImageFont.FreeTypeFont:
    """Find and load high quality font supporting Telugu, Tamil, and Latin."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    local_fonts_dir = os.path.join(base_dir, "fonts")
    local_telugu = os.path.join(local_fonts_dir, "NotoSansTelugu.ttf")
    local_tamil = os.path.join(local_fonts_dir, "NotoSansTamil.ttf")

    has_telugu = any('\u0c00' <= ch <= '\u0c7f' for ch in text_sample)
    has_tamil = any('\u0b80' <= ch <= '\u0bff' for ch in text_sample)

    if has_telugu:
        candidate_telugu = [
            local_telugu,
            os.path.abspath("app/fonts/NotoSansTelugu.ttf"),
            ("/System/Library/Fonts/KohinoorTelugu.ttc", 3 if bold else 0),
            ("/System/Library/Fonts/Supplemental/Telugu Sangam MN.ttc", 1 if bold else 0),
            ("/System/Library/Fonts/Supplemental/Telugu MN.ttc", 0),
            "/Library/Fonts/NotoSansTelugu-Bold.ttf",
            "/System/Library/Fonts/Supplemental/NotoSansTelugu.ttc"
        ]
        for tp in candidate_telugu:
            try:
                if isinstance(tp, tuple):
                    fpath, idx = tp
                    if os.path.exists(fpath):
                        return ImageFont.truetype(fpath, size, index=idx)
                elif os.path.exists(tp):
                    return ImageFont.truetype(tp, size)
            except Exception:
                pass

    if has_tamil:
        candidate_tamil = [
            local_tamil,
            os.path.abspath("app/fonts/NotoSansTamil.ttf"),
            ("/System/Library/Fonts/Supplemental/Tamil Sangam MN.ttc", 1 if bold else 0),
            ("/System/Library/Fonts/Supplemental/Tamil MN.ttc", 0),
        ]
        for tp in candidate_tamil:
            try:
                if isinstance(tp, tuple):
                    fpath, idx = tp
                    if os.path.exists(fpath):
                        return ImageFont.truetype(fpath, size, index=idx)
                elif os.path.exists(tp):
                    return ImageFont.truetype(tp, size)
            except Exception:
                pass

    candidate_paths = [
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/Library/Fonts/Arial.ttf",
        local_telugu
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


EMOJI_PATTERN = re.compile(
    r'([\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]|[\u200d]|[\ufe0e\ufe0f])+'
)


def get_emoji_font(target_size: int = 32) -> Optional[ImageFont.FreeTypeFont]:
    """Load Apple Color Emoji with a supported bitmap strike size."""
    emoji_path = "/System/Library/Fonts/Apple Color Emoji.ttc"
    if os.path.exists(emoji_path):
        supported = [20, 26, 32, 40, 48, 52, 64, 96]
        closest = min(supported, key=lambda s: abs(s - target_size))
        try:
            return ImageFont.truetype(emoji_path, closest)
        except Exception:
            pass
    return None


def split_text_and_emojis(text: str):
    tokens = []
    last_idx = 0
    for match in EMOJI_PATTERN.finditer(text):
        start, end = match.span()
        if start > last_idx:
            tokens.append((text[last_idx:start], False))
        tokens.append((match.group(0), True))
        last_idx = end
    if last_idx < len(text):
        tokens.append((text[last_idx:], False))
    return tokens


def measure_text_with_emojis(text: str, text_font: ImageFont.FreeTypeFont, font_size: int):
    tokens = split_text_and_emojis(text)
    emoji_font = get_emoji_font(font_size)
    total_w = 0
    max_h = font_size
    for token, is_emoji in tokens:
        f = emoji_font if (is_emoji and emoji_font) else text_font
        bbox = f.getbbox(token)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        if is_emoji:
            w += 6
        total_w += w
        if h > max_h:
            max_h = h
    return total_w, max_h


def draw_text_with_emojis(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    text_font: ImageFont.FreeTypeFont,
    font_size: int,
    fill=(255, 255, 255, 255),
    anchor="mm",
    stroke_width: int = 0,
    stroke_fill=(0, 0, 0, 255)
):
    """Draws text with embedded full-color emojis and bold text side-by-side."""
    tokens = split_text_and_emojis(text)
    if not tokens:
        return

    emoji_font = get_emoji_font(font_size)

    token_sizes = []
    total_w = 0
    for token, is_emoji in tokens:
        f = emoji_font if (is_emoji and emoji_font) else text_font
        bbox = f.getbbox(token)
        w = bbox[2] - bbox[0]
        if is_emoji:
            w += 6
        token_sizes.append((w, bbox[3] - bbox[1]))
        total_w += w

    if "m" in anchor:
        start_x = cx - (total_w / 2.0)
    elif "r" in anchor:
        start_x = cx - total_w
    else:
        start_x = cx

    cur_x = start_x
    for (token, is_emoji), (tw, th) in zip(tokens, token_sizes):
        if is_emoji and emoji_font:
            draw.text((cur_x, cy), token, font=emoji_font, embedded_color=True, anchor="lm")
        else:
            if stroke_width > 0:
                draw.text(
                    (cur_x, cy),
                    token,
                    font=text_font,
                    fill=fill,
                    anchor="lm",
                    stroke_width=stroke_width,
                    stroke_fill=stroke_fill
                )
            else:
                draw.text((cur_x, cy), token, font=text_font, fill=fill, anchor="lm")
        cur_x += tw


class VideoRenderer:
    def __init__(self, output_dir: str = "app/outputs"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=width,height,r_frame_rate,codec_name",
            "-of", "json", video_path
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {result.stderr}")

        data = json.loads(result.stdout)
        streams = data.get("streams", [])
        v_stream = next((s for s in streams if s.get("codec_name") != "aac"), streams[0] if streams else {})

        width = int(v_stream.get("width", 1920))
        height = int(v_stream.get("height", 1080))
        duration = float(data.get("format", {}).get("duration", 0.0))

        fps_str = v_stream.get("r_frame_rate", "30/1")
        if "/" in fps_str:
            num, den = fps_str.split("/")
            fps = float(num) / float(den) if float(den) != 0 else 30.0
        else:
            fps = float(fps_str)

        return {
            "width": width,
            "height": height,
            "duration": duration,
            "fps": fps,
            "is_vertical": height > width
        }

    def render_short_video(
        self,
        input_video_path: str,
        start_time: float,
        end_time: float,
        top_hook_banner: str,
        subtitles: List[Dict[str, Any]],
        badge_text: str = "💡 PRO SECRET",
        layout_mode: str = "blur_bg",
        style_preset: str = "beast_yellow",
        output_filename: Optional[str] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Dict[str, Any]:
        if progress_callback:
            progress_callback(10, "Analyzing video and clipping segment...")

        clip_duration = end_time - start_time
        if clip_duration <= 0 or clip_duration > 65.0:
            end_time = start_time + min(59.0, max(5.0, clip_duration))
            clip_duration = end_time - start_time

        if not output_filename:
            output_filename = f"short_{int(start_time)}_{int(end_time)}.mp4"

        final_output_path = os.path.join(self.output_dir, output_filename)
        temp_dir = tempfile.mkdtemp(prefix="clipmax_render_")

        try:
            v_info = self.get_video_info(input_video_path)
            trimmed_base = os.path.join(temp_dir, "base_trimmed_9x16.mp4")

            if progress_callback:
                progress_callback(25, "Formatting to 9:16 vertical ratio...")

            if layout_mode == "blur_bg" and not v_info["is_vertical"]:
                v_filter = (
                    "[0:v]split=2[bg_src][fg_src];"
                    "[bg_src]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5[bg_blurred];"
                    "[fg_src]scale=1080:-1[fg_scaled];"
                    "[bg_blurred][fg_scaled]overlay=(W-w)/2:(H-h)/2[base_v]"
                )
            elif layout_mode == "center_crop" and not v_info["is_vertical"]:
                v_filter = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[base_v]"
                )
            else:
                v_filter = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black[base_v]"
                )

            cut_cmd = [
                "ffmpeg", "-y",
                "-ss", str(start_time),
                "-to", str(end_time),
                "-i", input_video_path,
                "-filter_complex", v_filter,
                "-map", "[base_v]",
                "-map", "0:a?",
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-c:a", "aac",
                "-b:a", "192k",
                "-pix_fmt", "yuv420p",
                trimmed_base
            ]

            res = subprocess.run(cut_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"FFmpeg vertical formatting failed: {res.stderr}")

            if progress_callback:
                progress_callback(50, "Generating subtitle overlays & hook banner...")

            overlay_script = self._generate_overlay_sequence(
                temp_dir=temp_dir,
                top_hook_banner=top_hook_banner,
                badge_text=badge_text,
                subtitles=subtitles,
                style_preset=style_preset,
                clip_duration=clip_duration
            )

            if progress_callback:
                progress_callback(75, "Rendering final social-ready MP4...")

            final_cmd = self._build_ffmpeg_composite_command(
                trimmed_base_video=trimmed_base,
                overlay_data=overlay_script,
                output_path=final_output_path
            )

            res = subprocess.run(final_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"FFmpeg composite failed: {res.stderr}")

            srt_filename = os.path.splitext(output_filename)[0] + ".srt"
            srt_path = os.path.join(self.output_dir, srt_filename)
            self.export_srt_file(subtitles, srt_path)

            if progress_callback:
                progress_callback(100, "Done! Video rendered successfully.")

            return {
                "success": True,
                "video_path": os.path.abspath(final_output_path),
                "filename": output_filename,
                "srt_path": os.path.abspath(srt_path),
                "srt_filename": srt_filename,
                "duration": round(clip_duration, 2),
                "size_bytes": os.path.getsize(final_output_path)
            }

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def _generate_overlay_sequence(
        self,
        temp_dir: str,
        top_hook_banner: str,
        badge_text: str,
        subtitles: List[Dict[str, Any]],
        style_preset: str,
        clip_duration: float
    ) -> List[Dict[str, Any]]:
        W, H = 1080, 1920
        overlays = []

        if style_preset == "neon_cyan":
            banner_bg = (10, 15, 25, 240)
            banner_outline = (0, 255, 224, 255)
            hook_text_color = (0, 255, 224, 255)
            sub_active_color = (0, 255, 224, 255)
            sub_default_color = (255, 255, 255, 255)
        elif style_preset == "minimal_dark":
            banner_bg = (20, 20, 20, 230)
            banner_outline = (255, 255, 255, 120)
            hook_text_color = (255, 255, 255, 255)
            sub_active_color = (255, 255, 255, 255)
            sub_default_color = (200, 200, 200, 255)
        else:
            banner_bg = (12, 12, 16, 240)
            banner_outline = (255, 230, 0, 255)
            hook_text_color = (255, 230, 0, 255)
            sub_active_color = (255, 230, 0, 255)
            sub_default_color = (255, 255, 255, 255)

        title_font = get_system_font(size=44, bold=True, text_sample=top_hook_banner)
        badge_font = get_system_font(size=26, bold=True, text_sample=badge_text)

        banner_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        b_draw = ImageDraw.Draw(banner_img)

        box_x1, box_y1 = 60, 130
        box_x2, box_y2 = W - 60, 260
        b_draw.rounded_rectangle(
            [box_x1, box_y1, box_x2, box_y2],
            radius=24,
            fill=banner_bg,
            outline=banner_outline,
            width=4
        )

        if badge_text:
            badge_w, badge_h = measure_text_with_emojis(badge_text, badge_font, 26)
            badge_box_w = max(260, badge_w + 48)
            badge_rect = [(W - badge_box_w) // 2, box_y1 - 22, (W + badge_box_w) // 2, box_y1 + 22]
            b_draw.rounded_rectangle(badge_rect, radius=12, fill=banner_outline)
            draw_text_with_emojis(b_draw, W // 2, box_y1 + 1, badge_text, badge_font, 26, fill=(0, 0, 0, 255), anchor="mm")

        banner_text = top_hook_banner.strip()
        if len(banner_text) > 30:
            mid = len(banner_text) // 2
            split_idx = banner_text.rfind(' ', 0, mid + 8)
            if split_idx != -1:
                line1 = banner_text[:split_idx].strip()
                line2 = banner_text[split_idx:].strip()
                font_line1 = get_system_font(38, True, line1)
                font_line2 = get_system_font(38, True, line2)
                draw_text_with_emojis(b_draw, W // 2, 175, line1, font_line1, 38, fill=hook_text_color, anchor="mm")
                draw_text_with_emojis(b_draw, W // 2, 220, line2, font_line2, 38, fill=(255, 255, 255, 255), anchor="mm")
            else:
                draw_text_with_emojis(b_draw, W // 2, 195, banner_text, title_font, 44, fill=hook_text_color, anchor="mm")
        else:
            draw_text_with_emojis(b_draw, W // 2, 195, banner_text, title_font, 44, fill=hook_text_color, anchor="mm")

        banner_path = os.path.join(temp_dir, "overlay_top_banner.png")
        banner_img.save(banner_path)

        overlays.append({
            "type": "banner",
            "image_path": banner_path,
            "start": 0.0,
            "end": clip_duration
        })

        # --- Clean & strictly de-overlap subtitles so they NEVER overlap on screen ---
        clean_subs = []
        for s in subtitles:
            st = float(s.get("start", 0.0))
            en = float(s.get("end", st + 2.0))
            txt = str(s.get("text", "")).strip()
            if not txt:
                continue
            if en <= st:
                en = st + 1.2
            clean_subs.append({
                "start": round(st, 2),
                "end": round(en, 2),
                "text": txt
            })

        clean_subs.sort(key=lambda x: x["start"])

        # Prevent overlapping intervals: s[i].end must be strictly before s[i+1].start
        for i in range(len(clean_subs) - 1):
            cur_s = clean_subs[i]
            nxt_s = clean_subs[i + 1]
            if nxt_s["start"] <= cur_s["start"]:
                nxt_s["start"] = round(cur_s["start"] + 0.3, 2)
            if cur_s["end"] > nxt_s["start"]:
                cur_s["end"] = round(max(cur_s["start"] + 0.3, nxt_s["start"] - 0.05), 2)

        for idx, sub in enumerate(clean_subs):
            s_start = float(sub.get("start", 0.0))
            s_end = float(sub.get("end", s_start + 2.0))
            text = str(sub.get("text", "")).strip()
            if not text:
                continue

            sub_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            s_draw = ImageDraw.Draw(sub_img)
            sub_y = 1420

            words = text.split()
            full_line = " ".join(words)
            sub_font_size = 48
            active_sub_font = get_system_font(size=sub_font_size, bold=True, text_sample=full_line)

            sub_w, sub_h = measure_text_with_emojis(full_line, active_sub_font, sub_font_size)
            if sub_w > 900:
                sub_font_size = 38
                active_sub_font = get_system_font(size=sub_font_size, bold=True, text_sample=full_line)
                sub_w, sub_h = measure_text_with_emojis(full_line, active_sub_font, sub_font_size)

            padding_x = 35
            padding_y = 18
            half_w = sub_w // 2
            half_h = max(24, sub_h // 2)
            pill_rect = [
                (W // 2) - half_w - padding_x,
                sub_y - half_h - padding_y,
                (W // 2) + half_w + padding_x,
                sub_y + half_h + padding_y
            ]

            s_draw.rounded_rectangle(pill_rect, radius=18, fill=(0, 0, 0, 190))
            s_color = sub_active_color if idx % 2 == 0 else sub_default_color
            draw_text_with_emojis(
                s_draw,
                W // 2,
                sub_y,
                full_line,
                active_sub_font,
                sub_font_size,
                fill=s_color,
                anchor="mm",
                stroke_width=4,
                stroke_fill=(0, 0, 0, 255)
            )

            sub_path = os.path.join(temp_dir, f"overlay_sub_{idx:03d}.png")
            sub_img.save(sub_path)

            overlays.append({
                "type": "subtitle",
                "image_path": sub_path,
                "start": max(0.0, s_start),
                "end": min(clip_duration, s_end)
            })

        return overlays

    def _build_ffmpeg_composite_command(
        self,
        trimmed_base_video: str,
        overlay_data: List[Dict[str, Any]],
        output_path: str
    ) -> List[str]:
        cmd = ["ffmpeg", "-y", "-i", trimmed_base_video]
        filter_parts = []
        current_layer = "0:v"

        for idx, ov in enumerate(overlay_data):
            img_index = idx + 1
            cmd.extend(["-i", ov["image_path"]])
            start_t = ov["start"]
            end_t = ov["end"]
            next_layer = f"v_layer_{idx}"
            filter_parts.append(
                f"[{current_layer}][{img_index}:v]overlay=0:0:enable='between(t,{start_t:.2f},{end_t:.2f})'[{next_layer}]"
            )
            current_layer = next_layer

        filter_complex_str = ";".join(filter_parts)
        cmd.extend([
            "-filter_complex", filter_complex_str,
            "-map", f"[{current_layer}]",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "19",
            "-c:a", "copy",
            "-pix_fmt", "yuv420p",
            output_path
        ])
        return cmd

    def export_srt_file(self, subtitles: List[Dict[str, Any]], output_path: str):
        def format_timestamp(seconds: float) -> str:
            hrs = int(seconds // 3600)
            mins = int((seconds % 3600) // 60)
            secs = int(seconds % 60)
            millis = int(round((seconds - int(seconds)) * 1000))
            return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"

        with open(output_path, "w", encoding="utf-8") as f:
            for idx, sub in enumerate(subtitles):
                start = format_timestamp(float(sub.get("start", 0.0)))
                end = format_timestamp(float(sub.get("end", 0.0)))
                text = sub.get("text", "").strip()
                f.write(f"{idx + 1}\n")
                f.write(f"{start} --> {end}\n")
                f.write(f"{text}\n\n")
