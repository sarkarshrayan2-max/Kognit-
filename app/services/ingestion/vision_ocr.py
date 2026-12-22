"""Optional Vision LLM OCR fallback for handwritten notes and complex diagrams.

Only intended to run when BOTH native PDF extraction and local Tesseract OCR
produce insufficient or garbled text. Uses Groq's vision chat completions API
(no new dependencies) and degrades gracefully if disabled, unconfigured, or
the API call fails.
"""

import base64
import logging
import re
from typing import Any, Optional

from groq import Groq

from app.core.config import settings

logger = logging.getLogger("kognit.vision_ocr")

VISION_OCR_PROMPT = (
    "Transcribe this academic page accurately into clean Markdown.\n"
    "- Preserve headings, bullet points, callout boxes, and margin notes.\n"
    "- Convert tables (including hand-drawn tables) into Markdown tables.\n"
    "- Convert mathematical notation and arrows (such as ->, -/->) into clear LaTeX or Unicode.\n"
    "- Do NOT invent content that is not visible on the page.\n"
    "- Output ONLY the transcribed content."
)


def looks_garbled_ocr(text: str, min_alnum: int = 80) -> bool:
    """Heuristic detecting noisy Tesseract output (common on handwritten pages)."""
    cleaned = (text or "").strip()
    if not cleaned:
        return True

    alnum_count = sum(ch.isalnum() for ch in cleaned)
    if alnum_count < min_alnum:
        return True

    non_space = [ch for ch in cleaned if not ch.isspace()]
    if not non_space:
        return True

    symbol_ratio = sum(1 for ch in non_space if not ch.isalnum() and ch not in ".,;:!?()-/'\"") / len(non_space)
    if symbol_ratio > 0.25:
        return True

    # Very high proportion of 1-character tokens strongly indicates broken OCR.
    tokens = re.findall(r"\S+", cleaned)
    if len(tokens) >= 12:
        single_char_ratio = sum(1 for t in tokens if len(t) == 1 and t.isalpha()) / len(tokens)
        if single_char_ratio > 0.35:
            return True

    return False


def render_page_png_base64(page: Any, dpi: int = 160) -> Optional[str]:
    """Render a PyMuPDF page to base64-encoded PNG bytes."""
    if not hasattr(page, "get_pixmap"):
        return None
    try:
        pixmap = page.get_pixmap(dpi=dpi)
        png_bytes = pixmap.tobytes("png")
        return base64.b64encode(png_bytes).decode("ascii")
    except Exception:
        logger.warning("Failed rendering PDF page to PNG for vision OCR", exc_info=True)
        return None


def extract_page_with_vision(
    page: Any,
    client: Optional[Groq] = None,
    enabled: Optional[bool] = None,
    model_name: Optional[str] = None,
) -> str:
    """Transcribe a PDF page using a Vision LLM when enabled and configured."""
    is_enabled = settings.vision_ocr_enabled if enabled is None else enabled
    if not is_enabled:
        return ""

    api_key = settings.groq_api_key
    active_client = client or (Groq(api_key=api_key) if api_key else None)
    if active_client is None:
        logger.debug("Vision OCR skipped: GROQ_API_KEY not configured")
        return ""

    image_b64 = render_page_png_base64(page)
    if not image_b64:
        return ""

    try:
        response = active_client.chat.completions.create(
            model=model_name or settings.vision_ocr_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VISION_OCR_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                    ],
                }
            ],
            temperature=0.0,
            max_completion_tokens=1800,
            reasoning_effort="none",
        )
        if not response.choices:
            return ""
        return (response.choices[0].message.content or "").strip()
    except Exception:
        logger.warning("Vision OCR API call failed; keeping previous extraction", exc_info=True)
        return ""
