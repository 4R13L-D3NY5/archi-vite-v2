"""OCR providers: Google Gemma 4 (Ollama Vision) and Tesseract CPU fallback."""

import base64
from io import BytesIO

import httpx
import pytesseract
from PIL import Image


class Gemma4OllamaVisionOcr:
    """Multimodal OCR using Google Gemma 4 served locally via Ollama."""

    def __init__(
        self,
        base_url: str = "http://host.docker.internal:11434",
        model: str = "gemma4:e4b",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._client = http_client

    def extract_from_image(self, image_bytes: bytes) -> str:
        """Send PNG/JPEG bytes to Ollama /api/generate with Gemma 4 vision prompt."""
        encoded = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self._model,
            "prompt": (
                "Extract all text from this document image and format it as clean markdown. "
                "Preserve tables, dates, amounts, and headings accurately."
            ),
            "images": [encoded],
            "stream": False,
        }
        client = self._client or httpx.Client(timeout=90.0)
        close_after = self._client is None
        try:
            resp = client.post(f"{self._base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return (resp.json().get("response") or "").strip()
        finally:
            if close_after:
                client.close()


class TesseractOcr:
    """Deterministic CPU OCR using Tesseract (spa + eng)."""

    def __init__(self, lang: str = "spa+eng") -> None:
        self._lang = lang

    def extract_from_image(self, image_bytes: bytes) -> str:
        """Run pytesseract on image bytes."""
        with Image.open(BytesIO(image_bytes)) as img:
            return pytesseract.image_to_string(img, lang=self._lang).strip()
