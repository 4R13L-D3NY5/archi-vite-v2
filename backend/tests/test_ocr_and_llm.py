"""Tests for Hybrid OCR (Gemma 4 + Tesseract fallback) and multi-provider LLMs."""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw

from app.application.use_cases.ai import IndexDocumentUseCase, SemanticSearchUseCase
from app.domain.entities import Document, SearchResult
from app.infrastructure.ai.embedder import DeterministicHashEmbedder
from app.infrastructure.ai.llm_providers import (
    GeminiLlmAdapter,
    HeuristicLocalLlm,
    OllamaLlmAdapter,
    OpenAiLlmAdapter,
)
from app.infrastructure.ai.ocr_providers import Gemma4OllamaVisionOcr
from app.infrastructure.ai.text_extractor import HybridTextExtractor
from app.infrastructure.persistence.in_memory import (
    InMemoryDocumentRepository,
    InMemoryVectorStore,
)
from app.infrastructure.storage.local_storage import LocalStorageAdapter


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (320, 90), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((12, 30), "INVOICE 2026 USD 450", fill="black")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_gemma4_vision_ocr_and_auto_fallback_to_tesseract() -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        return httpx.Response(200, json={"response": "# Invoice\nTotal: USD 450"})

    gemma_ok = Gemma4OllamaVisionOcr(
        http_client=httpx.Client(transport=httpx.MockTransport(ok_handler))
    )
    extractor = HybridTextExtractor(mode="auto", primary_ocr=gemma_ok)
    text = extractor.extract_text(_sample_png_bytes(), "image/png")
    assert "USD 450" in text

    # When Gemma 4 is unreachable in 'auto' mode, fallback runs Tesseract cleanly
    def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    gemma_down = Gemma4OllamaVisionOcr(
        http_client=httpx.Client(transport=httpx.MockTransport(fail_handler))
    )
    fallback_extractor = HybridTextExtractor(mode="auto", primary_ocr=gemma_down)
    res = fallback_extractor.extract_text(_sample_png_bytes(), "image/png")
    assert isinstance(res, str)


def test_multi_provider_llms_parse_metadata_and_rag_synthesis() -> None:
    def ollama_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": '{"category":"Finanzas","summary":"Presupuesto Q1","dates":["2026-01-15"],"amounts":["USD 420"]}'
                }
            },
        )

    ollama = OllamaLlmAdapter(
        "http://localhost:11434",
        http_client=httpx.Client(transport=httpx.MockTransport(ollama_handler)),
    )
    meta = ollama.analyze_document("q1.pdf", "Presupuesto USD 420")
    assert meta["category"] == "Finanzas"
    assert meta["provider"].startswith("ollama:")

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "Respuesta Gemini [doc.txt]"}]}}]},
        )

    gemini = GeminiLlmAdapter(
        "fake-key",
        http_client=httpx.Client(transport=httpx.MockTransport(gemini_handler)),
    )
    sample_passages = [
        SearchResult(
            document_id=uuid4(),
            document_title="doc.txt",
            chunk_index=0,
            content="Contrato válido.",
            score=0.9,
        )
    ]
    assert "Respuesta Gemini" in gemini.synthesize_answer("pregunta", sample_passages)

    def openai_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"category":"Legal","summary":"NDA"}'}}]},
        )

    openai = OpenAiLlmAdapter(
        "fake-key",
        http_client=httpx.Client(transport=httpx.MockTransport(openai_handler)),
    )
    assert openai.analyze_document("nda.pdf", "Contrato")["category"] == "Legal"


def test_index_document_saves_ai_metadata_and_rag_synthesizes(tmp_path: Path) -> None:
    doc_repo = InMemoryDocumentRepository()
    storage = LocalStorageAdapter(tmp_path)
    extractor = HybridTextExtractor(mode="tesseract")
    embedder = DeterministicHashEmbedder()
    vector_store = InMemoryVectorStore(doc_repo)
    llm = HeuristicLocalLlm()

    tenant_id = uuid4()
    key = storage.put_object(
        f"{tenant_id}/nda.txt",
        b"Acuerdo de confidencialidad NDA firmado el 2026-05-01 por USD 1200.",
        "text/plain",
    )
    doc = doc_repo.save(
        Document(
            tenant_id=tenant_id,
            title="nda_2026.txt",
            mime_type="text/plain",
            storage_key=key,
            size_bytes=66,
        )
    )

    chunks = IndexDocumentUseCase(
        doc_repo, storage, extractor, embedder, vector_store, llm=llm
    ).execute(tenant_id, doc.id)
    assert chunks == 1

    updated = doc_repo.get_by_id(tenant_id, doc.id)
    assert updated is not None and updated.ai_metadata is not None
    assert updated.ai_metadata["category"] == "Legal / Contrato"
    assert "USD 1200" in updated.ai_metadata["amounts"]

    rag = SemanticSearchUseCase(embedder, vector_store, llm=llm).execute(
        tenant_id, "confidencialidad NDA"
    )
    assert "nda_2026.txt" in rag.summary
