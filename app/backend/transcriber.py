"""
Transcriber Module
Provides audio transcription for local video/audio uploads.
Stub implementation for Phase 2; Phase 5.1 adds faster-whisper integration.
"""

import os
from typing import List, Dict, Any


def transcribe(video_path: str, language: str = "te") -> List[Dict[str, Any]]:
    """
    Transcribe speech from a local video file.
    Returns a list of subtitle segments: [{'start': float, 'end': float, 'text': str, 'words': list}].
    Returns empty list if no speech or transcriber is not installed.
    """
    if not os.path.exists(video_path):
        return []
    # Phase 5.1 integrates faster-whisper. Currently returns empty list for raw uploads.
    return []
