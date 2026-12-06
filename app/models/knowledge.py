from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index, UniqueConstraint

from app.extensions import db


class KnowledgeSource(db.Model):
    __tablename__ = "knowledge_source"
    __table_args__ = (
        UniqueConstraint(
            "original_url", "document_version", name="uq_knowledge_source_url_version"
        ),
        CheckConstraint(
            "review_status IN ('pending_review', 'editorially_reviewed', "
            "'clinically_reviewed', 'rejected')",
            name="ck_knowledge_source_review_status",
        ),
        Index("ix_knowledge_source_active_review", "is_active", "review_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    publisher = db.Column(db.String(120), nullable=False)
    original_url = db.Column(db.String(2048), nullable=False)
    publication_date = db.Column(db.Date, nullable=True)
    retrieved_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    document_version = db.Column(db.String(100), nullable=False)
    embedding_model = db.Column(db.String(120), nullable=True)
    review_status = db.Column(
        db.String(32), nullable=False, default="pending_review"
    )
    reviewed_by = db.Column(db.String(120), nullable=True)
    content_sha256 = db.Column(db.String(64), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    extracted_text = db.Column(db.Text, nullable=False)
    chunks = db.relationship(
        "KnowledgeChunk",
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="KnowledgeChunk.chunk_index",
    )


class KnowledgeChunk(db.Model):
    __tablename__ = "knowledge_chunk"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "chunk_index", name="uq_knowledge_chunk_source_index"
        ),
        Index("ix_knowledge_chunk_source", "source_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    source_id = db.Column(
        db.Integer,
        db.ForeignKey("knowledge_source.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text, nullable=False)
    embedding = db.Column(db.JSON, nullable=False)
    source = db.relationship("KnowledgeSource", back_populates="chunks")
