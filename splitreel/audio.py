"""Audio synthesis and mastering helpers for SplitReel."""

from __future__ import annotations

import asyncio
import pathlib
import subprocess

import edge_tts
import numpy as np
import soundfile as sf

DEFAULT_VOICE = "en-IN-PrabhatNeural"
DEFAULT_TEMPO = 1.18
SAMPLE_RATE = 48000


def run_ffmpeg(args: list[str]) -> None:
    res = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{res.stderr}")


def split_text_chunks(text: str, max_chars: int = 280) -> list[str]:
    """Split a paragraph into clean sentence-bounded chunks for reliable TTS synthesis."""
    normalized = text.replace("? ", "?|").replace(". ", ".|").replace("! ", "!|")
    sentences = [s.strip() for s in normalized.split("|") if s.strip()]
    chunks: list[str] = []
    buf = ""
    for sentence in sentences:
        if len(buf) + len(sentence) < max_chars:
            buf = f"{buf} {sentence}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = sentence
    if buf:
        chunks.append(buf)
    return chunks


def format_timestamp(seconds: float) -> str:
    """Format seconds as M:SS or H:MM:SS for YouTube chapters."""
    total = max(0, int(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def build_ambient_pad(n_samples: int, sr: int = SAMPLE_RATE, gain: float = 0.016) -> np.ndarray:
    """Generate a subtle noise-free D-minor harmonic pad bed."""
    if n_samples <= 0:
        return np.zeros(0, dtype="float32")
    t = np.arange(n_samples, dtype="float32") / sr
    swell = 0.75 + 0.25 * np.sin(2 * np.pi * 0.06 * t)
    pad = (gain * np.sin(2 * np.pi * 73.42 * t) + (gain * 0.6) * np.sin(2 * np.pi * 110.0 * t)) * swell
    fade_in = min(int(1.0 * sr), n_samples // 4)
    fade_out = min(int(1.8 * sr), n_samples // 4)
    if fade_in > 0:
        pad[:fade_in] *= np.linspace(0, 1, fade_in, dtype="float32")
    if fade_out > 0:
        pad[-fade_out:] *= np.linspace(1, 0, fade_out, dtype="float32")
    return pad.astype("float32")


def safe_headroom_mix(voice: np.ndarray, bed: np.ndarray, voice_peak: float = 0.72, mix_ceiling: float = 0.78) -> np.ndarray:
    """Normalize voice cleanly and cap combined mix peak to prevent AAC inter-sample clipping."""
    out = voice.astype("float32").copy()
    vp = float(np.max(np.abs(out))) if out.size else 0.0
    if vp > 1e-6:
        out *= voice_peak / vp
    mix = out + bed[: len(out)]
    mp = float(np.max(np.abs(mix))) if mix.size else 0.0
    if mp > mix_ceiling:
        mix *= mix_ceiling / mp
    return mix.astype("float32")


async def _synth_edge(text: str, voice: str, out_mp3: pathlib.Path, retries: int = 6) -> None:
    if out_mp3.exists() and out_mp3.stat().st_size > 1000:
        return
    for attempt in range(retries):
        try:
            await asyncio.sleep(0.8)
            comm = edge_tts.Communicate(text, voice=voice)
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                return
        except Exception:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(1.5 + attempt)


def synthesize_segments(
    segments: list[dict],
    work_dir: pathlib.Path,
    voice: str = DEFAULT_VOICE,
    tempo: float = DEFAULT_TEMPO,
    add_pad: bool = True,
) -> tuple[pathlib.Path, list[dict]]:
    """Synthesize all script segments, write final_mix.wav, and return timing metadata."""
    raw_dir = work_dir / "raw_audio"
    raw_dir.mkdir(parents=True, exist_ok=True)
    voice_parts: list[np.ndarray] = []
    meta: list[dict] = []
    cursor = 0.0

    for idx, seg in enumerate(segments):
        chunks = split_text_chunks(seg["text"])
        seg_audio: list[np.ndarray] = []
        for j, chunk in enumerate(chunks):
            mp3_p = raw_dir / f"s{idx:02d}_c{j:02d}.mp3"
            wav_p = raw_dir / f"s{idx:02d}_c{j:02d}.wav"
            asyncio.run(_synth_edge(chunk, voice, mp3_p))
            af = (
                f"atempo={tempo},"
                "highpass=f=80,"
                "equalizer=f=160:width_type=q:width=1.2:g=1.5,"
                "equalizer=f=3200:width_type=q:width=1.2:g=1.8,"
                "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-45dB:"
                "stop_periods=-1:stop_duration=0.18:stop_threshold=-44dB"
            )
            run_ffmpeg(["-i", str(mp3_p), "-af", af, "-ar", str(SAMPLE_RATE), "-ac", "1", str(wav_p)])
            data, _ = sf.read(str(wav_p), dtype="float32")
            fade_n = min(int(0.015 * SAMPLE_RATE), len(data) // 4)
            if fade_n > 0:
                data[:fade_n] *= np.linspace(0, 1, fade_n, dtype="float32")
                data[-fade_n:] *= np.linspace(1, 0, fade_n, dtype="float32")
            seg_audio.append(data)
            seg_audio.append(np.zeros(int(0.18 * SAMPLE_RATE), dtype="float32"))

        combined = np.concatenate(seg_audio)
        gap_s = 0.60 if idx == len(segments) - 1 else 0.28
        combined = np.concatenate([combined, np.zeros(int(gap_s * SAMPLE_RATE), dtype="float32")])
        dur = len(combined) / SAMPLE_RATE
        meta.append({
            **seg,
            "idx": idx,
            "t0": round(cursor, 3),
            "t1": round(cursor + dur, 3),
            "dur": round(dur, 3),
        })
        cursor += dur
        voice_parts.append(combined)

    voice_full = np.concatenate(voice_parts)
    bed = build_ambient_pad(len(voice_full)) if add_pad else np.zeros_like(voice_full)
    final_mix = safe_headroom_mix(voice_full, bed)
    out_wav = work_dir / "final_mix.wav"
    sf.write(str(out_wav), final_mix, SAMPLE_RATE)
    return out_wav, meta
