"""FFmpeg split-screen video renderer for SplitReel."""

from __future__ import annotations

import pathlib

from .audio import run_ffmpeg

DEFAULT_GRADE = "eq=contrast=1.18:brightness=-0.08:saturation=0.78,colorbalance=gs=0.05:bs=0.07"


def render_video(
    meta: list[dict],
    audio_wav: pathlib.Path,
    broll_dir: pathlib.Path,
    art_dir: pathlib.Path,
    out_mp4: pathlib.Path,
    work_dir: pathlib.Path,
    width: int = 1280,
    height: int = 720,
    fps: int = 30,
    left_ratio: float = 0.62,
) -> pathlib.Path:
    """Render clean full-screen B-roll hook and split-screen chapters, then mux audio."""
    brolls = sorted(p for p in broll_dir.glob("*.mp4"))
    if not brolls:
        raise FileNotFoundError(f"No .mp4 B-roll clips found in {broll_dir}")

    seg_dir = work_dir / "video_segs"
    seg_dir.mkdir(parents=True, exist_ok=True)
    left_w = int(round(width * left_ratio / 2)) * 2
    right_w = width - left_w

    seg_files: list[pathlib.Path] = []
    for seg in meta:
        idx = seg["idx"]
        dur = float(seg["dur"])
        seg_mp4 = seg_dir / f"seg_{idx:02d}.mp4"
        broll = brolls[idx % len(brolls)]
        mode = seg.get("mode", "broll" if idx == 0 else "split")

        if mode == "broll" or not seg.get("image"):
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps={fps},{DEFAULT_GRADE},format=yuv420p"
            )
            run_ffmpeg([
                "-stream_loop", "-1", "-i", str(broll),
                "-t", f"{dur:.3f}", "-vf", vf, "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_mp4),
            ])
        else:
            art_path = art_dir / seg["image"]
            if not art_path.exists():
                raise FileNotFoundError(f"Artwork not found: {art_path}")
            fc = (
                f"[0:v]scale={left_w}:{height}:force_original_aspect_ratio=increase,crop={left_w}:{height},setsar=1[left];"
                f"[1:v]scale={right_w}:{height}:force_original_aspect_ratio=increase,crop={right_w}:{height},"
                f"fps={fps},{DEFAULT_GRADE},setsar=1[right];"
                "[left][right]hstack=inputs=2,format=yuv420p[out]"
            )
            run_ffmpeg([
                "-loop", "1", "-framerate", str(fps), "-i", str(art_path),
                "-stream_loop", "-1", "-i", str(broll),
                "-t", f"{dur:.3f}", "-filter_complex", fc, "-map", "[out]", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(seg_mp4),
            ])
        seg_files.append(seg_mp4)

    concat_txt = seg_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
    merged_v = work_dir / "video_only.mp4"
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged_v)])

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([
        "-i", str(merged_v), "-i", str(audio_wav),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4),
    ])
    return out_mp4
