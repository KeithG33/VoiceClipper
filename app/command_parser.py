"""Speech command parsing utilities."""

from __future__ import annotations

import re
from typing import Optional, TypedDict


class Command(TypedDict):
    action: str
    seconds: int


SIMPLE_CLIP_PATTERN = re.compile(r"\bclip (?:it|that)\b", re.IGNORECASE)
WINDOW_PATTERN = re.compile(
    r"clip(?: the)? last (?P<seconds>\d{1,3})(?:\s?(?:seconds|second|secs|sec)?)",
    re.IGNORECASE,
)


def parse_command(transcript_window: str, default_seconds: int) -> Optional[Command]:
    """Parse the latest transcript window for a supported command."""
    text = transcript_window.lower().strip()
    if not text:
        return None

    match = WINDOW_PATTERN.search(text)
    if match:
        seconds = int(match.group("seconds"))
        if seconds <= 0:
            return None
        return Command(action="clip", seconds=seconds)

    if SIMPLE_CLIP_PATTERN.search(text):
        return Command(action="clip", seconds=default_seconds)

    return None
