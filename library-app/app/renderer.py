"""Pluggable voice rendering interface and CPU-safe stub WAV renderer."""

from __future__ import annotations

import hashlib
import io
import math
import struct
import wave
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RenderResult:
    audio_bytes: bytes
    content_type: str
    duration_seconds: float
    sha256_hash: str
    renderer_name: str
    is_stub: bool


class VoiceRenderer(ABC):
    """Abstract interface for voice rendering backends."""

    name: str = "abstract"
    is_stub: bool = False

    @abstractmethod
    def render(
        self,
        script_text: str,
        voice_id: str,
        language_code: str,
        base_pitch_hz: float = 190.0,
    ) -> RenderResult:
        """Render text into audio bytes and return duration + integrity hash."""


class StubWavRenderer(VoiceRenderer):
    """Deterministic CPU-only stub renderer producing a playable WAV file.

    Generates gentle speech-cadence harmonic pulses whose duration scales with
    word count (~150 words/minute, minimum 2.0 seconds) so minute-deduction,
    playback, and SHA-256 licence hashing work end-to-end without GPU models.
    """

    name = "stub-wav-v1"
    is_stub = True

    def render(
        self,
        script_text: str,
        voice_id: str,
        language_code: str,
        base_pitch_hz: float = 190.0,
    ) -> RenderResult:
        words = [w for w in script_text.strip().split() if w]
        word_count = max(1, len(words))
        # Estimate spoken duration at ~150 words/minute, bounded for fast prototype rendering
        duration_seconds = round(max(2.0, min(120.0, (word_count / 150.0) * 60.0)), 2)

        sample_rate = 16000
        # Cap actual synthesized WAV length at 12s for snappy prototype I/O while
        # preserving realistic billed duration_seconds for long scripts.
        synth_seconds = min(duration_seconds, 12.0)
        num_samples = int(sample_rate * synth_seconds)

        # Deterministic voice timbre offset from voice_id
        seed_int = int(hashlib.sha256(voice_id.encode("utf-8")).hexdigest()[:6], 16)
        pitch = base_pitch_hz + (seed_int % 55)

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)

            frames = bytearray()
            syllable_rate = 4.2  # Hz cadence envelope
            for i in range(num_samples):
                t = i / sample_rate
                # Gentle speech-like amplitude envelope with short pauses
                env = 0.5 + 0.5 * math.sin(2 * math.pi * syllable_rate * t)
                fade = min(1.0, t / 0.08, (synth_seconds - t) / 0.08)
                freq = pitch * (1.0 + 0.06 * math.sin(2 * math.pi * 1.3 * t))
                sample = (
                    0.55 * math.sin(2 * math.pi * freq * t)
                    + 0.25 * math.sin(2 * math.pi * freq * 2.0 * t)
                    + 0.12 * math.sin(2 * math.pi * freq * 3.0 * t)
                )
                val = int(max(-32767, min(32767, sample * env * fade * 12000)))
                frames += struct.pack("<h", val)
            wf.writeframes(bytes(frames))

        audio_bytes = buf.getvalue()
        sha = hashlib.sha256(audio_bytes).hexdigest()
        return RenderResult(
            audio_bytes=audio_bytes,
            content_type="audio/wav",
            duration_seconds=duration_seconds,
            sha256_hash=sha,
            renderer_name=self.name,
            is_stub=True,
        )


def get_renderer(backend: str = "stub") -> VoiceRenderer:
    """Factory returning the configured renderer implementation."""
    if backend == "stub":
        return StubWavRenderer()
    raise ValueError(f"Unsupported renderer backend: {backend!r}")


def ensure_sample_wav(
    audio_dir: Path,
    voice_id: str,
    sample_phrase: str,
    language_code: str,
    base_pitch_hz: float,
) -> tuple[Path, str, float]:
    """Ensure an example preview WAV exists on disk for a seeded voice."""
    samples_dir = audio_dir / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)
    wav_path = samples_dir / f"{voice_id}.wav"
    renderer = StubWavRenderer()
    if not wav_path.exists():
        res = renderer.render(
            script_text=sample_phrase,
            voice_id=voice_id,
            language_code=language_code,
            base_pitch_hz=base_pitch_hz,
        )
        wav_path.write_bytes(res.audio_bytes)
        return wav_path, res.sha256_hash, res.duration_seconds
    raw = wav_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    with wave.open(io.BytesIO(raw), "rb") as wf:
        dur = round(wf.getnframes() / float(wf.getframerate()), 2)
    return wav_path, sha, dur
