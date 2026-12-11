"""Multi-provider LLM adapters (Local heuristic, Ollama/Gemma 4, Gemini, OpenAI)."""

import json
import re
from typing import Any

import httpx

from app.application.ports import LlmPort, SearchResult, TextExtractorPort
from app.infrastructure.ai.ocr_providers import Gemma4OllamaVisionOcr, TesseractOcr
from app.infrastructure.ai.text_extractor import HybridTextExtractor
from app.infrastructure.config import Settings


class HeuristicLocalLlm:
    """Zero-dependency offline metadata extractor and RAG synthesizer."""

    _CATEGORY_KEYWORDS = {
        "Legal / Contrato": ("contrato", "acuerdo", "nda", "cláusula", "legal", "firma"),
        "Finanzas / Factura": ("factura", "presupuesto", "usd", "monto", "pago", "impuesto", "fiscal"),
        "Arquitectura / Técnico": ("arquitectura", "hexagonal", "api", "docker", "postgres", "código"),
        "Normativa / Política": ("política", "retención", "norma", "manual", "auditoría"),
    }

    def analyze_document(self, title: str, text: str) -> dict[str, Any]:
        combined = f"{title} {text}".lower()
        category = "General"
        for label, keywords in self._CATEGORY_KEYWORDS.items():
            if any(k in combined for k in keywords):
                category = label
                break

        dates = sorted(set(re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b", text)))[:5]
        amounts = sorted(
            set(re.findall(r"(?:USD|\$|EUR)\s?\d+(?:[.,]\d+)*", text, flags=re.IGNORECASE))
        )[:5]
        clean = " ".join(text.split())
        summary = clean[:240] + ("..." if len(clean) > 240 else "")
        return {
            "provider": "local",
            "category": category,
            "summary": summary,
            "dates": dates,
            "amounts": amounts,
        }

    def synthesize_answer(self, query: str, passages: list[SearchResult]) -> str:
        if not passages:
            return "No matching indexed passages found in this workspace."
        top = passages[0]
        sources = ", ".join(dict.fromkeys(p.document_title for p in passages[:3]))
        return (
            f"Coincidencia principal en '{top.document_title}' (score {top.score:.2f}): "
            f"{top.content[:220]} | Fuentes: {sources}"
        )


def _parse_json_metadata(raw: str, fallback: dict[str, Any], provider: str) -> dict[str, Any]:
    try:
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            parsed["provider"] = provider
            return parsed
    except Exception:
        pass
    fallback["provider"] = provider
    return fallback


class OllamaLlmAdapter:
    """LlmPort backed by local Ollama (/api/chat) for Gemma 4 / Llama models."""

    def __init__(
        self,
        base_url: str,
        model: str = "gemma4:e4b",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._client = http_client
        self._fallback = HeuristicLocalLlm()

    def _chat(self, prompt: str) -> str:
        client = self._client or httpx.Client(timeout=60.0)
        close_after = self._client is None
        try:
            resp = client.post(
                f"{self._base_url}/api/chat",
                json={
                    "model": self._model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                },
            )
            resp.raise_for_status()
            return (resp.json().get("message", {}).get("content") or "").strip()
        finally:
            if close_after:
                client.close()

    def analyze_document(self, title: str, text: str) -> dict[str, Any]:
        fb = self._fallback.analyze_document(title, text)
        prompt = (
            "Return ONLY valid JSON with keys: category (string), summary (string, max 200 chars), "
            "dates (list of strings), amounts (list of strings).\n"
            f"Title: {title}\nContent:\n{text[:3000]}"
        )
        return _parse_json_metadata(self._chat(prompt), fb, f"ollama:{self._model}")

    def synthesize_answer(self, query: str, passages: list[SearchResult]) -> str:
        if not passages:
            return self._fallback.synthesize_answer(query, passages)
        context = "\n".join(f"[{p.document_title}] {p.content}" for p in passages[:5])
        return self._chat(
            f"Answer concisely in the user's language citing document titles.\n"
            f"Question: {query}\nContext:\n{context}"
        )


class GeminiLlmAdapter:
    """LlmPort backed by Google Gemini generateContent REST API."""

    _BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._client = http_client
        self._fallback = HeuristicLocalLlm()

    def _generate(self, prompt: str) -> str:
        client = self._client or httpx.Client(timeout=45.0)
        close_after = self._client is None
        try:
            resp = client.post(
                f"{self._BASE_URL}/models/{self._model}:generateContent",
                params={"key": self._api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            resp.raise_for_status()
            candidates = resp.json().get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            return (parts[0].get("text") or "").strip() if parts else ""
        finally:
            if close_after:
                client.close()

    def analyze_document(self, title: str, text: str) -> dict[str, Any]:
        fb = self._fallback.analyze_document(title, text)
        prompt = (
            "Return ONLY valid JSON with keys: category, summary, dates, amounts.\n"
            f"Title: {title}\nContent:\n{text[:4000]}"
        )
        return _parse_json_metadata(self._generate(prompt), fb, f"gemini:{self._model}")

    def synthesize_answer(self, query: str, passages: list[SearchResult]) -> str:
        if not passages:
            return self._fallback.synthesize_answer(query, passages)
        context = "\n".join(f"[{p.document_title}] {p.content}" for p in passages[:5])
        return self._generate(
            f"Answer concisely citing source titles.\nQuestion: {query}\nContext:\n{context}"
        )


class OpenAiLlmAdapter:
    """LlmPort backed by OpenAI Chat Completions REST API."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._client = http_client
        self._fallback = HeuristicLocalLlm()

    def _chat(self, prompt: str) -> str:
        client = self._client or httpx.Client(timeout=45.0)
        close_after = self._client is None
        try:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": self._model, "messages": [{"role": "user", "content": prompt}]},
            )
            resp.raise_for_status()
            return (resp.json()["choices"][0]["message"]["content"] or "").strip()
        finally:
            if close_after:
                client.close()

    def analyze_document(self, title: str, text: str) -> dict[str, Any]:
        fb = self._fallback.analyze_document(title, text)
        prompt = (
            "Return ONLY valid JSON with keys: category, summary, dates, amounts.\n"
            f"Title: {title}\nContent:\n{text[:4000]}"
        )
        return _parse_json_metadata(self._chat(prompt), fb, f"openai:{self._model}")

    def synthesize_answer(self, query: str, passages: list[SearchResult]) -> str:
        if not passages:
            return self._fallback.synthesize_answer(query, passages)
        context = "\n".join(f"[{p.document_title}] {p.content}" for p in passages[:5])
        return self._chat(
            f"Answer concisely citing source titles.\nQuestion: {query}\nContext:\n{context}"
        )


def build_text_extractor(settings: Settings) -> TextExtractorPort:
    """Select hybrid OCR pipeline (Gemma 4 Ollama + Tesseract fallback)."""
    gemma = Gemma4OllamaVisionOcr(
        base_url=settings.ollama_base_url, model=settings.ollama_vision_model
    )
    return HybridTextExtractor(
        mode=settings.ocr_provider,
        primary_ocr=gemma,
        fallback_ocr=TesseractOcr(),
    )


def build_llm(settings: Settings) -> LlmPort:
    """Select configured LLM provider (local, ollama, gemini, or openai)."""
    provider = settings.ai_provider.lower()
    if provider == "ollama":
        return OllamaLlmAdapter(settings.ollama_base_url, settings.ollama_chat_model)
    if provider == "gemini" and settings.gemini_api_key:
        return GeminiLlmAdapter(settings.gemini_api_key, settings.gemini_model)
    if provider == "openai" and settings.openai_api_key:
        return OpenAiLlmAdapter(settings.openai_api_key, settings.openai_model)
    return HeuristicLocalLlm()
