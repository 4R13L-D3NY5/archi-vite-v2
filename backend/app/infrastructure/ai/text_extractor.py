"""Hybrid text extraction: native PDF/text first, Gemma 4 / Tesseract OCR for scans & images."""

import logging
from io import BytesIO
from typing import Protocol

from pdf2image import convert_from_bytes
from pypdf import PdfReader

from app.infrastructure.ai.ocr_providers import TesseractOcr

logger = logging.getLogger("archivite.ocr")


class ImageOcrBackend(Protocol):
    def extract_from_image(self, image_bytes: bytes) -> str:
        ...


class HybridTextExtractor:
    """TextExtractorPort combining pypdf, Gemma 4 Vision OCR, and Tesseract fallback."""

    def __init__(
        self,
        mode: str = "auto",
        primary_ocr: ImageOcrBackend | None = None,
        fallback_ocr: ImageOcrBackend | None = None,
    ) -> None:
        self._mode = mode.lower()
        self._primary_ocr = primary_ocr
        self._fallback_ocr = fallback_ocr or TesseractOcr()

    def _run_ocr(self, image_bytes: bytes) -> str:
        if self._mode == "tesseract":
            return self._fallback_ocr.extract_from_image(image_bytes)

        if self._primary_ocr is not None:
            try:
                text = self._primary_ocr.extract_from_image(image_bytes)
                if text:
                    return text
            except Exception as exc:
                if self._mode == "gemma4":
                    raise
                logger.warning("Primary OCR failed (%s); falling back to Tesseract.", exc)

        return self._fallback_ocr.extract_from_image(image_bytes)

    def extract_text(self, content: bytes, mime_type: str) -> str:
        """Extract text from digital PDFs, scanned PDFs, images, or text payloads."""
        if not content:
            return ""

        normalized_mime = mime_type.lower().split(";")[0].strip()
        if normalized_mime == "application/pdf":
            reader = PdfReader(BytesIO(content))
            digital_text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
            if len(digital_text) >= 20:
                return digital_text

            pages = convert_from_bytes(content, dpi=200)
            ocr_pages: list[str] = []
            for page in pages:
                buf = BytesIO()
                page.save(buf, format="PNG")
                extracted = self._run_ocr(buf.getvalue())
                if extracted:
                    ocr_pages.append(extracted)
            return "\n\n".join(ocr_pages).strip()

        if normalized_mime.startswith("image/"):
            return self._run_ocr(content)

        if normalized_mime.startswith("text/") or normalized_mime in {
            "application/json",
            "application/xml",
            "application/csv",
        }:
            return content.decode("utf-8", errors="replace").strip()

        return content.decode("utf-8", errors="ignore").strip()


DefaultTextExtractor = HybridTextExtractor
