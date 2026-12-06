import json
from unittest.mock import patch

from app.services.medical_document_service import ingest_document


def _add_source(app):
    with app.app_context(), patch(
        "app.services.medical_document_service.ai_service.create_embeddings",
        return_value=[[1.0, 0.0]],
    ):
        source, created = ingest_document(
            b"Balanced food choices are part of general health information.",
            "curated-source.txt",
            {
                "title": "Synthetic test-only source",
                "publisher": "WHO",
                "original_url": "https://www.who.int/example",
                "document_version": "test-version",
                "review_status": "editorially_reviewed",
                "reviewed_by": "test-reviewer",
            },
        )
        assert created
        return source.id


def test_knowledge_status_reports_empty_index_and_key_state(app):
    app.config["OPENAI_API_KEY"] = None

    result = app.test_cli_runner().invoke(args=["knowledge", "status"])

    assert result.exit_code == 0
    assert "OpenAI API key configured: False" in result.output
    assert "Reviewed active sources indexed: 0" in result.output
    assert "Indexed passages: 0" in result.output


def test_live_pipeline_verification_requires_key_and_index(app):
    app.config["OPENAI_API_KEY"] = None
    result = app.test_cli_runner().invoke(args=["knowledge", "verify"])
    assert result.exit_code != 0
    assert "Set OPENAI_API_KEY" in result.output

    app.config["OPENAI_API_KEY"] = "test-provider-key"
    result = app.test_cli_runner().invoke(args=["knowledge", "verify"])
    assert result.exit_code != 0
    assert "No reviewed sources are indexed" in result.output


def test_seed_requires_real_embedding_configuration_and_creates_no_records(app):
    from sqlalchemy import select

    from app.extensions import db
    from app.models import KnowledgeSource

    app.config["OPENAI_API_KEY"] = None
    result = app.test_cli_runner().invoke(args=["knowledge", "seed-curated"])

    assert result.exit_code != 0
    assert "Set OPENAI_API_KEY" in result.output
    with app.app_context():
        assert db.session.scalar(select(KnowledgeSource.id)) is None


def test_live_pipeline_verification_reports_actual_retrieval_citations(app):
    _add_source(app)
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    retrieved = [
        {
            "source_id": 1,
            "title": "Synthetic test-only source",
            "publisher": "WHO",
            "original_url": "https://www.who.int/example",
            "publication_date": None,
            "retrieved_at": "2026-10-30T00:00:00+00:00",
            "document_version": "test-version",
            "review_status": "editorially_reviewed",
            "content": "Balanced food choices are part of general health information.",
            "similarity": 0.9,
        }
    ]

    with patch(
        "app.cli.retrieval_service.retrieve_passages",
        return_value=retrieved,
    ), patch(
        "app.cli.ai_service.generate_response",
        return_value="A source-grounded synthetic test answer.",
    ) as generate:
        result = app.test_cli_runner().invoke(args=["knowledge", "verify"])

    assert result.exit_code == 0, result.output
    assert "Live embedding and chat API calls succeeded." in result.output
    assert "https://www.who.int/example" in result.output
    assert "A source-grounded synthetic test answer." in result.output
    assert generate.call_args.kwargs["retrieved_passages"] == retrieved


def test_curated_corpus_has_unique_provenanced_editorial_records(app):
    from pathlib import Path

    corpus = json.loads(
        (Path(app.root_path).parent / "knowledge_base" / "curated_sources.json").read_text(
            encoding="utf-8"
        )
    )
    assert len(corpus) >= 10
    assert len({(item["original_url"], item["document_version"]) for item in corpus}) == len(corpus)
    assert all(
        item["title"]
        and item["publisher"]
        and item["original_url"].startswith("https://")
        and item["document_version"]
        and item["review_status"] == "editorially_reviewed"
        and item["reviewed_by"]
        and item["text"].strip()
        for item in corpus
    )
    publishers = {item["publisher"] for item in corpus}
    assert {"WHO", "NHS", "MedlinePlus", "CDC", "National Health Mission"} <= publishers
