"""
OPTIONAL cloud transcription of report photos with Claude (vision).

OFF by default. Nothing leaves the computer unless the owner sets BOTH:
    CAREBRIDGE_VISION=1
    ANTHROPIC_API_KEY=<key>
Optional: CAREBRIDGE_VISION_MODEL (default below).

Handwriting and stylised fonts are read far better by a vision model than by
Tesseract, but the picture of the medical report is sent to Anthropic's API,
so only enable this if that is acceptable for your users.
Uses only the standard library (no extra package).
"""

import base64
import io
import json
import os
import urllib.request

DEFAULT_MODEL = "claude-sonnet-5-5"
PROMPT = (
    "Transcribe ALL text in this medical document image exactly as written, line by line. "
    "Keep medicine names, strengths (mg/ml), dose patterns such as 1-0-1, durations and dates exactly. "
    "Do not summarise, translate, correct or add anything. "
    "If a word is unreadable write [?]. Output only the transcription."
)


def enabled():
    return os.environ.get("CAREBRIDGE_VISION") == "1" and bool(os.environ.get("ANTHROPIC_API_KEY"))


def _png_b64(image, max_side=2000):
    image = image.convert("RGB")
    if max(image.size) > max_side:
        ratio = max_side / max(image.size)
        image = image.resize((int(image.width * ratio), int(image.height * ratio)))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def build_request(image, model=None):
    body = {
        "model": model or os.environ.get("CAREBRIDGE_VISION_MODEL", DEFAULT_MODEL),
        "max_tokens": 2000,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _png_b64(image)}},
                {"type": "text", "text": PROMPT},
            ],
        }],
    }
    return urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode(),
        headers={
            "content-type": "application/json",
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )


def transcribe(image):
    """Return the transcription, or "" on any failure (caller falls back to Tesseract)."""
    try:
        with urllib.request.urlopen(build_request(image), timeout=60) as resp:
            data = json.loads(resp.read().decode())
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()
    except Exception:
        return ""
