"""Add reviewed medical knowledge and chat citations.

Revision ID: f61e4e93a2b1
Revises: c2ab010cdeee
Create Date: 2026-10-30

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "f61e4e93a2b1"
down_revision = "c2ab010cdeee"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("chat_message", schema=None) as batch_op:
        batch_op.add_column(sa.Column("citations", sa.JSON(), nullable=True))

    op.create_table(
        "knowledge_source",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("publisher", sa.String(length=120), nullable=False),
        sa.Column("original_url", sa.String(length=2048), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("document_version", sa.String(length=100), nullable=False),
        sa.Column("embedding_model", sa.String(length=120), nullable=True),
        sa.Column("review_status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by", sa.String(length=120), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "review_status IN ('pending_review', 'editorially_reviewed', "
            "'clinically_reviewed', 'rejected')",
            name="ck_knowledge_source_review_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "original_url",
            "document_version",
            name="uq_knowledge_source_url_version",
        ),
    )
    with op.batch_alter_table("knowledge_source", schema=None) as batch_op:
        batch_op.create_index(
            "ix_knowledge_source_active_review",
            ["is_active", "review_status"],
            unique=False,
        )

    op.create_table(
        "knowledge_chunk",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_id"], ["knowledge_source.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id",
            "chunk_index",
            name="uq_knowledge_chunk_source_index",
        ),
    )
    with op.batch_alter_table("knowledge_chunk", schema=None) as batch_op:
        batch_op.create_index(
            "ix_knowledge_chunk_source", ["source_id"], unique=False
        )


def downgrade():
    with op.batch_alter_table("knowledge_chunk", schema=None) as batch_op:
        batch_op.drop_index("ix_knowledge_chunk_source")
    op.drop_table("knowledge_chunk")

    with op.batch_alter_table("knowledge_source", schema=None) as batch_op:
        batch_op.drop_index("ix_knowledge_source_active_review")
    op.drop_table("knowledge_source")

    with op.batch_alter_table("chat_message", schema=None) as batch_op:
        batch_op.drop_column("citations")
