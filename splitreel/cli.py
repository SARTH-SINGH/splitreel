"""Command-line interface for SplitReel."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from .audio import DEFAULT_TEMPO, DEFAULT_VOICE, format_timestamp, synthesize_segments
from .render import render_video


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="splitreel", description="Build clean split-screen explainer videos locally.")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="Render a video from a JSON script.")
    build.add_argument("script", type=pathlib.Path, help="Path to JSON script file.")
    build.add_argument("--broll-dir", type=pathlib.Path, required=True, help="Directory containing .mp4 B-roll clips.")
    build.add_argument("--art-dir", type=pathlib.Path, required=True, help="Directory containing chapter images.")
    build.add_argument("--out", type=pathlib.Path, required=True, help="Output .mp4 path.")
    build.add_argument("--work-dir", type=pathlib.Path, default=None, help="Optional temp working directory.")
    build.add_argument("--voice", default=DEFAULT_VOICE, help=f"edge-tts voice name (default: {DEFAULT_VOICE}).")
    build.add_argument("--tempo", type=float, default=DEFAULT_TEMPO, help=f"Pitch-preserving tempo (default: {DEFAULT_TEMPO}).")
    build.add_argument("--no-pad", action="store_true", help="Disable the subtle harmonic pad bed.")
    build.add_argument("--width", type=int, default=1280)
    build.add_argument("--height", type=int, default=720)
    build.add_argument("--fps", type=int, default=30)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build":
        segments = json.loads(args.script.read_text(encoding="utf-8"))
        work_dir = args.work_dir or (args.out.parent / f".{args.out.stem}_work")
        work_dir.mkdir(parents=True, exist_ok=True)
        audio_wav, meta = synthesize_segments(
            segments,
            work_dir=work_dir,
            voice=args.voice,
            tempo=args.tempo,
            add_pad=not args.no_pad,
        )
        chapters = "\n".join(
            f"{format_timestamp(s['t0'])} {s.get('chapter') or ('Chapter ' + str(s['idx'] + 1))}"
            for s in meta
        )
        (args.out.parent / "chapters.txt").write_text(chapters + "\n", encoding="utf-8")
        (args.out.parent / "timeline.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        out_mp4 = render_video(
            meta=meta,
            audio_wav=audio_wav,
            broll_dir=args.broll_dir,
            art_dir=args.art_dir,
            out_mp4=args.out,
            work_dir=work_dir,
            width=args.width,
            height=args.height,
            fps=args.fps,
        )
        print(f"Rendered: {out_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
