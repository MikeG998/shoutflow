"""Transcription history manager — stores recent transcriptions with timestamps."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from shoutflow.utils.logger import log


class HistoryEntry:
    """A single transcription history entry."""

    def __init__(self, text: str, timestamp: str, tone: str = "general"):
        self.text = text
        self.timestamp = timestamp
        self.tone = tone

    def to_dict(self) -> dict:
        return {"text": self.text, "timestamp": self.timestamp, "tone": self.tone}

    @classmethod
    def from_dict(cls, data: dict) -> "HistoryEntry":
        return cls(
            text=data.get("text", ""),
            timestamp=data.get("timestamp", ""),
            tone=data.get("tone", "general"),
        )


class HistoryManager:
    """Manages a rolling log of recent transcriptions, persisted to disk.

    Keeps the most recent *max_entries* items (default 50).
    """

    def __init__(self, data_dir: Path, max_entries: int = 50):
        self._path = data_dir / "history.json"
        self._max = max_entries
        self._entries: list[HistoryEntry] = self._load()

    # ── persistence ─────────────────────────────────────────────────

    def _load(self) -> list[HistoryEntry]:
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    entries = [HistoryEntry.from_dict(d) for d in data]
                    log.info("Loaded %d history entries", len(entries))
                    return entries[-self._max :]
            except Exception as e:
                log.warning("Failed to load history: %s", e)
        return []

    def _save(self):
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump([e.to_dict() for e in self._entries], f, indent=2)
        except Exception as e:
            log.error("Failed to save history: %s", e)

    # ── public API ──────────────────────────────────────────────────

    def add(self, text: str, tone: str = "general"):
        """Record a new transcription."""
        entry = HistoryEntry(
            text=text,
            timestamp=datetime.now().isoformat(),
            tone=tone,
        )
        self._entries.append(entry)
        # Trim to max
        if len(self._entries) > self._max:
            self._entries = self._entries[-self._max :]
        self._save()
        log.info("History: added entry (%d total)", len(self._entries))

    @property
    def entries(self) -> list[HistoryEntry]:
        """Most-recent-last list of all entries."""
        return list(self._entries)

    def clear(self):
        """Remove all history."""
        self._entries.clear()
        self._save()
        log.info("History cleared")
