import json
from pathlib import Path

import click
from flask import current_app
from sqlalchemy import func, select

from app.extensions import db
from app.models import Doctor, KnowledgeChunk, KnowledgeSource, User
from app.services import ai_service, medical_document_service, retrieval_service, safety_service


def _indexed_counts():
    eligible_sources = (
        select(KnowledgeSource.id)
        .join(KnowledgeChunk)
        .where(
            KnowledgeSource.is_active.is_(True),
            KnowledgeSource.review_status.in_(
                ("editorially_reviewed", "clinically_reviewed")
            ),
            KnowledgeSource.embedding_model
            == ai_service.embedding_model_name(),
        )
        .distinct()
        .subquery()
    )
    source_count = db.session.scalar(
        select(func.count()).select_from(eligible_sources)
    )
    chunk_count = db.session.scalar(
        select(func.count())
        .select_from(KnowledgeChunk)
        .join(KnowledgeSource)
        .where(
            KnowledgeSource.is_active.is_(True),
            KnowledgeSource.review_status.in_(
                ("editorially_reviewed", "clinically_reviewed")
            ),
            KnowledgeSource.embedding_model
            == ai_service.embedding_model_name(),
        )
    )
    return source_count, chunk_count


def register_cli(app):
    @app.cli.group("knowledge")
    def knowledge_group():
        """Manage the administrator-curated medical knowledge base."""

    @knowledge_group.command("seed-curated")
    def seed_curated():
        """Index the version-controlled, attributed CareAI starter summaries."""
        curated_file = Path(current_app.root_path).parent / "knowledge_base" / "curated_sources.json"
        sources = json.loads(curated_file.read_text(encoding="utf-8"))
        for item in sources:
            metadata = {key: value for key, value in item.items() if key != "text"}
            try:
                document, created = medical_document_service.ingest_document(
                    item["text"].encode("utf-8"),
                    "curated-source.txt",
                    metadata,
                )
            except ai_service.AIServiceError as error:
                db.session.rollback()
                raise click.ClickException(error.public_message) from error
            except medical_document_service.MedicalDocumentError as error:
                db.session.rollback()
                raise click.ClickException(str(error)) from error
            click.echo(
                f"{'Indexed' if created else 'Already indexed'} "
                f"{document.publisher}: {document.title} (source ID {document.id})"
            )

    @knowledge_group.command("status")
    def knowledge_status():
        """Report usable reviewed sources for the configured embedding model."""
        source_count, chunk_count = _indexed_counts()
        click.echo(f"AI provider: {ai_service.selected_provider()}")
        click.echo(f"AI provider configured: {ai_service.is_configured()}")
        if ai_service.selected_provider() == "openai":
            api_key = current_app.config.get("OPENAI_API_KEY")
            click.echo(
                "OpenAI API key configured: "
                f"{isinstance(api_key, str) and bool(api_key.strip())}"
            )
        click.echo(f"Embedding model: {ai_service.embedding_model_name() or 'not available'}")
        click.echo(f"Reviewed active sources indexed: {source_count}")
        click.echo(f"Indexed passages: {chunk_count}")

    @knowledge_group.command("verify")
    @click.option(
        "--question",
        default="What are some general principles of a healthy diet?",
        show_default=True,
    )
    def verify_knowledge_pipeline(question):
        """Make live embedding and chat calls using retrieved reviewed sources."""
        if not ai_service.is_configured():
            raise click.ClickException(ai_service.AIConfigurationError.public_message)
        if safety_service.detect_emergency(question) or safety_service.detect_medication_change_request(question):
            raise click.ClickException(
                "Use a non-emergency general health question for this connectivity check."
            )
        source_count, chunk_count = _indexed_counts()
        if not source_count or not chunk_count:
            raise click.ClickException(
                "No reviewed sources are indexed for the configured embedding model. "
                "Run `flask --app run.py knowledge seed-curated` first."
            )
        try:
            passages = retrieval_service.retrieve_passages(question)
            if not passages:
                raise click.ClickException(
                    "No sufficiently relevant reviewed source was retrieved. "
                    "Try a question covered by the curated corpus."
                )
            answer = ai_service.generate_response(
                question,
                [],
                "en",
                retrieved_passages=passages,
            )
            answer, is_safe = safety_service.validate_response(answer, "en")
            if not is_safe:
                raise click.ClickException(
                    "The live response did not pass CareAI's safety validation."
                )
        except ai_service.AIServiceError as error:
            raise click.ClickException(error.public_message) from error

        click.echo("Live embedding and chat API calls succeeded.")
        click.echo(f"Retrieved passages: {len(passages)}")
        for citation in retrieval_service.citations_for_passages(passages):
            click.echo(
                f"Source: {citation['publisher']} — {citation['title']} "
                f"({citation['original_url']})"
            )
        click.echo(f"Answer:\n{answer}")

    @knowledge_group.command("ingest-file")
    @click.option("--file", "file_path", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path))
    @click.option("--title", required=True)
    @click.option("--publisher", required=True)
    @click.option("--url", "original_url", required=True)
    @click.option("--version", "document_version", required=True)
    @click.option("--publication-date", type=click.DateTime(formats=["%Y-%m-%d"]))
    @click.option(
        "--review-status",
        type=click.Choice(
            ["pending_review", "editorially_reviewed", "clinically_reviewed", "rejected"]
        ),
        default="pending_review",
        show_default=True,
    )
    @click.option("--reviewed-by")
    def ingest_file(
        file_path,
        title,
        publisher,
        original_url,
        document_version,
        publication_date,
        review_status,
        reviewed_by,
    ):
        """Ingest a source document selected by an authorized local administrator."""
        try:
            document, created = medical_document_service.ingest_document(
                file_path.read_bytes(),
                file_path.name,
                {
                    "title": title,
                    "publisher": publisher,
                    "original_url": original_url,
                    "document_version": document_version,
                    "publication_date": (
                        publication_date.date() if publication_date else None
                    ),
                    "review_status": review_status,
                    "reviewed_by": reviewed_by,
                },
            )
        except medical_document_service.MedicalDocumentError as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f"{'Ingested' if created else 'Already present'} source "
            f"{document.id}: {document.title} ({document.review_status})"
        )

    @knowledge_group.command("review")
    @click.option("--source-id", required=True, type=click.IntRange(min=1))
    @click.option(
        "--status",
        "review_status",
        required=True,
        type=click.Choice(["editorially_reviewed", "clinically_reviewed"]),
    )
    @click.option("--reviewed-by", required=True)
    def review_source(source_id, review_status, reviewed_by):
        """Approve indexing only after a documented human review."""
        try:
            source = medical_document_service.review_document(
                source_id, review_status, reviewed_by
            )
        except medical_document_service.MedicalDocumentError as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Source {source.id} is now {source.review_status} and indexed.")

    @knowledge_group.command("list")
    def list_sources():
        """List source metadata and review state."""
        sources = db.session.scalars(
            db.select(KnowledgeSource).order_by(KnowledgeSource.id)
        )
        for source in sources:
            active = "active" if source.is_active else "inactive"
            click.echo(
                f"{source.id}\t{source.publisher}\t{source.review_status}\t{active}\t"
                f"{source.document_version}\t{source.title}\t{source.original_url}"
            )

    @knowledge_group.command("remove")
    @click.option("--source-id", required=True, type=click.IntRange(min=1))
    @click.confirmation_option(prompt="Permanently remove this source and all its chunks?")
    def remove_source(source_id):
        """Permanently remove a source and its embeddings."""
        if not medical_document_service.remove_document(source_id):
            raise click.ClickException("Source document not found.")
        click.echo(f"Removed source {source_id}.")

    @app.cli.group("admin")
    def admin_group():
        """Manage administrator accounts."""

    @admin_group.command("create-user")
    @click.option("--email", prompt=True)
    def create_admin_user(email):
        """Create an administrator account without a hardcoded credential."""
        normalized_email = email.strip().lower()
        if not normalized_email or "@" not in normalized_email:
            raise click.ClickException("Enter a valid email address.")
        if db.session.scalar(db.select(User.id).where(User.email == normalized_email)):
            raise click.ClickException("An account with that email already exists.")
        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if len(password) < 12:
            raise click.ClickException("Password must contain at least 12 characters.")
        user = User(email=normalized_email, role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo("Administrator account created.")

    @app.cli.group("demo")
    def demo_group():
        """Manage explicitly labeled demonstration records."""

    @demo_group.command("seed")
    def seed_demo_directory():
        """Create clearly marked fake provider listings for local demonstrations."""
        if db.session.scalar(db.select(Doctor.id).where(Doctor.is_demo.is_(True))):
            click.echo("Demo provider listings already exist; no records were changed.")
            return
        examples = (
            ("Demo Provider A", "General practice", "DEMO CLINIC A", "Demo Location", "in_person"),
            ("Demo Provider B", "Family medicine", "DEMO CLINIC B", "Demo Location", "online"),
            ("Demo Provider C", "Pediatrics", "DEMO CLINIC C", "Demo Location", "in_person"),
        )
        for name, specialty, clinic, location, consultation_type in examples:
            db.session.add(
                Doctor(
                    name=name,
                    specialty=specialty,
                    qualifications="Demonstration profile only",
                    clinic=clinic,
                    location=location,
                    consultation_type=consultation_type,
                    is_demo=True,
                    is_active=True,
                )
            )
        db.session.commit()
        click.echo("Created 3 clearly labeled demo provider listings.")
