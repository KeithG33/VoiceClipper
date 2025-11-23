"""RTMP buffer and clip creation utilities."""

from __future__ import annotations

import logging
import math
import subprocess
import tempfile
import time
from pathlib import Path
from typing import List

from .config import AppConfig

LOGGER = logging.getLogger(__name__)


class SegmentBuffer:
    """Maintain a rolling segment buffer via FFmpeg."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.segment_seconds = config.segment_seconds
        self.process: subprocess.Popen | None = None
        self.segment_pattern = config.buffer_dir / "segment_%05d.ts"
        self.keep_segments = math.ceil(
            config.max_buffer_seconds / self.segment_seconds
        ) + 2
        self._cleanup_all_segments()

    def _cleanup_all_segments(self) -> None:
        """Remove all existing segment files from buffer directory."""
        for segment in self.config.buffer_dir.glob("segment_*.ts"):
            try:
                segment.unlink()
                LOGGER.debug("Cleaned up old segment: %s", segment)
            except FileNotFoundError:
                pass

    def start(self) -> None:
        if self.process and self.process.poll() is None:
            return

        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-fflags",
            "nobuffer",
            "-rtbufsize",
            "150M",
            "-i",
            self.config.rtmp_url,
            "-c",
            "copy",
            "-f",
            "segment",
            "-segment_time",
            str(self.segment_seconds),
            "-segment_format",
            "mpegts",
            "-reset_timestamps",
            "1",
            str(self.segment_pattern),
        ]

        LOGGER.info("Starting FFmpeg buffer: %s", " ".join(cmd))
        self.process = subprocess.Popen(cmd)

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self._cleanup_all_segments()

    def list_segments(self) -> List[Path]:
        segments = sorted(self.config.buffer_dir.glob("segment_*.ts"))
        if len(segments) > self.keep_segments:
            for path in segments[:-self.keep_segments]:
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
            segments = segments[-self.keep_segments :]
        return segments

    def segments_for_window(self, seconds: int) -> List[Path]:
        segments = self.list_segments()
        if not segments:
            return []

        needed = math.ceil(seconds / self.segment_seconds) + 1
        return segments[-needed:]


class ClipManager:
    """Handle clip creation requests."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.segment_buffer = SegmentBuffer(config)
        self.segment_buffer.start()

    def shutdown(self) -> None:
        self.segment_buffer.stop()

    def create_clip(self, seconds: int) -> Path:
        segments = self.segment_buffer.segments_for_window(seconds)
        if not segments:
            raise RuntimeError("No buffered video available yet.")

        total_duration_est = len(segments) * self.config.segment_seconds
        output_name = f"clip_{int(time.time())}.mp4"
        output_path = self.config.clip_output_dir / output_name
        intermediate_path = self.config.buffer_dir / f"combined_{int(time.time())}.ts"

        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as handle:
            for segment in segments:
                handle.write(f"file '{segment.resolve().as_posix()}'\n")
            concat_list = Path(handle.name)

        concat_cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(intermediate_path),
        ]
        LOGGER.info("Combining segments: %s", " ".join(concat_cmd))
        subprocess.run(concat_cmd, check=True)

        start_offset = max(total_duration_est - seconds, 0)
        trim_cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            str(start_offset),
            "-i",
            str(intermediate_path),
            "-t",
            str(seconds),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        LOGGER.info("Creating clip: %s", " ".join(trim_cmd))
        subprocess.run(trim_cmd, check=True)

        for temp_path in (concat_list, intermediate_path):
            try:
                temp_path.unlink(missing_ok=True)
            except PermissionError:
                LOGGER.warning("Could not delete temp file immediately: %s", temp_path)

        LOGGER.info("Clip saved to %s", output_path)
        return output_path
