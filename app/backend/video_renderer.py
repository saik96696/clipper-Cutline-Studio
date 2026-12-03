"""
Video Renderer Engine
Converts video clips to vertical 9:16 short form video (1080x1920),
renders styled Telugu/Tamil/Tanglish captions, burns high-retention
onscreen hook headers, and exports social-ready MP4.
(Note: word-level animated karaoke highlighting is implemented in Phase 5.1;
current engine renders line-by-line formatted subtitles).
"""

import os
import re
import json
import shutil
import tempfile
import subprocess
from typing import List, Dict, Any, Optional, Callable
from PIL import Image, ImageDraw, ImageFont, features

# R2: Check libraqm for complex Telugu conjunct text shaping
HAS_RAQM = features.check('raqm')
if not HAS_RAQM:
    print("WARNING: Pillow libraqm is not available. Complex Telugu conjunct shaping may be limited.")

FONTS_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(__file__)), "fonts"))


ENGLISH_FONT_CHOICES = {
    "arial_black": [("/System/Library/Fonts/Supplemental/Arial Black.ttf", 0)],
    "futura": [("/System/Library/Fonts/Supplemental/Futura.ttc", 2)],
    "helvetica_neue": [("/System/Library/Fonts/HelveticaNeue.ttc", 1)],
    "avenir_next": [("/System/Library/Fonts/Avenir Next.ttc", 7), ("/System/Library/Fonts/Avenir Next.ttc", 0)],
    "sf_rounded": [("/System/Library/Fonts/SFNSRounded.ttf", 0)],
    "noto_bold": [(os.path.join(FONTS_DIR, "NotoSans-Bold.ttf"), 0)],
}


def get_system_font(size: int = 48, bold: bool = True, text_sample: str = "", english_font: str = "arial_black") -> ImageFont.FreeTypeFont:
    """Find and load high quality font supporting Telugu, Tamil, and Latin with bundled font priority."""
    has_telugu = any('\u0c00' <= ch <= '\u0c7f' for ch in text_sample)
    has_tamil = any('\u0b80' <= ch <= '\u0bff' for ch in text_sample)

    # 1. Bundled fonts in app/fonts/
    bundled_telugu_bold = os.path.join(FONTS_DIR, "NotoSansTelugu-Bold.ttf")
    bundled_telugu_reg = os.path.join(FONTS_DIR, "NotoSansTelugu.ttf")
    bundled_tamil = os.path.join(FONTS_DIR, "NotoSansTamil.ttf")
    bundled_latin_bold = os.path.join(FONTS_DIR, "NotoSans-Bold.ttf")

    if has_telugu:
        telugu_candidates = [
            bundled_telugu_bold if bold else bundled_telugu_reg,
            bundled_telugu_reg,
            bundled_telugu_bold,
            ("/System/Library/Fonts/KohinoorTelugu.ttc", 3 if bold else 0),
            ("/System/Library/Fonts/Supplemental/Telugu Sangam MN.ttc", 1 if bold else 0),
            "/Library/Fonts/NotoSansTelugu-Bold.ttf",
            "/System/Library/Fonts/Supplemental/NotoSansTelugu.ttc"
        ]
        for tp in telugu_candidates:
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
        tamil_candidates = [
            bundled_tamil,
            ("/System/Library/Fonts/Supplemental/Tamil Sangam MN.ttc", 1 if bold else 0),
            ("/System/Library/Fonts/Supplemental/Tamil MN.ttc", 0),
        ]
        for tp in tamil_candidates:
            try:
                if isinstance(tp, tuple):
                    fpath, idx = tp
                    if os.path.exists(fpath):
                        return ImageFont.truetype(fpath, size, index=idx)
                elif os.path.exists(tp):
                    return ImageFont.truetype(tp, size)
            except Exception:
                pass

    # Latin / Generic candidates (prioritize selected English font)
    latin_candidates = []
    for fpath, idx in ENGLISH_FONT_CHOICES.get(english_font, []):
        latin_candidates.append((fpath, idx))
    latin_candidates.extend([
        (os.path.join(FONTS_DIR, "NotoSans-Bold.ttf"), 0),
        (bundled_latin_bold, 0),
        (bundled_telugu_bold, 0),
        ("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", 0),
        ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0),
        ("/System/Library/Fonts/HelveticaNeue.ttc", 1),
        ("/Library/Fonts/Arial.ttf", 0)
    ])
    for item in latin_candidates:
        fpath, idx = item if isinstance(item, tuple) else (item, 0)
        if os.path.exists(fpath):
            try:
                return ImageFont.truetype(fpath, size, index=idx)
            except Exception:
                continue

    return ImageFont.load_default()


EMOJI_PATTERN = re.compile(
    r'([\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]|[\u200d]|[\ufe0e\ufe0f])+'
)

_CACHED_EMOJI_FONT: Optional[Dict[str, Any]] = None
_EMOJI_FONT_CHECKED: bool = False


def get_emoji_font() -> Optional[Dict[str, Any]]:
    """Loads a verified working color emoji font (Apple Color Emoji or Noto Color Emoji)."""
    global _CACHED_EMOJI_FONT, _EMOJI_FONT_CHECKED
    if _EMOJI_FONT_CHECKED:
        return _CACHED_EMOJI_FONT
    _EMOJI_FONT_CHECKED = True

    candidates = [
        ("/System/Library/Fonts/Apple Color Emoji.ttc", 96),
        ("/System/Library/Fonts/Supplemental/Apple Color Emoji.ttc", 96),
        (os.path.join(FONTS_DIR, "NotoColorEmoji.ttf"), 109),
        ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),
        ("/usr/share/fonts/truetype/noto-color-emoji/NotoColorEmoji.ttf", 109),
    ]
    for path, sz in candidates:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, sz)
                t_img = Image.new("RGBA", (sz * 2, sz * 2), (0, 0, 0, 0))
                t_draw = ImageDraw.Draw(t_img)
                t_draw.text((10, 10), "🔥", font=f, embedded_color=True)
                if t_img.getbbox():
                    _CACHED_EMOJI_FONT = {"path": path, "font": f, "base_size": sz}
                    return _CACHED_EMOJI_FONT
            except Exception:
                continue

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
    total_w = 0
    max_h = font_size
    dummy_img = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dummy_img)

    for token, is_emoji in tokens:
        if is_emoji:
            total_w += font_size + 6
            max_h = max(max_h, font_size)
        else:
            bbox = draw.textbbox((0, 0), token, font=text_font)
            w = bbox[2] - bbox[0]
            h = bbox[3] - bbox[1]
            total_w += w
            max_h = max(max_h, h)
    return total_w, max_h


def draw_text_with_emojis(
    base_image: Image.Image,
    start_x: int,
    start_y: int,
    text: str,
    text_font: ImageFont.FreeTypeFont,
    font_size: int,
    text_color: str,
    stroke_color: Optional[str] = None,
    stroke_width: int = 0
):
    tokens = split_text_and_emojis(text)
    cur_x = start_x
    draw = ImageDraw.Draw(base_image)
    emoji_info = get_emoji_font()

    for token, is_emoji in tokens:
        if is_emoji and emoji_info:
            try:
                base_sz = emoji_info["base_size"]
                e_img = Image.new("RGBA", (base_sz * 2, base_sz * 2), (0, 0, 0, 0))
                e_draw = ImageDraw.Draw(e_img)
                e_draw.text((base_sz // 4, base_sz // 4), token, font=emoji_info["font"], fill=(255, 255, 255, 255), embedded_color=True)
                bbox = e_img.getbbox()
                if bbox:
                    cropped = e_img.crop(bbox)
                    scaled = cropped.resize((font_size, font_size), Image.Resampling.LANCZOS)
                    base_image.paste(scaled, (int(cur_x), int(start_y)), scaled)
                cur_x += font_size + 6
            except Exception:
                cur_x += font_size + 6
        elif is_emoji and not emoji_info:
            # Advance space for emoji without rendering ugly fallback box / tofu
            cur_x += font_size + 6
        else:
            if stroke_width > 0 and stroke_color:
                draw.text(
                    (cur_x, start_y), token,
                    font=text_font, fill=text_color,
                    stroke_width=stroke_width, stroke_fill=stroke_color
                )
            else:
                draw.text((cur_x, start_y), token, font=text_font, fill=text_color)
            bbox = draw.textbbox((0, 0), token, font=text_font)
            cur_x += (bbox[2] - bbox[0])


STYLE_PRESETS = {
    "inspire_gold": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FFD700",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FFD700",
        "badge_text": "#0B0E14",
        "top_banner_bg": "#0B0E14",
        "top_banner_border": "#FFD700"
    },
    "crimson_energy": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FF2A55",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FF2A55",
        "badge_text": "#FFFFFF",
        "top_banner_bg": "#140508",
        "top_banner_border": "#FF2A55"
    },
    "emerald_growth": {
        "text_color": "#FFFFFF",
        "highlight_color": "#00F5A0",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#00F5A0",
        "badge_text": "#04140D",
        "top_banner_bg": "#04140D",
        "top_banner_border": "#00F5A0"
    },
    "royal_purple": {
        "text_color": "#FFFFFF",
        "highlight_color": "#C084FC",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#A855F7",
        "badge_text": "#FFFFFF",
        "top_banner_bg": "#14081F",
        "top_banner_border": "#A855F7"
    },
    "beast_yellow": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FFD700",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FFD700",
        "badge_text": "#000000",
        "top_banner_bg": "#111111",
        "top_banner_border": "#FFD700"
    },
    "neon_cyan": {
        "text_color": "#FFFFFF",
        "highlight_color": "#00F0FF",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#00F0FF",
        "badge_text": "#050B14",
        "top_banner_bg": "#080E1A",
        "top_banner_border": "#00F0FF"
    },
    "cyber_glow": {
        "text_color": "#FFFFFF",
        "highlight_color": "#00F0FF",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#00F0FF",
        "badge_text": "#050B14",
        "top_banner_bg": "#080E1A",
        "top_banner_border": "#00F0FF"
    },
    "minimal_dark": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FF3366",
        "stroke_color": "#111111",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FF3366",
        "badge_text": "#FFFFFF",
        "top_banner_bg": (20, 20, 20, 216),
        "top_banner_border": "#FFFFFF"
    },
    "clean_glass": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FF3366",
        "stroke_color": "#111111",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FF3366",
        "badge_text": "#FFFFFF",
        "top_banner_bg": (20, 20, 20, 216),
        "top_banner_border": "#FFFFFF"
    },
    "neon_magenta": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FF007F",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FF007F",
        "badge_text": "#FFFFFF",
        "top_banner_bg": "#14001F",
        "top_banner_border": "#FF007F"
    },
    "fire_gradient": {
        "text_color": "#FFFFFF",
        "highlight_color": "#FF4500",
        "stroke_color": "#000000",
        "stroke_width": 0,
        "box_bg": None,
        "badge_bg": "#FF4500",
        "badge_text": "#FFFFFF",
        "top_banner_bg": "#1F0A00",
        "top_banner_border": "#FF4500"
    }
}


class VideoRenderer:
    def __init__(self, output_dir: str = "app/outputs"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """R3: Uses ffprobe -select_streams v:0 and probes audio separately."""
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file does not exist: {video_path}")

        # 1. Probe video stream
        v_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,codec_name",
            "-show_entries", "format=duration",
            "-of", "json", video_path
        ]
        res = subprocess.run(v_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {res.stderr}")

        data = json.loads(res.stdout)
        streams = data.get("streams", [])
        if not streams:
            raise RuntimeError(f"No video stream found in '{os.path.basename(video_path)}'")

        v_stream = streams[0]
        width = int(v_stream.get("width", 0))
        height = int(v_stream.get("height", 0))
        if width <= 0 or height <= 0:
            raise RuntimeError("Invalid video dimensions found in stream")

        # 2. Probe audio stream separately
        a_cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name",
            "-of", "json", video_path
        ]
        a_res = subprocess.run(a_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        has_audio = False
        if a_res.returncode == 0:
            a_data = json.loads(a_res.stdout)
            has_audio = len(a_data.get("streams", [])) > 0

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
            "has_audio": has_audio,
            "is_vertical": height > width
        }

    def detect_speaker_center_x(
        self,
        video_path: str,
        start_time: float,
        end_time: float,
        model_path: str = "app/models/face_detection_yunet.onnx"
    ) -> float:
        """
        Detects horizontal center (normalized 0.0 to 1.0) of the speaking person
        within the given time window using deep-learning face detection and mouth-motion arbitration.
        Gracefully defaults to 0.5 (geometric center) if no face is found or on error.
        """
        try:
            import cv2
            import numpy as np

            if not os.path.exists(video_path):
                return 0.5

            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                return 0.5

            if not os.path.isabs(model_path):
                candidate_model = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "face_detection_yunet.onnx"))
                if os.path.exists(candidate_model):
                    model_path = candidate_model

            detector = None
            if os.path.exists(model_path):
                try:
                    detector = cv2.FaceDetectorYN.create(model_path, '', (320, 180), score_threshold=0.45)
                except Exception:
                    detector = None

            if detector is None:
                cap.release()
                return 0.5

            num_samples = 7
            dur = max(1.0, end_time - start_time)
            face_centers = []

            for i in range(num_samples):
                t = start_time + dur * (i + 0.5) / num_samples
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
                ret, frame = cap.read()
                if not ret or frame is None:
                    continue

                small = cv2.resize(frame, (320, 180))
                detector.setInputSize((320, 180))
                _, faces = detector.detect(small)

                if faces is not None and len(faces) > 0:
                    if len(faces) == 1:
                        f = faces[0]
                        norm_x = (f[0] + f[2] / 2.0) / 320.0
                        face_centers.append(norm_x)
                    else:
                        # Multiple faces: check mouth activity with a second delta frame at t + 0.12s
                        cap.set(cv2.CAP_PROP_POS_MSEC, (t + 0.12) * 1000.0)
                        ret2, frame2 = cap.read()
                        best_face = faces[0]
                        max_score = -1.0

                        if ret2 and frame2 is not None:
                            small2 = cv2.resize(frame2, (320, 180))
                            gray1 = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                            gray2 = cv2.cvtColor(small2, cv2.COLOR_BGR2GRAY)
                            diff = cv2.absdiff(gray1, gray2)

                            for f in faces:
                                fx, fy, fw, fh = int(f[0]), int(f[1]), int(f[2]), int(f[3])
                                my1 = min(179, max(0, fy + int(fh * 0.6)))
                                my2 = min(180, max(my1 + 1, fy + fh))
                                mx1 = min(319, max(0, fx))
                                mx2 = min(320, max(mx1 + 1, fx + fw))
                                mouth_diff = float(np.mean(diff[my1:my2, mx1:mx2]))
                                score = mouth_diff * 2.0 + (fw * fh) / 1000.0
                                if score > max_score:
                                    max_score = score
                                    best_face = f
                        else:
                            best_face = max(faces, key=lambda f: f[2] * f[3])

                        norm_x = (best_face[0] + best_face[2] / 2.0) / 320.0
                        face_centers.append(norm_x)

            cap.release()
            if not face_centers:
                return 0.5

            return float(np.median(face_centers))
        except Exception:
            return 0.5

    def render_short_video(
        self,
        input_video_path: str,
        start_time: float,
        end_time: float,
        top_hook_banner: str,
        subtitles: List[Dict[str, Any]],
        badge_text: str = "",
        layout_mode: str = "square_black",
        style_preset: str = "inspire_gold",
        output_filename: Optional[str] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None,
        crop_focus: Optional[str] = None,
        on_screen_text: Optional[List[Dict[str, Any]]] = None,
        emphasis_words: Optional[List[str]] = None,
        english_font: str = "arial_black"
    ) -> Dict[str, Any]:
        """
        R1: Single-pass FFmpeg rendering with cheap downscaled background blur
        and real-time progress parsing (-progress pipe:1).
        """
        if progress_callback:
            progress_callback(5, "Analyzing video and clipping parameters...")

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

            if progress_callback:
                progress_callback(10, "Generating styled caption and hook overlays...")

            # 1. Generate PNG overlay sequence for captions and hook
            overlay_data = self._generate_overlay_sequence(
                temp_dir=temp_dir,
                top_hook_banner=top_hook_banner,
                badge_text=badge_text,
                subtitles=subtitles,
                style_preset=style_preset,
                clip_duration=clip_duration,
                layout_mode=layout_mode,
                on_screen_text=on_screen_text,
                emphasis_words=emphasis_words,
                english_font=english_font
            )

            if progress_callback:
                progress_callback(15, "Initializing single-pass FFmpeg encode...")

            # 2. Build Single-Pass FFmpeg Command (R1)
            # Input seek placed before -i for instant seek
            cmd = [
                "ffmpeg", "-y",
                "-ss", f"{start_time:.3f}",
                "-to", f"{end_time:.3f}",
                "-i", input_video_path
            ]

            # Add each overlay PNG as an input
            for ov in overlay_data:
                if ov.get("is_sub"):
                    ov_dur = max(0.2, float(ov["end"]) - float(ov["start"]))
                    cmd.extend(["-loop", "1", "-t", f"{ov_dur:.3f}", "-i", ov["image_path"]])
                else:
                    cmd.extend(["-i", ov["image_path"]])

            # Vertical formatting filter
            if layout_mode == "square_black":
                # Reference Reels Style: ~1:1 square speaker-centered crop (1080x1040) on solid black 1080x1920 canvas
                speaker_x = 0.5
                if crop_focus == "left":
                    speaker_x = 0.30
                elif crop_focus == "right":
                    speaker_x = 0.70
                elif crop_focus == "center":
                    speaker_x = 0.50
                elif isinstance(crop_focus, (int, float)):
                    speaker_x = float(crop_focus)
                elif not v_info["is_vertical"]:
                    if progress_callback:
                        progress_callback(12, "Centering speaking person in square frame...")
                    speaker_x = self.detect_speaker_center_x(input_video_path, start_time, end_time)

                crop_x_expr = f"min(max(0\\,in_w*{speaker_x:.4f}-540)\\,in_w-1080)"
                crop_y_expr = "max(0\\,(in_h-1040)/2)"
                base_filter = (
                    f"[0:v]scale=1080:1040:force_original_aspect_ratio=increase:flags=lanczos,"
                    f"crop=1080:1040:{crop_x_expr}:{crop_y_expr},"
                    f"pad=1080:1920:0:440:color=black[base_layer]"
                )
            elif layout_mode == "blur_bg" and not v_info["is_vertical"]:
                # R1: Cheap background blur (downscale to 135x240, boxblur=4:2, bicubic upscale to 1080x1920)
                # Foreground scaled with scale=1080:-2 so height is always even
                base_filter = (
                    "[0:v]split=2[bg_src][fg_src];"
                    "[bg_src]scale=135:240:force_original_aspect_ratio=increase,crop=135:240,boxblur=4:2,scale=1080:1920:flags=bicubic[bg_blurred];"
                    "[fg_src]scale=1080:-2[fg_scaled];"
                    "[bg_blurred][fg_scaled]overlay=(W-w)/2:(H-h)/2[base_layer]"
                )
            elif layout_mode == "center_crop" and not v_info["is_vertical"]:
                # Speaker-centric 9:16 crop: auto-detect speaking person horizontal center
                speaker_x = 0.5
                if crop_focus == "left":
                    speaker_x = 0.30
                elif crop_focus == "right":
                    speaker_x = 0.70
                elif crop_focus == "center":
                    speaker_x = 0.50
                elif isinstance(crop_focus, (int, float)):
                    speaker_x = float(crop_focus)
                else:
                    if progress_callback:
                        progress_callback(12, "Centering speaking person in 9:16 frame...")
                    speaker_x = self.detect_speaker_center_x(input_video_path, start_time, end_time)

                crop_x_expr = f"min(max(0\\,in_w*{speaker_x:.4f}-540)\\,in_w-1080)"
                base_filter = (
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:{crop_x_expr}:0[base_layer]"
                )
            elif layout_mode == "black_bg" and not v_info["is_vertical"]:
                # Solid clean black background letterbox (1080x1920)
                base_filter = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black[base_layer]"
                )
            else:
                base_filter = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black[base_layer]"
                )

            # Normalize video PTS to 0.000 so overlays and audio stay frame-accurate
            base_filter = "[0:v]setpts=PTS-STARTPTS[v_in];" + base_filter.replace("[0:v]", "[v_in]")
            filter_parts = [base_filter]
            current_layer = "base_layer"

            # Chain overlay inputs with smooth subtitle in-and-out animation
            for idx, ov in enumerate(overlay_data):
                img_input_idx = idx + 1
                next_layer = f"v_ov_{idx}"
                s_t = max(0.0, float(ov["start"]))
                e_t = max(s_t + 0.1, float(ov["end"]))
                is_sub = ov.get("is_sub", False)

                if is_sub and (e_t - s_t) > 0.25:
                    ov_dur = max(0.2, e_t - s_t)
                    fade_d = min(0.12, ov_dur * 0.25)
                    faded_layer = f"faded_{idx}"
                    fade_out_st = max(0.0, ov_dur - fade_d)
                    filter_parts.append(
                        f"[{img_input_idx}:v]format=yuva420p,fade=t=in:st=0:d={fade_d:.2f}:alpha=1,fade=t=out:st={fade_out_st:.2f}:d={fade_d:.2f}:alpha=1,setpts=PTS-STARTPTS+{s_t:.2f}/TB[{faded_layer}]"
                    )
                    filter_parts.append(
                        f"[{current_layer}][{faded_layer}]overlay=0:0:enable='between(t,{s_t:.2f},{e_t:.2f})':eof_action=pass[{next_layer}]"
                    )
                else:
                    filter_parts.append(
                        f"[{current_layer}][{img_input_idx}:v]overlay=0:0:enable='between(t,{s_t:.2f},{e_t:.2f})'[{next_layer}]"
                    )
                current_layer = next_layer

            filter_complex_str = ";".join(filter_parts)

            cmd.extend([
                "-filter_complex", filter_complex_str,
                "-map", f"[{current_layer}]",
                "-map", "0:a?",
            ])
            if v_info.get("has_audio"):
                cmd.extend(["-af", "asetpts=PTS-STARTPTS"])
            cmd.extend([
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "17",
                "-c:a", "aac",
                "-b:a", "192k",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-progress", "pipe:1",
                final_output_path
            ])

            # 3. Execute with real-time progress parsing (-progress pipe:1)
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )

            last_reported_pct = 15
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("out_time_us="):
                    try:
                        us = int(line.split("=")[1])
                        rendered_secs = us / 1_000_000.0
                        pct = int(15 + (rendered_secs / max(1.0, clip_duration)) * 80)
                        pct = min(95, max(15, pct))
                        if pct > last_reported_pct and progress_callback:
                            last_reported_pct = pct
                            progress_callback(pct, f"Rendering video frames ({pct}%)...")
                    except Exception:
                        pass
                elif line == "progress=end":
                    if progress_callback:
                        progress_callback(98, "Finalizing MP4 container...")

            proc.wait()
            if proc.returncode != 0:
                err_output = proc.stderr.read() if proc.stderr else "Unknown FFmpeg error"
                raise RuntimeError(f"FFmpeg render failed (code {proc.returncode}): {err_output}")

            # Export companion SRT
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
        clip_duration: float,
        layout_mode: str = "square_black",
        on_screen_text: Optional[List[Dict[str, Any]]] = None,
        emphasis_words: Optional[List[str]] = None,
        english_font: str = "arial_black"
    ) -> List[Dict[str, Any]]:
        preset = STYLE_PRESETS.get(style_preset, STYLE_PRESETS["inspire_gold"])
        overlays = []

        # 1. Top Hook Banner + Watermark Overlay (Visible throughout clip duration)
        banner_img_path = os.path.join(temp_dir, "top_banner_card.png")
        self._create_top_hook_card(
            output_path=banner_img_path,
            hook_text=top_hook_banner,
            badge_text=badge_text,
            preset=preset,
            layout_mode=layout_mode,
            english_font=english_font
        )
        overlays.append({
            "image_path": banner_img_path,
            "start": 0.0,
            "end": round(clip_duration, 2),
            "is_sub": False
        })

        # 2. Timed On-Screen Callout Lines (if provided by Gemini)
        if on_screen_text:
            for idx, ost in enumerate(on_screen_text):
                ost_txt = str(ost.get("text", "")).strip()
                if not ost_txt:
                    continue
                o_start = float(ost.get("start", 0.0))
                o_end = float(ost.get("end", o_start + 4.0))
                if o_end <= o_start:
                    continue
                ost_path = os.path.join(temp_dir, f"ost_{idx:03d}.png")
                self._create_on_screen_callout_card(
                    output_path=ost_path,
                    text=ost_txt,
                    preset=preset,
                    layout_mode=layout_mode
                )
                overlays.append({
                    "image_path": ost_path,
                    "start": round(o_start, 2),
                    "end": round(min(clip_duration, o_end), 2),
                    "is_sub": True
                })

        # 3. Subtitle Burst Cards
        emp_tokens = set()
        if emphasis_words:
            for ew in emphasis_words:
                for tok in str(ew).lower().split():
                    emp_tokens.add(tok.strip(".,!?\"'"))

        for idx, sub in enumerate(subtitles):
            s_start = float(sub.get("start", 0.0))
            s_end = float(sub.get("end", s_start + 2.0))
            text = str(sub.get("text", "")).strip()
            if not text:
                continue

            sub_img_path = os.path.join(temp_dir, f"sub_{idx:03d}.png")
            self._create_subtitle_card(
                output_path=sub_img_path,
                text=text,
                preset=preset,
                active_word_index=0,
                layout_mode=layout_mode,
                emphasis_tokens=emp_tokens,
                english_font=english_font
            )
            overlays.append({
                "image_path": sub_img_path,
                "start": round(s_start, 2),
                "end": round(s_end, 2),
                "is_sub": True
            })

        return overlays

    def _create_on_screen_callout_card(
        self,
        output_path: str,
        text: str,
        preset: Dict[str, Any],
        layout_mode: str = "square_black"
    ):
        """Render a clean timed on-screen reinforcement note in the bottom black bar (or upper bar)."""
        canvas_w, canvas_h = 1080, 1920
        img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        font_size = 34
        font = get_system_font(size=font_size, bold=True, text_sample=text)
        tw, th = measure_text_with_emojis(text, font, font_size)
        if tw > 920:
            font_size = 28
            font = get_system_font(size=font_size, bold=True, text_sample=text)
            tw, th = measure_text_with_emojis(text, font, font_size)

        tx = (canvas_w - tw) // 2
        ty = 1565 if layout_mode == "square_black" else 400
        pad_x, pad_y = 26, 12

        draw.rounded_rectangle(
            (tx - pad_x, ty - pad_y, tx + tw + pad_x, ty + th + pad_y),
            radius=18,
            fill=(18, 22, 32, 210),
            outline=preset.get("top_banner_border", "#FFD700"),
            width=2
        )
        draw_text_with_emojis(
            base_image=img,
            start_x=tx,
            start_y=ty,
            text=text,
            text_font=font,
            font_size=font_size,
            text_color="#FFFFFF"
        )
        img.save(output_path, "PNG")

    def _split_hook_two_lines(self, hook_text: str) -> tuple:
        """Split hook headline into 2 balanced lines for yellow/white two-tone display."""
        words = hook_text.strip().split()
        if len(words) <= 2:
            return hook_text.strip(), ""
        mid = len(words) // 2
        # Prefer splitting so line1 & line2 have balanced character lengths
        best_idx = mid
        best_diff = 9999
        for i in range(1, len(words)):
            l1 = " ".join(words[:i])
            l2 = " ".join(words[i:])
            diff = abs(len(l1) - len(l2))
            if diff < best_diff:
                best_diff = diff
                best_idx = i
        return " ".join(words[:best_idx]), " ".join(words[best_idx:])

    def _create_top_hook_card(
        self,
        output_path: str,
        hook_text: str,
        badge_text: str,
        preset: Dict[str, Any],
        watermark_text: str = "@INSPIREWITHSAI",
        layout_mode: str = "square_black",
        english_font: str = "arial_black"
    ):
        card_w, card_h = 1080, 1920
        img = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))

        # Reference Reels Style: Bold 2-line hook text directly on black top bar (no box/border)
        # Line 1 in highlight color (yellow), Line 2 in crisp white
        line1, line2 = self._split_hook_two_lines(hook_text)
        hook_font_size = 62
        hook_font = get_system_font(size=hook_font_size, bold=True, text_sample=hook_text)

        #Shrink font slightly if either line exceeds 960px
        for test_sz in (62, 54, 48, 42):
            hook_font = get_system_font(size=test_sz, bold=True, text_sample=hook_text)
            w1, _ = measure_text_with_emojis(line1, hook_font, test_sz) if line1 else (0, 0)
            w2, _ = measure_text_with_emojis(line2, hook_font, test_sz) if line2 else (0, 0)
            hook_font_size = test_sz
            if max(w1, w2) <= 960:
                break

        line_gap = hook_font_size + 22
        if line2:
            start_y = 145
            w1, _ = measure_text_with_emojis(line1, hook_font, hook_font_size)
            draw_text_with_emojis(
                base_image=img,
                start_x=(card_w - w1) // 2,
                start_y=start_y,
                text=line1,
                text_font=hook_font,
                font_size=hook_font_size,
                text_color=preset["highlight_color"],
                stroke_color="#000000",
                stroke_width=3
            )
            w2, _ = measure_text_with_emojis(line2, hook_font, hook_font_size)
            draw_text_with_emojis(
                base_image=img,
                start_x=(card_w - w2) // 2,
                start_y=start_y + line_gap,
                text=line2,
                text_font=hook_font,
                font_size=hook_font_size,
                text_color="#FFFFFF",
                stroke_color="#000000",
                stroke_width=3
            )
            after_hook_y = start_y + line_gap * 2 + 12
        else:
            start_y = 190
            w1, _ = measure_text_with_emojis(line1, hook_font, hook_font_size)
            draw_text_with_emojis(
                base_image=img,
                start_x=(card_w - w1) // 2,
                start_y=start_y,
                text=line1,
                text_font=hook_font,
                font_size=hook_font_size,
                text_color=preset["highlight_color"],
                stroke_color="#000000",
                stroke_width=3
            )
            after_hook_y = start_y + line_gap + 16

        # Source attribution line right below the hook (e.g., "source: @ChannelName")
        if badge_text and badge_text.strip():
            src_text = badge_text.strip()
            src_font = get_system_font(size=28, bold=True, text_sample=src_text)
            sw, _ = measure_text_with_emojis(src_text, src_font, 28)
            src_y = min(385, max(after_hook_y, 355)) if layout_mode == "square_black" else after_hook_y
            draw_text_with_emojis(
                base_image=img,
                start_x=(card_w - sw) // 2,
                start_y=src_y,
                text=src_text,
                text_font=src_font,
                font_size=28,
                text_color="#FFFFFF",
                stroke_color="#000000",
                stroke_width=2
            )

        # Channel Watermark (Bottom Middle inside video edge, clean text with stroke, no pill box)
        if watermark_text:
            wm_font = get_system_font(size=30, bold=True, text_sample=watermark_text)
            wm_w, wm_h = measure_text_with_emojis(watermark_text, wm_font, 30)
            wm_x = (card_w - wm_w) // 2
            wm_y = 1365 if layout_mode == "square_black" else 1740

            draw_text_with_emojis(
                base_image=img,
                start_x=wm_x,
                start_y=wm_y,
                text=watermark_text,
                text_font=wm_font,
                font_size=30,
                text_color=preset["highlight_color"],
                stroke_color="#000000",
                stroke_width=2
            )

        img.save(output_path, "PNG")

    def _create_subtitle_card(
        self,
        output_path: str,
        text: str,
        preset: Dict[str, Any],
        active_word_index: int = 0,
        layout_mode: str = "square_black",
        emphasis_tokens: Optional[set] = None,
        english_font: str = "arial_black"
    ):
        canvas_w, canvas_h = 1080, 1920
        img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

        font_size = 60
        font = get_system_font(size=font_size, bold=True, text_sample=text, english_font=english_font)
        words = text.split()
        if not words:
            img.save(output_path, "PNG")
            return

        lines = []
        cur_line = []
        for w in words:
            test_line = " ".join(cur_line + [w])
            lw, _ = measure_text_with_emojis(test_line, font, font_size)
            if lw > 860 and cur_line:
                lines.append(cur_line)
                cur_line = [w]
            else:
                cur_line.append(w)
        if cur_line:
            lines.append(cur_line)

        line_h = font_size + 24
        total_text_h = len(lines) * line_h
        # Reference style: subtitles sit in the lower-middle of the square video (~54% Y)
        y_ratio = 0.54 if layout_mode == "square_black" else 0.76
        base_y = int(canvas_h * y_ratio) - (total_text_h // 2)

        w_global_idx = 0

        for l_idx, line_words in enumerate(lines):
            line_str = " ".join(line_words)
            lw, lh = measure_text_with_emojis(line_str, font, font_size)
            lx = (canvas_w - lw) // 2
            ly = base_y + (l_idx * line_h)

            word_x = lx
            for w in line_words:
                clean_w = w.lower().strip(".,!?\"'")
                is_emp = bool(emphasis_tokens and clean_w in emphasis_tokens)
                is_active = (w_global_idx == active_word_index) or is_emp
                color = preset["highlight_color"] if is_active else preset["text_color"]

                # Soft drop shadow + crisp black outline for legibility without box background
                draw_text_with_emojis(
                    base_image=img,
                    start_x=word_x + 3,
                    start_y=ly + 3,
                    text=w,
                    text_font=font,
                    font_size=font_size,
                    text_color="#000000"
                )
                draw_text_with_emojis(
                    base_image=img,
                    start_x=word_x,
                    start_y=ly,
                    text=w,
                    text_font=font,
                    font_size=font_size,
                    text_color=color,
                    stroke_color="#000000",
                    stroke_width=3
                )
                ww, _ = measure_text_with_emojis(w + " ", font, font_size)
                word_x += ww
                w_global_idx += 1

        img.save(output_path, "PNG")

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
