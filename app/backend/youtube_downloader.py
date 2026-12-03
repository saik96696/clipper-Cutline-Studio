"""
YouTube Downloader & Metadata/Subtitle Extractor
Robust yt-dlp wrapper with modern player_client fallbacks,
cookiefile authentication support, local caching, and video clipping.
"""

import os
import re
import json
import shutil
import subprocess
from typing import Dict, Any, Optional, List


class YouTubeDownloader:
    def __init__(self, download_dir: str = "app/uploads"):
        self.download_dir = os.path.abspath(download_dir)
        os.makedirs(self.download_dir, exist_ok=True)

    def _is_valid_netscape_cookies(self, path: str) -> bool:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [ln.strip() for ln in f.readlines() if ln.strip()]
            if not lines:
                return False
            has_header = any("Netscape HTTP Cookie File" in ln or "HTTP Cookie File" in ln for ln in lines[:5])
            has_tab_cookie = any(not ln.startswith("#") and "\t" in ln and len(ln.split("\t")) >= 6 for ln in lines)
            return has_tab_cookie or (has_header and len(lines) > 1)
        except Exception:
            return False

    def get_cookie_file(self) -> Optional[str]:
        """Check for user-provided Netscape cookies.txt in common locations."""
        candidates = [
            os.path.join(self.download_dir, "cookies.txt"),
            os.path.join(os.path.dirname(__file__), "..", "cookies.txt"),
            os.path.abspath("app/cookies.txt"),
            os.path.abspath("cookies.txt"),
            os.path.expanduser("~/.config/yt-dlp/cookies.txt")
        ]
        for c in candidates:
            if os.path.exists(c) and os.path.getsize(c) > 10 and self._is_valid_netscape_cookies(c):
                return os.path.abspath(c)
        return None

    def _save_metadata_sidecar(self, video_id: str, title: str, channel: str, duration: float, thumbnail: str, description: str):
        if not video_id:
            return
        meta_path = os.path.join(self.download_dir, f"transcript_{video_id}.meta.json")
        try:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump({
                    "id": video_id,
                    "title": title,
                    "channel": channel,
                    "duration": duration,
                    "thumbnail": thumbnail,
                    "description": description[:500] if description else ""
                }, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def extract_info(self, url: str) -> Dict[str, Any]:
        """
        Extract video information, duration, title, description, and available subtitles.
        Uses fallback player_clients ('android', 'mweb', 'web'), cookie authentication,
        and automatic local fallback if the video/transcript is already cached.
        """
        import yt_dlp

        video_id_match = re.search(r'(?:v=|\/shorts\/|youtu\.be\/|embed\/)([a-zA-Z0-9_-]{11})', url)
        video_id = video_id_match.group(1) if video_id_match else None

        cookie_file = self.get_cookie_file()
        client_configs = [
            {"player_client": ["android"]},
            {"player_client": ["mweb"]},
            {"player_client": ["web"]}
        ]

        last_error = "Unknown error"

        # 1. Try yt-dlp with configured player clients and cookies
        for client_cfg in client_configs:
            ydl_opts = {
                'skip_download': True,
                'extractor_args': {'youtube': client_cfg},
                'quiet': True,
                'no_warnings': True,
            }
            if cookie_file:
                ydl_opts['cookiefile'] = cookie_file

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    if not info:
                        continue

                    duration = float(info.get('duration') or 0.0)
                    title = info.get('title', 'YouTube Video')
                    description = info.get('description', '')
                    thumbnail = info.get('thumbnail', '')
                    channel = info.get('uploader', info.get('channel', 'Unknown'))
                    vid_id = info.get('id', video_id or 'video')

                    subtitles = info.get('subtitles', {}) or {}
                    auto_subtitles = info.get('automatic_captions', {}) or {}
                    sub_langs = list(set(list(subtitles.keys()) + list(auto_subtitles.keys())))

                    self._save_metadata_sidecar(vid_id, title, channel, duration, thumbnail, description)

                    return {
                        'success': True,
                        'id': vid_id,
                        'title': title,
                        'duration': duration,
                        'description': description[:500] if description else '',
                        'thumbnail': thumbnail,
                        'channel': channel,
                        'url': url,
                        'sub_languages': sub_langs,
                        'subtitles': subtitles,
                        'auto_subtitles': auto_subtitles
                    }
            except Exception as e:
                last_error = str(e)
                continue

        # 2. Try generic yt-dlp without extractor args
        try:
            ydl_opts = {'skip_download': True, 'quiet': True}
            if cookie_file:
                ydl_opts['cookiefile'] = cookie_file
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    return {
                        'success': True,
                        'id': info.get('id', video_id or 'video'),
                        'title': info.get('title', 'YouTube Video'),
                        'duration': float(info.get('duration') or 0.0),
                        'description': (info.get('description') or '')[:500],
                        'thumbnail': info.get('thumbnail', ''),
                        'channel': info.get('uploader', 'Unknown'),
                        'url': url,
                        'sub_languages': [],
                        'subtitles': {},
                        'auto_subtitles': {}
                    }
        except Exception as e:
            last_error = str(e)

        # 3. Local Cache Fallback: If YouTube blocked with bot check or IP restriction,
        # check if this video was previously downloaded or transcribed locally!
        if video_id:
            cached_ts = os.path.join(self.download_dir, f"transcript_{video_id}.json")
            cached_vid = os.path.join(self.download_dir, f"{video_id}.mp4")
            meta_path = os.path.join(self.download_dir, f"transcript_{video_id}.meta.json")

            if os.path.exists(cached_ts) or os.path.exists(cached_vid) or os.path.exists(meta_path):
                duration = 60.0
                title = f"YouTube Video ({video_id})"
                channel = "YouTube Creator"
                thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
                description = "Cached local transcript and media session"

                # Read metadata from sidecar if available
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, 'r', encoding='utf-8') as f:
                            m_data = json.load(f)
                            title = m_data.get("title", title)
                            channel = m_data.get("channel", channel)
                            duration = float(m_data.get("duration", duration))
                            thumbnail = m_data.get("thumbnail", thumbnail)
                            description = m_data.get("description", description)
                    except Exception:
                        pass

                if os.path.exists(cached_vid):
                    try:
                        from app.backend.video_renderer import VideoRenderer
                        r = VideoRenderer()
                        v_info = r.get_video_info(cached_vid)
                        duration = v_info["duration"]
                    except Exception:
                        pass

                if duration <= 60.0 and os.path.exists(cached_ts):
                    try:
                        with open(cached_ts, 'r', encoding='utf-8') as f:
                            ts_data = json.load(f)
                            if ts_data and isinstance(ts_data, list):
                                duration = max(duration, ts_data[-1].get("end", 60.0))
                    except Exception:
                        pass

                print(f"[YouTubeDownloader] Using local cached assets for {video_id} (duration: {duration:.1f}s)")
                return {
                    'success': True,
                    'id': video_id,
                    'title': title,
                    'duration': duration,
                    'description': description,
                    'thumbnail': thumbnail,
                    'channel': channel,
                    'url': url,
                    'sub_languages': ['te', 'en'],
                    'subtitles': {},
                    'auto_subtitles': {},
                    'is_cached': True
                }

        if "Failed to resolve" in last_error or "nodename nor servname" in last_error:
            last_error = "Unable to connect to YouTube (DNS/Internet resolution failed). Please check your internet connection."

        return {
            'success': False,
            'error': last_error
        }

    def fetch_subtitles(self, url: str) -> List[Dict[str, Any]]:
        """
        Fetch transcript segments with start, end, and text.
        Checks local cache first, then YouTubeTranscriptApi, then yt-dlp.
        """
        video_id_match = re.search(r'(?:v=|\/shorts\/|youtu\.be\/|embed\/)([a-zA-Z0-9_-]{11})', url)
        video_id = video_id_match.group(1) if video_id_match else None

        # 1. Check local cached transcript file first
        if video_id:
            cached_ts = os.path.join(self.download_dir, f"transcript_{video_id}.json")
            if os.path.exists(cached_ts):
                try:
                    with open(cached_ts, 'r', encoding='utf-8') as f:
                        cached_subs = json.load(f)
                        if cached_subs and isinstance(cached_subs, list):
                            print(f"[YouTubeDownloader] Loaded {len(cached_subs)} cached transcript segments from {cached_ts}")
                            return cached_subs
                except Exception as e:
                    print(f"[YouTubeDownloader] Notice reading cached transcript: {e}")

        # 2. Try YouTubeTranscriptApi
        if video_id:
            try:
                from youtube_transcript_api import YouTubeTranscriptApi
                yt = YouTubeTranscriptApi()
                transcripts_list = yt.list(video_id)
                available = [t.language_code for t in transcripts_list]
                chosen_lang = next((lang for lang in ['te', 'ta', 'en', 'en-US'] if lang in available), available[0] if available else None)
                if chosen_lang:
                    raw_ts = yt.fetch(video_id, languages=[chosen_lang])
                    parsed_subs = []
                    for item in raw_ts:
                        text = item.text.strip()
                        if text:
                            parsed_subs.append({
                                'start': round(float(item.start), 2),
                                'end': round(float(item.start + item.duration), 2),
                                'text': text
                            })
                    if parsed_subs:
                        print(f"[YouTubeDownloader] Fetched {len(parsed_subs)} transcript segments in '{chosen_lang}' via YouTubeTranscriptApi.")
                        # Cache for future calls
                        try:
                            cached_ts = os.path.join(self.download_dir, f"transcript_{video_id}.json")
                            with open(cached_ts, 'w', encoding='utf-8') as cf:
                                json.dump(parsed_subs, cf, ensure_ascii=False, indent=2)
                        except Exception:
                            pass
                        return parsed_subs
            except Exception as e:
                print(f"[YouTubeDownloader] YouTubeTranscriptApi notice: {e}, attempting yt-dlp...")

        # 3. Try yt-dlp subtitle download
        import yt_dlp
        cookie_file = self.get_cookie_file()
        sub_file_base = os.path.join(self.download_dir, f"temp_subs_{video_id or 'vid'}")
        ydl_opts = {
            'skip_download': True,
            'writeautomaticsub': True,
            'writesubtitles': True,
            'subtitleslangs': ['ta', 'ta-orig', 'te', 'en', 'en-orig', 'en-US'],
            'subtitlesformat': 'vtt/srt/best',
            'extractor_args': {'youtube': {'player_client': ['android', 'mweb']}},
            'outtmpl': sub_file_base,
            'quiet': True,
            'no_warnings': True
        }
        if cookie_file:
            ydl_opts['cookiefile'] = cookie_file

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            parsed_subs = []
            for ext in ['.ta.vtt', '.ta.srt', '.te.vtt', '.te.srt', '.en.vtt', '.en.srt', '.vtt', '.srt']:
                cand = sub_file_base + ext
                if os.path.exists(cand):
                    parsed_subs = self._parse_vtt_or_srt(cand)
                    try:
                        os.remove(cand)
                    except Exception:
                        pass
                    if parsed_subs:
                        break

            if parsed_subs and video_id:
                try:
                    cached_ts = os.path.join(self.download_dir, f"transcript_{video_id}.json")
                    with open(cached_ts, 'w', encoding='utf-8') as cf:
                        json.dump(parsed_subs, cf, ensure_ascii=False, indent=2)
                except Exception:
                    pass

            return parsed_subs
        except Exception as e:
            print(f"[YouTubeDownloader] yt-dlp subtitles notice: {e}")
            return []

    def _parse_vtt_or_srt(self, file_path: str) -> List[Dict[str, Any]]:
        items = []
        time_pattern = re.compile(
            r'(\d{2}:)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}:)?(\d{2}):(\d{2})[.,](\d{3})'
        )

        def to_seconds(h, m, s, ms):
            hours = int(h.replace(':', '')) if h else 0
            minutes = int(m)
            seconds = int(s)
            milliseconds = int(ms)
            return hours * 3600 + minutes * 60 + seconds + (milliseconds / 1000.0)

        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        current_item = None
        for line in lines:
            line = line.strip()
            match = time_pattern.search(line)
            if match:
                g = match.groups()
                start_sec = to_seconds(g[0], g[1], g[2], g[3])
                end_sec = to_seconds(g[4], g[5], g[6], g[7])
                current_item = {'start': start_sec, 'end': end_sec, 'text': ''}
                items.append(current_item)
            elif current_item and line and not line.isdigit() and 'WEBVTT' not in line:
                clean_text = re.sub(r'<[^>]+>', '', line)
                if clean_text:
                    if current_item['text']:
                        current_item['text'] += ' ' + clean_text
                    else:
                        current_item['text'] = clean_text

        result = []
        last_text = ""
        for item in items:
            t = item['text'].strip()
            if t and t != last_text:
                result.append(item)
                last_text = t

        return result

    def download_video(self, url: str, output_filename: Optional[str] = None) -> str:
        """Download or retrieve local cached video file."""
        import yt_dlp

        video_id_match = re.search(r'(?:v=|\/shorts\/|youtu\.be\/|embed\/)([a-zA-Z0-9_-]{11})', url)
        video_id = video_id_match.group(1) if video_id_match else None

        if not output_filename:
            output_filename = f"{video_id or 'downloaded_video'}.mp4"

        out_path = os.path.join(self.download_dir, output_filename)

        # 1. If local cached file already exists for this video ID, reuse it
        if video_id:
            cached_vid = os.path.join(self.download_dir, f"{video_id}.mp4")
            if os.path.exists(cached_vid):
                if os.path.abspath(cached_vid) != os.path.abspath(out_path):
                    shutil.copyfile(cached_vid, out_path)
                return os.path.abspath(out_path)

        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except Exception:
                pass

        cookie_file = self.get_cookie_file()
        ydl_opts = {
            'format': 'bestvideo[height<=1440]+bestaudio/best[height<=1440]/bestvideo+bestaudio/best',
            'format_sort': ['res:1440', 'fps', 'vcodec:h264', 'acodec:m4a'],
            'outtmpl': out_path,
            'quiet': False,
            'merge_output_format': 'mp4',
            'no_warnings': True
        }
        if cookie_file:
            ydl_opts['cookiefile'] = cookie_file

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except Exception as e:
            err_str = str(e)
            if "Sign in to confirm" in err_str or "not a bot" in err_str:
                raise RuntimeError(
                    "YouTube blocked the video download with a bot check ('Sign in to confirm you're not a bot'). "
                    "To fix this: (1) Export your YouTube cookies as Netscape format and save the file to "
                    "`app/cookies.txt` (or `app/uploads/cookies.txt`), OR (2) Download the MP4 manually and "
                    "use the 'Upload Video' tab in Cutline Studio."
                )
            if "Requested format is not available" in err_str:
                fallback_opts = {
                    'format': 'bestvideo+bestaudio/best',
                    'outtmpl': out_path,
                    'quiet': False,
                    'merge_output_format': 'mp4',
                    'no_warnings': True
                }
                if cookie_file:
                    fallback_opts['cookiefile'] = cookie_file
                with yt_dlp.YoutubeDL(fallback_opts) as ydl:
                    ydl.download([url])
            else:
                raise

        if not os.path.exists(out_path):
            if os.path.exists(out_path + ".mp4"):
                out_path = out_path + ".mp4"
            else:
                raise FileNotFoundError(f"Downloaded video not found at {out_path}")

        # Cache a copy under <video_id>.mp4 for instant future clip exports
        if video_id:
            cached_vid = os.path.join(self.download_dir, f"{video_id}.mp4")
            if not os.path.exists(cached_vid) and os.path.abspath(out_path) != os.path.abspath(cached_vid):
                try:
                    os.link(out_path, cached_vid)
                except Exception:
                    try:
                        shutil.copyfile(out_path, cached_vid)
                    except Exception:
                        pass

        return os.path.abspath(out_path)
