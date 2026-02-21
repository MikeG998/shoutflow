"""GPT post-processing for cleaning up transcriptions."""

from typing import Optional

from openai import OpenAI

from shoutflow.ai.prompts import get_prompt_for_context
from shoutflow.utils.logger import log


class PostProcessor:
    """Sends raw transcription through GPT for cleanup and formatting."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def process(
        self,
        raw_text: str,
        tone: str = "general",
        custom_words: Optional[list[str]] = None,
        snippet_map: Optional[dict[str, str]] = None,
    ) -> str:
        """Process raw transcription through GPT for cleanup.

        Args:
            raw_text: Raw text from Whisper
            tone: Context tone ("developer", "casual", "professional", "general")
            custom_words: Personal dictionary words for spelling hints
            snippet_map: Dict of trigger words -> expansion text

        Returns:
            Cleaned, formatted text
        """
        if not raw_text or not raw_text.strip():
            return ""

        system_prompt = get_prompt_for_context(tone, custom_words)

        # Add snippet awareness if snippets exist
        if snippet_map:
            snippet_lines = [f'  "{k}" -> "{v}"' for k, v in snippet_map.items()]
            snippet_text = "\n".join(snippet_lines)
            system_prompt += (
                f"\n\nThe user has voice snippets. If the transcription contains "
                f"EXACTLY one of these trigger phrases (case-insensitive), replace "
                f"the ENTIRE output with the corresponding expansion:\n{snippet_text}"
            )

        try:
            log.info("Post-processing with %s (tone=%s)...", self._model, tone)
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": raw_text},
                ],
                temperature=0.1,  # Low temperature for faithful transcription cleanup
                max_tokens=4096,
            )

            result = response.choices[0].message.content or ""
            result = result.strip()
            log.info("Post-processed: '%s'", result[:100])
            return result

        except Exception as e:
            log.error("GPT post-processing error: %s. Returning raw text.", e)
            return raw_text
