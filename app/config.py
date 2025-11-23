"""Application configuration utilities."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_VOSK_MODEL_DIR = Path("models/vosk-model-small-en-us-0.15")


@dataclass
class AppConfig:
    """Runtime configuration for the VoiceClipper app."""

    default_clip_seconds: int = 10
    max_buffer_seconds: int = 60
    segment_seconds: int = 2
    rtmp_url: str = "rtmp://localhost:1935/live/stream"
    clip_output_dir: Path = Path("clips")
    buffer_dir: Path = Path("buffer")
    vosk_model_path: Path | None = None
    transcript_window_seconds: int = 10
    partial_flush_seconds: float = 0.8


def _env_int(var_name: str, default: int) -> int:
    value = os.getenv(var_name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(var_name: str, default: float) -> float:
    value = os.getenv(var_name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def load_config() -> AppConfig:
    """Load configuration values from the environment and .env (if present)."""
    load_dotenv()

    vosk_env = os.getenv("VOSK_MODEL_PATH")
    if vosk_env:
        vosk_model_path = Path(vosk_env).expanduser()
    elif DEFAULT_VOSK_MODEL_DIR.exists():
        vosk_model_path = DEFAULT_VOSK_MODEL_DIR
    else:
        vosk_model_path = None

    config = AppConfig(
        default_clip_seconds=_env_int("DEFAULT_CLIP_SECONDS", 20),
        max_buffer_seconds=_env_int("MAX_BUFFER_SECONDS", 120),
        segment_seconds=_env_int("SEGMENT_SECONDS", 2),
        rtmp_url=os.getenv("RTMP_URL", "rtmp://localhost:1935/live/stream"),
        clip_output_dir=Path(os.getenv("CLIP_OUTPUT_DIR", "clips")),
        buffer_dir=Path(os.getenv("BUFFER_DIR", "buffer")),
        vosk_model_path=vosk_model_path,
        transcript_window_seconds=_env_int("TRANSCRIPT_WINDOW_SECONDS", 10),
        partial_flush_seconds=_env_float("PARTIAL_FLUSH_SECONDS", 0.8),
    )

    config.clip_output_dir.mkdir(parents=True, exist_ok=True)
    config.buffer_dir.mkdir(parents=True, exist_ok=True)

    return config
