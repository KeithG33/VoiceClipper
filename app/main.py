"""Entry point for the VoiceClipper MVP application."""

from __future__ import annotations

import logging
import threading
import time

from .audio_listener import MicrophoneListener
from .clip_manager import ClipManager
from .command_parser import parse_command
from .config import AppConfig, load_config

LOGGER = logging.getLogger(__name__)


class VoiceClipperApp:
    """High-level application orchestrator."""

    def __init__(self, config: AppConfig):
        self.config = config
        self.clip_manager = ClipManager(config)
        self.listener = MicrophoneListener(config, self._handle_transcript)
        self.cooldown_seconds = 2
        self.last_trigger_time = 0.0
        self.lock = threading.Lock()

    def start(self) -> None:
        self.listener.start()
        LOGGER.info("VoiceClipper ready. Say 'clip that' while streaming.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            LOGGER.info("Stopping VoiceClipper...")
        finally:
            self.listener.stop()
            self.clip_manager.shutdown()

    def _handle_transcript(self, transcript_window: str) -> bool:
        command = parse_command(transcript_window, self.config.default_clip_seconds)
        if not command:
            return False

        if command["action"] != "clip":
            return False

        with self.lock:
            now = time.time()
            if now - self.last_trigger_time < self.cooldown_seconds:
                LOGGER.debug("Command ignored due to cooldown.")
                return True
            self.last_trigger_time = now

        seconds = command["seconds"]
        LOGGER.info("Command detected: clip last %s seconds", seconds)
        threading.Thread(
            target=self._create_clip_safe, args=(seconds,), daemon=True
        ).start()
        return True

    def _create_clip_safe(self, seconds: int) -> None:
        try:
            path = self.clip_manager.create_clip(seconds)
            LOGGER.info("Clip created: %s", path)
        except Exception as exc:  # pylint: disable=broad-except
            LOGGER.error("Failed to create clip: %s", exc, exc_info=True)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    config = load_config()
    LOGGER.info("Loaded configuration: %s", config)
    app = VoiceClipperApp(config)
    app.start()


if __name__ == "__main__":
    main()
