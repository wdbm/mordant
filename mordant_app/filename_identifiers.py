"""
Mordant filename identifier generation and placement

Copyright (C) 2026 William Breaden Madden
SPDX-License-Identifier: GPL-3.0-or-later
"""

from datetime import datetime, timezone
from pathlib import Path
import uuid


UUID4T8_LENGTH = 8
UUID4T8_LETTERS = frozenset("abcdef")
UTC_TIMESTAMP_FORMAT = "%Y-%m-%dT%H%MZ"


def generate_utc_timestamp(now: datetime | None = None) -> str:
    """
    Return a minute-resolution UTC timestamp suitable for a filename.
    """
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("A timestamp source must include a time zone.")
    return current_time.astimezone(timezone.utc).strftime(UTC_TIMESTAMP_FORMAT)


def generate_uuid4t8() -> str:
    """
    Return a lowercase UUID4T8 containing at least one letter.
    """
    while True:
        identifier = str(uuid.uuid4())[:UUID4T8_LENGTH]
        if any(character in UUID4T8_LETTERS for character in identifier):
            return identifier


def replace_filename_basename(filename: str, identifier: str) -> str:
    """
    Replace filename basename with an identifier while preserving its suffix.
    """
    suffix = Path(filename).suffix
    return f"{identifier}{suffix}"


def prepend_filename_basename(filename: str, identifier: str) -> str:
    """
    Prepend an identifier to filename basename while preserving its suffix.
    """
    suffix = Path(filename).suffix
    basename = filename[:-len(suffix)] if suffix else filename
    separator = "_" if basename else ""
    return f"{identifier}{separator}{basename}{suffix}"
