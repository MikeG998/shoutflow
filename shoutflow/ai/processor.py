"""GPT post-processing for cleaning up transcriptions."""

from typing import Optional

from openai import OpenAI

from shoutflow.ai.prompts import get_prompt_for_context, get_style_prompt
from shoutflow.utils.logger import log


class PostProcessor:
    """Sends raw transcription through GPT for cleanup and formatting."""

    def __init__(self, api_key: str, model: str = "gpt-5.2"):
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def process(
        self,
        raw_text: str,
        tone: str = "general",
        custom_words: Optional[list[str]] = None,
        snippet_map: Optional[dict[str, str]] = None,
        style: str = "none",
    ) -> str:
        """Process raw transcription through GPT for cleanup or style transformation.

        When style is "none", the existing tone-based cleanup is used.
        When a style is active, the style prompt replaces the tone prompt
        entirely — the style prompt handles both cleanup and transformation
        in a single pass for lower latency.

        Args:
            raw_text: Raw text from Whisper
            tone: Context tone ("developer", "casual", "professional", "general")
            custom_words: Personal dictionary words for spelling hints
            snippet_map: Dict of trigger words -> expansion text
            style: Output style ("none", "whatsapp", "email_reply", "vibe_coding")

        Returns:
            Cleaned/transformed text
        """
        if not raw_text or not raw_text.strip():
            return ""

        # If a style is active, use the style prompt instead of the tone prompt
        style_prompt = get_style_prompt(style, custom_words) if style != "none" else None

        if style_prompt:
            system_prompt = style_prompt
            label = f"style={style}"
        else:
            system_prompt = get_prompt_for_context(tone, custom_words)
            label = f"tone={tone}"

        # Add snippet awareness if snippets exist (only for tone mode, not styles)
        if snippet_map and not style_prompt:
            snippet_lines = [f'  "{k}" -> "{v}"' for k, v in snippet_map.items()]
            snippet_text = "\n".join(snippet_lines)
            system_prompt += (
                f"\n\nThe user has voice snippets. If the transcription contains "
                f"EXACTLY one of these trigger phrases (case-insensitive), replace "
                f"the ENTIRE output with the corresponding expansion:\n{snippet_text}"
            )

        try:
            log.info("Post-processing with %s (%s)...", self._model, label)
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": raw_text},
                ],
                temperature=0.3 if style_prompt else 0.1,
                max_tokens=4096,
            )

            result = response.choices[0].message.content or ""
            result = result.strip()
            log.info("Post-processed: '%s'", result[:100])
            return result

        except Exception as e:
            log.error("GPT post-processing error: %s. Returning raw text.", e)
            return raw_text
