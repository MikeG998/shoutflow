"""OpenAI Whisper API integration for speech-to-text."""

import io
from typing import Optional

from openai import OpenAI

from shoutflow.utils.logger import log


class Transcriber:
    """Sends audio to OpenAI Whisper API and returns transcribed text."""

    def __init__(self, api_key: str, model: str = "whisper-1"):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def transcribe(
        self,
        audio_bytes: bytes,
        language: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> str:
        """Transcribe audio bytes using OpenAI Whisper API.

        Args:
            audio_bytes: WAV file bytes
            language: Optional ISO-639-1 language code (e.g. "en"). Auto-detected if None.
            prompt: Optional prompt to guide Whisper (helps with custom words/names)

        Returns:
            Transcribed text string, or empty string on failure
        """
        try:
            audio_file = io.BytesIO(audio_bytes)
            audio_file.name = "recording.wav"

            kwargs = {
                "model": self._model,
                "file": audio_file,
                "response_format": "text",
            }
            if language:
                kwargs["language"] = language
            if prompt:
                kwargs["prompt"] = prompt

            log.info("Sending audio to Whisper API (%d bytes)...", len(audio_bytes))
            result = self._client.audio.transcriptions.create(**kwargs)

            text = result.strip() if isinstance(result, str) else str(result).strip()
            log.info("Whisper transcription: '%s'", text[:100])
            return text

        except Exception as e:
            log.error("Whisper API error: %s", e)
            return ""
