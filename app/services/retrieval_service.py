import math

from flask import current_app
from app.models import KnowledgeChunk, KnowledgeSource
from app.services import ai_service


def cosine_similarity(left, right):
    if not left or len(left) != len(right):
        return 0.0
    dot_product = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return dot_product / (left_norm * right_norm)


def retrieve_passages(query, limit=None):
    if not isinstance(query, str) or not query.strip():
        return []
    chunks = list(
        KnowledgeChunk.query.join(KnowledgeSource)
        .filter(
            KnowledgeSource.is_active.is_(True),
            KnowledgeSource.review_status.in_(("editorially_reviewed", "clinically_reviewed")),
            KnowledgeSource.embedding_model
            == ai_service.embedding_model_name(),
        )
        .order_by(KnowledgeChunk.id)
    )
    if not chunks:
        return []

    minimum_score = current_app.config["RAG_MIN_SIMILARITY"]
    top_k = current_app.config["RAG_TOP_K"] if limit is None else limit
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("Retrieval limit must be a positive integer.")
    if (
        isinstance(minimum_score, bool)
        or not isinstance(minimum_score, (int, float))
        or not math.isfinite(minimum_score)
        or not 0 <= minimum_score <= 1
    ):
        raise ValueError("Minimum similarity must be between 0 and 1.")
    query_vector = ai_service.create_embeddings([query.strip()])[0]

    best_by_source = {}
    for chunk in chunks:
        source = chunk.source
        score = cosine_similarity(query_vector, chunk.embedding)
        if not math.isfinite(score) or score < minimum_score:
            continue
        if source.id not in best_by_source or score > best_by_source[source.id]["similarity"]:
            best_by_source[source.id] = {
                "source_id": source.id,
                "title": source.title,
                "publisher": source.publisher,
                "original_url": source.original_url,
                "publication_date": (
                    source.publication_date.isoformat() if source.publication_date else None
                ),
                "retrieved_at": source.retrieved_at.isoformat(),
                "document_version": source.document_version,
                "review_status": source.review_status,
                "content": chunk.content,
                "similarity": score,
            }

    ranked = sorted(
        best_by_source.values(),
        key=lambda result: result["similarity"],
        reverse=True,
    )
    return ranked[:top_k]


def citations_for_passages(passages):
    citations = []
    seen = set()
    for passage in passages:
        source_id = passage["source_id"]
        if source_id in seen:
            continue
        seen.add(source_id)
        citations.append(
            {
                "source_id": source_id,
                "title": passage["title"],
                "publisher": passage["publisher"],
                "original_url": passage["original_url"],
                "publication_date": passage["publication_date"],
                "retrieved_at": passage["retrieved_at"],
                "document_version": passage["document_version"],
                "review_status": passage["review_status"],
            }
        )
    return citations
