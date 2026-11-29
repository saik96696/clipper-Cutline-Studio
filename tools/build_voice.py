#!/usr/bin/env python3
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEATS_PATH = os.path.join(ROOT, "shorts", "short-13-flight", "beats.json")
VOICE_DIR = os.path.join(ROOT, "shorts", "short-13-flight", "voice")
OUT_WAV = os.path.join(VOICE_DIR, "voice.wav")
INPUT_MP4 = os.path.join(ROOT, "remotion", "out", "Short13Flight.mp4")
OUTPUT_VOICED = os.path.join(ROOT, "remotion", "out", "Short13Flight-voiced.mp4")

os.makedirs(VOICE_DIR, exist_ok=True)

with open(BEATS_PATH, "r", encoding="utf-8") as f:
    beats = json.load(f)

vo_lines = beats["vo"]
total_dur = beats["format"]["durationSec"]

print(f"Generating voice lines for {len(vo_lines)} beats...")

clip_files = []
for i, line in enumerate(vo_lines):
    text = line["text"]
    start = line["start"]
    clip_aiff = os.path.join(VOICE_DIR, f"line_{i:02d}.aiff")
    clip_wav = os.path.join(VOICE_DIR, f"line_{i:02d}.wav")
    
    # Generate speech with macOS say (Samantha)
    cmd = ["say", "-v", "Samantha", "-r", "175", text, "-o", clip_aiff]
    subprocess.run(cmd, check=True)
    
    # Convert to 44.1kHz wav
    subprocess.run(["ffmpeg", "-y", "-i", clip_aiff, "-ar", "44100", "-ac", "2", clip_wav],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    clip_files.append((clip_wav, start))

# Build composite audio with adelay and amix
filter_complex = []
inputs = []
for idx, (wav_path, start_s) in enumerate(clip_files):
    inputs.extend(["-i", wav_path])
    delay_ms = int(start_s * 1000)
    filter_complex.append(f"[{idx}:a]adelay={delay_ms}|{delay_ms}[a{idx}];")

mix_inputs = "".join(f"[a{i}]" for i in range(len(clip_files)))
filter_complex.append(f"{mix_inputs}amix=inputs={len(clip_files)}:normalize=0[outa]")

filter_str = "".join(filter_complex)

cmd_mix = [
    "ffmpeg", "-y", *inputs,
    "-filter_complex", filter_str,
    "-map", "[outa]",
    "-t", str(total_dur),
    OUT_WAV
]
subprocess.run(cmd_mix, check=True)
print(f"Generated {OUT_WAV}")

# Mux with video
cmd_mux = [
    "ffmpeg", "-y",
    "-i", INPUT_MP4,
    "-i", OUT_WAV,
    "-map", "0:v",
    "-map", "1:a",
    "-c:v", "copy",
    "-c:a", "aac",
    "-b:a", "192k",
    "-t", str(total_dur),
    OUTPUT_VOICED
]
subprocess.run(cmd_mux, check=True)
print(f"Muxed {OUTPUT_VOICED}")
