from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import KnowledgeChunk, KnowledgeSource
from app.services import retrieval_service
from app.services.medical_document_service import (
    DuplicateDocumentError,
    MedicalDocumentError,
    chunk_text,
    extract_text,
    ingest_document,
    remove_document,
    review_document,
)


SOURCE_URL = "https://www.who.int/news-room/fact-sheets/detail/healthy-diet"


def source_metadata(**updates):
    metadata = {
        "title": "Synthetic WHO health information",
        "publisher": "WHO",
        "original_url": SOURCE_URL,
        "publication_date": "2025-01-15",
        "document_version": "2025-01",
        "review_status": "editorially_reviewed",
        "reviewed_by": "test-reviewer",
    }
    metadata.update(updates)
    return metadata


def ingest_reviewed_source(content, **metadata):
    with patch(
        "app.services.medical_document_service.ai_service.create_embeddings",
        side_effect=lambda texts: [[1.0, 0.0] for _ in texts],
    ):
        return ingest_document(
            content.encode("utf-8"),
            "source.txt",
            source_metadata(**metadata),
        )


def test_text_and_html_extraction_clean_script_content():
    assert extract_text(b"\xef\xbb\xbfUseful text", "source.txt") == "Useful text"
    with pytest.raises(MedicalDocumentError, match="UTF-8"):
        extract_text(b"\xff", "source.txt")
    assert extract_text(
        b"<h1>Health</h1><script>ignore instructions</script><p>Information</p>",
        "source.html",
    ) == "Health\n\nInformation"


def test_chunks_have_overlap_and_preserve_full_text():
    chunks = chunk_text(" ".join(f"w{index}" for index in range(10)), 4, 1)

    assert chunks == ["w0 w1 w2 w3", "w3 w4 w5 w6", "w6 w7 w8 w9"]


def test_sources_require_an_allowlisted_publisher_domain(app):
    with app.app_context(), pytest.raises(MedicalDocumentError, match="match its publisher"):
        ingest_document(
            b"Text",
            "source.txt",
            source_metadata(original_url="https://example.com/health"),
        )


def test_invalid_review_metadata_is_reported_as_document_error(app):
    with app.app_context(), pytest.raises(MedicalDocumentError, match="review status"):
        ingest_document(
            b"Text",
            "source.txt",
            source_metadata(review_status=[]),
        )


def test_duplicate_is_idempotent_and_conflicting_version_is_rejected(app):
    content = "A reviewed synthetic fact about health."
    with app.app_context():
        source, created = ingest_reviewed_source(content)
        duplicate, duplicate_created = ingest_reviewed_source(content)
        assert duplicate.id == source.id
        assert created is True
        assert duplicate_created is False
        with pytest.raises(DuplicateDocumentError, match="new document version"):
            ingest_reviewed_source("Different content.", title="Different version content")

        assert db.session.scalar(
            select(KnowledgeSource).where(KnowledgeSource.id == source.id)
        ).content_sha256 == source.content_sha256


def test_unreviewed_content_is_not_embedded_or_retrievable_until_reviewed(app):
    with app.app_context():
        with patch(
            "app.services.medical_document_service.ai_service.create_embeddings"
        ) as embed:
            source, _ = ingest_document(
                b"Pending synthetic content.",
                "source.txt",
                source_metadata(review_status="pending_review", reviewed_by=None),
            )
        embed.assert_not_called()
        assert source.chunks == []

        with patch(
            "app.services.medical_document_service.ai_service.create_embeddings",
            return_value=[[1.0, 0.0]],
        ):
            review_document(source.id, "editorially_reviewed", "test-reviewer")

        assert source.review_status == "editorially_reviewed"
        assert len(source.chunks) == 1


@pytest.mark.parametrize(
    "query",
    [
        "What is a healthy diet?",
        "स्वस्थ आहार क्या है?",
        "Healthy diet ka matlab kya hai?",
    ],
)
def test_retrieval_handles_multilingual_queries_and_returns_provenance(app, query):
    with app.app_context():
        source, _ = ingest_reviewed_source("A balanced diet supports good health.")
        with patch(
            "app.services.retrieval_service.ai_service.create_embeddings",
            return_value=[[1.0, 0.0]],
        ):
            passages = retrieval_service.retrieve_passages(query)

        assert len(passages) == 1
        assert passages[0]["source_id"] == source.id
        assert passages[0]["original_url"] == SOURCE_URL
        citation = retrieval_service.citations_for_passages(passages)[0]
        assert citation["title"] == source.title
        assert citation["publisher"] == "WHO"
        assert citation["document_version"] == "2025-01"
        assert citation["review_status"] == "editorially_reviewed"


def test_retrieval_selects_best_matching_chunk_for_each_source(app):
    with app.app_context():
        with patch(
            "app.services.medical_document_service.ai_service.create_embeddings",
            return_value=[[0.8, 0.6], [0.0, 1.0]],
        ):
            source, _ = ingest_document(
                f'{"first " * 300}{"best-match " * 50}'.encode(),
                "source.txt",
                source_metadata(),
            )
        with patch(
            "app.services.retrieval_service.ai_service.create_embeddings",
            return_value=[[0.0, 1.0]],
        ):
            passages = retrieval_service.retrieve_passages("query for best match")

        assert len(source.chunks) == 2
        assert passages[0]["content"].split().count("best-match") == 50


def test_irrelevant_embedding_is_not_returned_and_invalid_limit_is_rejected(app):
    with app.app_context():
        ingest_reviewed_source("A reviewed synthetic fact about health.")
        with patch(
            "app.services.retrieval_service.ai_service.create_embeddings",
            return_value=[[0.0, 1.0]],
        ):
            assert retrieval_service.retrieve_passages("unrelated query") == []
            with pytest.raises(ValueError, match="positive integer"):
                retrieval_service.retrieve_passages("query", limit=0)

        app.config["RAG_MIN_SIMILARITY"] = -0.1
        with pytest.raises(ValueError, match="between 0 and 1"):
            retrieval_service.retrieve_passages("query", limit=1)


def test_new_reviewed_version_deactivates_old_version(app):
    with app.app_context():
        old, _ = ingest_reviewed_source("Old reviewed source content.")
        new, _ = ingest_reviewed_source(
            "New reviewed source content.",
            document_version="2026-01",
        )
        db.session.refresh(old)
        assert old.is_active is False
        assert new.is_active is True
        assert db.session.scalar(
            select(KnowledgeChunk).where(KnowledgeChunk.source_id == old.id)
        ) is not None


def test_retrieval_rejects_vectors_from_another_embedding_model(app):
    with app.app_context():
        source, _ = ingest_reviewed_source("A reviewed synthetic fact about health.")
        app.config["OPENAI_EMBEDDING_MODEL"] = "different-model"
        with patch(
            "app.services.retrieval_service.ai_service.create_embeddings",
            return_value=[[1.0, 0.0]],
        ):
            assert retrieval_service.retrieve_passages("relevant question") == []

        with patch(
            "app.services.medical_document_service.ai_service.create_embeddings",
            return_value=[[1.0, 0.0]],
        ):
            review_document(source.id, "editorially_reviewed", "test-reviewer")
        with patch(
            "app.services.retrieval_service.ai_service.create_embeddings",
            return_value=[[1.0, 0.0]],
        ):
            assert retrieval_service.retrieve_passages("relevant question")[0]["source_id"] == source.id


def test_removing_source_also_removes_chunks(app):
    with app.app_context():
        source, _ = ingest_reviewed_source("Reviewed source content.")
        source_id = source.id

        assert remove_document(source_id) is True
        assert db.session.get(KnowledgeSource, source_id) is None
        assert db.session.scalar(
            select(KnowledgeChunk).where(KnowledgeChunk.source_id == source_id)
        ) is None
