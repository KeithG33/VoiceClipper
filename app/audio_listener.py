"""Microphone listener that feeds speech recognition and command parsing."""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
from collections import deque
from typing import Callable, Deque, Tuple

import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

from .config import AppConfig

LOGGER = logging.getLogger(__name__)


class MicrophoneListener:
    """Capture microphone audio and push transcript windows to a callback."""

    def __init__(self, config: AppConfig, on_transcript: Callable[[str], bool]):
        if not config.vosk_model_path or not config.vosk_model_path.exists():
            raise RuntimeError(
                "VOSK_MODEL_PATH is not set or does not point to a valid model directory."
            )

        self.config = config
        self.on_transcript = on_transcript
        self.sample_rate = 16000
        self.block_size = 4000  # ~0.25s per chunk for lower latency
        self.audio_queue: "queue.Queue[bytes]" = queue.Queue()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.transcript_window: Deque[Tuple[float, str]] = deque()
        self.last_partial: str = ""
        self.last_partial_time: float = 0.0
        self.last_audio_time: float = 0.0
        self.last_emitted: str = ""

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=3)

    def _run(self) -> None:
        SetLogLevel(0)
        model = Model(str(self.config.vosk_model_path))
        recognizer = KaldiRecognizer(model, self.sample_rate)
        recognizer.SetWords(True)
        recognizer.SetPartialWords(True)

        def audio_callback(indata, frames, time_info, status):  # type: ignore[override]
            if status:
                LOGGER.warning("Audio callback status: %s", status)
            self.audio_queue.put(bytes(indata))

        with sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=self.block_size,
            dtype="int16",
            channels=1,
            callback=audio_callback,
        ):
            LOGGER.info("Listening for microphone commands...")
            while not self.stop_event.is_set():
                try:
                    data = self.audio_queue.get(timeout=0.2)
                except queue.Empty:
                    self._flush_partial_if_idle()
                    continue

                now = time.time()
                self.last_audio_time = now

                if recognizer.AcceptWaveform(data):
                    result = json.loads(recognizer.Result())
                    text = result.get("text", "").strip()
                    if text:
                        self._emit_text(text)
                    self.last_partial = ""
                    self.last_partial_time = 0.0
                else:
                    partial = json.loads(recognizer.PartialResult())
                    partial_text = partial.get("partial", "").strip()
                    if partial_text:
                        self.last_partial = partial_text
                        self.last_partial_time = now
                        LOGGER.debug("Partial transcript: %s", partial_text)
                    self._flush_partial_if_idle()

    def _flush_partial_if_idle(self) -> None:
        """Emit the latest partial when no audio has arrived for a short window."""
        if not self.last_partial:
            return
        idle_time = time.time() - max(self.last_audio_time, self.last_partial_time)
        if idle_time >= self.config.partial_flush_seconds:
            self._emit_text(self.last_partial)
            self.last_partial = ""
            self.last_partial_time = 0.0

    def _emit_text(self, text: str) -> None:
        if text == self.last_emitted:
            return
        LOGGER.info("Transcript: %s", text)
        now = time.time()
        self.transcript_window.append((now, text))
        self._trim_window(now)
        combined = " ".join(chunk for _, chunk in self.transcript_window)
        if self.on_transcript(combined):
            self.transcript_window.clear()
        self.last_emitted = text

    def _trim_window(self, current_time: float) -> None:
        limit = self.config.transcript_window_seconds
        while self.transcript_window and current_time - self.transcript_window[0][0] > limit:
            self.transcript_window.popleft()
