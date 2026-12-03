"""Authored voice durations inform presentation; playback never controls the room."""
from functools import lru_cache
import json
from math import ceil
from pathlib import Path


@lru_cache(maxsize=1)
def voice_durations():
    path = Path(__file__).resolve().parents[2] / 'static/audio/auction/manifest.json'
    durations = {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        for line in data['lines']:
            milliseconds = ceil(line['seconds'] * 1000) + 250
            if not 0 < milliseconds <= 15000:
                raise ValueError('Voice clip exceeds the authored presentation limit')
            durations[line['text']] = max(durations.get(line['text'], 0), milliseconds)
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        # Optional presentation assets must not prevent the shared auction.
        return {}
    return durations


def reading_ms(text):
    if not text:
        return 0
    return max(min(6000, max(4000, 1000 + len(text.split()) * 300)), voice_durations().get(text, 0))


def unsold_reading_ms(text):
    """Short closing remarks still reserve their full recording and caption time."""
    return max(min(6000, max(2500, 500 + len(text.split()) * 300)),
               voice_durations().get(text, 0))
