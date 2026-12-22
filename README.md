# SplitReel

A lightweight, **zero-API-key** Python CLI that turns a JSON script, local artwork, and stock B-roll `.mp4` clips into clean split-screen explainer videos with crisp `edge-tts` narration, safe audio headroom, and auto-generated YouTube chapter timestamps.

## Features

- **Clean Split-Screen Layout**: Opening hook uses full-screen dark-graded moving B-roll; body chapters render flush edge-to-edge split-screen (62% artwork left, 38% looping B-roll right) with zero HUD clutter.
- **Zero-Crackle Audio Pipeline**: Synthesizes speech via `edge-tts`, applies gentle pitch-preserving tempo control (`atempo`) and presence EQ, trims dead pauses, and enforces strict peak headroom (`<= 0.78`) before AAC encoding.
- **Auto Chapter Timestamps**: Writes `chapters.txt` and `timeline.json` aligned to exact rendered segment durations.
- **No API Keys Required**: Runs completely locally using `ffmpeg` and `edge-tts`.

## Prerequisites

- Python `>= 3.10`
- `ffmpeg` on your `PATH`

## Install

```bash
pip install -e .
```

## Quick Start

```bash
splitreel build examples/demo_script.json \
  --broll-dir ./broll \
  --art-dir ./art \
  --out ./out/video.mp4 \
  --voice en-IN-PrabhatNeural \
  --tempo 1.18
```

## Script Schema

```json
[
  {
    "chapter": "HOOK",
    "mode": "broll",
    "text": "Opening hook narration played over full-screen moving B-roll."
  },
  {
    "chapter": "CHAPTER 1",
    "mode": "split",
    "image": "scene_01.jpg",
    "text": "Main chapter narration played over split-screen art and B-roll."
  }
]
```

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT
