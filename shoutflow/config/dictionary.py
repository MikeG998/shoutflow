"""Personal dictionary manager for custom words and names."""

import json
from pathlib import Path
from typing import Optional

from shoutflow.utils.logger import log


class DictionaryManager:
    """Manages a personal dictionary of custom words/names.

    Words in the dictionary are passed to both Whisper (as a prompt hint)
    and GPT (in the system prompt) to improve recognition accuracy.
    """

    def __init__(self, data_dir: Path):
        self._path = data_dir / "dictionary.json"
        self._words: list[str] = self._load()

    def _load(self) -> list[str]:
        """Load dictionary from disk."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    log.info("Loaded %d dictionary words", len(data))
                    return data
            except Exception as e:
                log.warning("Failed to load dictionary: %s", e)
        return []

    def _save(self):
        """Persist dictionary to disk."""
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                json.dump(self._words, f, indent=2)
        except Exception as e:
            log.error("Failed to save dictionary: %s", e)

    @property
    def words(self) -> list[str]:
        """Get all dictionary words."""
        return list(self._words)

    def add(self, word: str):
        """Add a word to the dictionary."""
        word = word.strip()
        if word and word not in self._words:
            self._words.append(word)
            self._save()
            log.info("Added '%s' to dictionary", word)

    def remove(self, word: str):
        """Remove a word from the dictionary."""
        if word in self._words:
            self._words.remove(word)
            self._save()
            log.info("Removed '%s' from dictionary", word)

    def get_whisper_prompt(self) -> Optional[str]:
        """Get a prompt string for Whisper API to hint at custom words.

        Whisper uses the prompt to bias transcription toward these spellings.
        """
        if not self._words:
            return None
        return ", ".join(self._words)
