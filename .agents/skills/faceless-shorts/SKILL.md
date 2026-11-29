---
name: faceless-shorts
description: Autonomous faceless vertical video factory for YouTube Shorts, TikTok, and Instagram Reels (1080x1920, ~40s). Automatically scripts, animates, voices, captions, and scores vertical videos across three tracks - 100% TSX Remotion motion graphics (/make-short), Generative AI video models with locked characters (/make-ai-short), or Vox-style layered paper collages (/make-vox). Use when the user asks to create, build, or generate a faceless short, vertical video, TikTok, or Reel.
---

# Faceless Shorts Studio

An automated faceless short-video creation factory powered by Remotion, ElevenLabs, fal.ai, and FFmpeg.

## Core Production Tracks

| You say... | Track | Skill | Visuals |
|---|---|---|---|
| *"make a short about X"* (math, tech, chess, etc.) | **TSX** | `make-short` | 100% programmatic code with Remotion |
| *"make an AI video short with blue-man"* | **Generative** | `make-ai-short` | Generative video model (fal.ai Seedance) with locked character |
| *"make a vox-style short about coffee"* | **Collage** | `make-vox` | Vox-style documentary paper-collage with cutouts and camera pan |

## Supporting Capabilities

- **`suggest-sfx`**: Tasteful sound effects selection from local library (`media/library/sfx/`), audio cue planning (`sfx-plan.json`), and ducked mixing (`tools/mix_sfx.py`).
- **`vidtsx-2d-generator`**: Strict rules for authoring crash-proof 2D TSX Remotion components (frame-based math, monotonic interpolations, Easing.bezier).

## Universal Pipeline (Every Short)

1. **Script & Beat Contract (`script.md` + `beats.json`)**:
   - 6-beat viral structure: Hook (0–3.4s, frame 0 fully composed payoff) -> Setup -> Quiz (optional pause) -> Reveal -> Twist -> Seamless loop (last frame == frame 0).
   - No dated CTA outros ("like and subscribe"). The visual loop back into the hook *is* the ending.
2. **Visual Production**:
   - TSX composition in `remotion/src/shots/short-N/`, `ai-N/`, or `vox-N/`.
3. **Phone-Scale Frame QA**:
   - Render preview stills with `node scripts/frames.mjs <ShotName> <boundary-frames> --scale=0.5`.
   - Inspect stills to verify mobile safe areas (no text blocked by UI overlays).
4. **Voice & Word-Synced Captions**:
   - Run `python tools/gen_voice.py --beats <beats.json> --emit-ts <shot>/vo.gen.ts`.
   - Uses ElevenLabs word timestamps to highlight text on exact spoken words.
5. **Sound Design & Audition**:
   - Plan cues in `sfx-plan.json` and mix via `python tools/mix_sfx.py`.
6. **Final Render**:
   - Export 1080x1920 MP4 via Remotion and mux audio with FFmpeg.

## Environment & Keys

Configure `.env` in the project root:
- `ELEVENLABS_API_KEY`: Voiceover and sound effect generation.
- `FAL_KEY`: AI image/video generation (generative track).
- `GEMINI_API_KEY`: AI image generation (optional alternative).
