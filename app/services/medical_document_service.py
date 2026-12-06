import hashlib
import html
import io
import re
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse

from sqlalchemy import inspect, select

from app.extensions import db
from app.models import KnowledgeChunk, KnowledgeSource
from app.services import ai_service


MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_CHARACTERS = 500_000
CHUNK_WORDS = 300
CHUNK_OVERLAP_WORDS = 45
ALLOWED_PUBLISHERS = {
    "who": ("WHO", ("who.int",)),
    "world health organization": ("WHO", ("who.int",)),
    "nhs": ("NHS", ("nhs.uk",)),
    "medlineplus": ("MedlinePlus", ("medlineplus.gov",)),
    "cdc": ("CDC", ("cdc.gov",)),
    "centers for disease control and prevention": ("CDC", ("cdc.gov",)),
    "ministry of health and family welfare": (
        "Ministry of Health and Family Welfare, India",
        ("mohfw.gov.in",),
    ),
    "ministry of health and family welfare, india": (
        "Ministry of Health and Family Welfare, India",
        ("mohfw.gov.in",),
    ),
    "national health mission": (
        "National Health Mission, Ministry of Health and Family Welfare, India",
        ("nhm.gov.in",),
    ),
}
REVIEW_STATUSES = {
    "pending_review",
    "editorially_reviewed",
    "clinically_reviewed",
    "rejected",
}
INDEXABLE_STATUSES = {"editorially_reviewed", "clinically_reviewed"}


class MedicalDocumentError(ValueError):
    pass


class DuplicateDocumentError(MedicalDocumentError):
    pass


class _VisibleTextParser(HTMLParser):
    _ignored_tags = {"script", "style", "noscript", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._ignored_depth = 0
        self.parts = []

    def handle_starttag(self, tag, _attrs):
        if tag.lower() in self._ignored_tags:
            self._ignored_depth += 1
        elif tag.lower() in {"p", "br", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self._ignored_tags and self._ignored_depth:
            self._ignored_depth -= 1
        elif tag.lower() in {"p", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._ignored_depth:
            self.parts.append(data)


def _validate_source(publisher, original_url):
    if not isinstance(publisher, str) or not isinstance(original_url, str):
        raise MedicalDocumentError("Publisher and original URL are required.")
    source_definition = ALLOWED_PUBLISHERS.get(publisher.strip().casefold())
    try:
        parsed_url = urlparse(original_url.strip())
    except ValueError as error:
        raise MedicalDocumentError("The source URL is invalid.") from error
    if (
        source_definition is None
        or len(original_url.strip()) > 2048
        or parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username
        or parsed_url.password
    ):
        raise MedicalDocumentError(
            "Source must use HTTPS and belong to WHO, NHS, MedlinePlus, CDC, "
            "or India's Ministry of Health and Family Welfare."
        )
    hostname = parsed_url.hostname.lower().rstrip(".")
    canonical_publisher, allowed_domains = source_definition
    if not any(
        hostname == domain or hostname.endswith(f".{domain}")
        for domain in allowed_domains
    ):
        raise MedicalDocumentError("The source URL does not match its publisher.")
    return canonical_publisher, original_url.strip()


def extract_text(content, filename):
    if not isinstance(content, bytes):
        raise MedicalDocumentError("Document content must be bytes.")
    if not isinstance(filename, str):
        raise MedicalDocumentError("A document filename is required.")
    if not content:
        raise MedicalDocumentError("Document is empty.")
    if len(content) > MAX_DOCUMENT_BYTES:
        raise MedicalDocumentError("Document exceeds the 10 MB limit.")

    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension in {"txt", "md", "html", "htm"}:
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise MedicalDocumentError("Text documents must be UTF-8 encoded.") from error
        if extension in {"txt", "md"}:
            text = decoded
        else:
            parser = _VisibleTextParser()
            parser.feed(decoded)
            parser.close()
            text = " ".join(parser.parts)
    elif extension == "pdf":
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(content), strict=True)
            if reader.is_encrypted:
                raise MedicalDocumentError("Encrypted PDFs are not supported.")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except MedicalDocumentError:
            raise
        except Exception as error:
            raise MedicalDocumentError("The PDF could not be read.") from error
    else:
        raise MedicalDocumentError("Only text, Markdown, HTML, and PDF are supported.")

    text = clean_text(text)
    if not text:
        raise MedicalDocumentError("No readable text was found in the document.")
    if len(text) > MAX_DOCUMENT_CHARACTERS:
        raise MedicalDocumentError("Extracted text exceeds the 500,000 character limit.")
    return text


def clean_text(text):
    text = html.unescape(text)
    text = text.replace("\x00", " ")
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text, max_words=CHUNK_WORDS, overlap_words=CHUNK_OVERLAP_WORDS):
    if max_words < 1 or overlap_words < 0 or overlap_words >= max_words:
        raise ValueError("Chunk overlap must be non-negative and smaller than chunk size.")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap_words
    return chunks


def _parse_publication_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise MedicalDocumentError("Publication date must use YYYY-MM-DD.") from error


def _embed_chunks(chunks):
    vectors = []
    for batch_start in range(0, len(chunks), 64):
        vectors.extend(ai_service.create_embeddings(chunks[batch_start : batch_start + 64]))
    return vectors


def _index_source(source):
    chunks = chunk_text(source.extracted_text)
    vectors = _embed_chunks(chunks)
    if len(vectors) != len(chunks):
        raise ai_service.AIEmbeddingError()
    source.embedding_model = ai_service.embedding_model_name()
    source.chunks.clear()
    if inspect(source).persistent:
        db.session.flush()
    source.chunks.extend(
        KnowledgeChunk(chunk_index=index, content=chunk, embedding=vectors[index])
        for index, chunk in enumerate(chunks)
    )


def ingest_document(content, filename, metadata):
    if not isinstance(metadata, dict):
        raise MedicalDocumentError("Source metadata is required.")
    title = metadata.get("title")
    version = metadata.get("document_version")
    status = metadata.get("review_status", "pending_review")
    reviewed_by = metadata.get("reviewed_by")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 300:
        raise MedicalDocumentError("Title must contain 1 to 300 characters.")
    if not isinstance(version, str) or not version.strip() or len(version.strip()) > 100:
        raise MedicalDocumentError("Document version must contain 1 to 100 characters.")
    if not isinstance(status, str) or status not in REVIEW_STATUSES:
        raise MedicalDocumentError("Unsupported source review status.")
    if status in INDEXABLE_STATUSES and (
        not isinstance(reviewed_by, str)
        or not reviewed_by.strip()
        or len(reviewed_by.strip()) > 120
    ):
        raise MedicalDocumentError(
            "A reviewer identifier of 1 to 120 characters is required for indexing."
        )

    publisher, original_url = _validate_source(
        metadata.get("publisher"), metadata.get("original_url")
    )
    extracted_text = extract_text(content, filename)
    digest = hashlib.sha256(extracted_text.encode("utf-8")).hexdigest()
    existing = db.session.scalar(
        select(KnowledgeSource).where(
            KnowledgeSource.original_url == original_url,
            KnowledgeSource.document_version == version.strip(),
        )
    )
    if existing is not None:
        if existing.content_sha256 == digest:
            return existing, False
        raise DuplicateDocumentError(
            "This URL and document version already exist with different content. "
            "Use a new document version."
        )

    source = KnowledgeSource(
        title=title.strip(),
        publisher=publisher,
        original_url=original_url,
        publication_date=_parse_publication_date(metadata.get("publication_date")),
        retrieved_at=datetime.now(timezone.utc),
        document_version=version.strip(),
        review_status=status,
        reviewed_by=reviewed_by.strip() if isinstance(reviewed_by, str) and reviewed_by.strip() else None,
        content_sha256=digest,
        is_active=status != "rejected",
        extracted_text=extracted_text,
    )
    if status in INDEXABLE_STATUSES:
        _index_source(source)

    prior_versions = db.session.scalars(
        select(KnowledgeSource).where(
            KnowledgeSource.original_url == original_url,
            KnowledgeSource.is_active.is_(True),
        )
    )
    if status in INDEXABLE_STATUSES:
        for prior in prior_versions:
            prior.is_active = False
    db.session.add(source)
    db.session.commit()
    return source, True


def review_document(source_id, review_status, reviewed_by):
    if not isinstance(review_status, str) or review_status not in INDEXABLE_STATUSES:
        raise MedicalDocumentError(
            "Review status must be editorially_reviewed or clinically_reviewed."
        )
    if (
        not isinstance(reviewed_by, str)
        or not reviewed_by.strip()
        or len(reviewed_by.strip()) > 120
    ):
        raise MedicalDocumentError(
            "A reviewer identifier of 1 to 120 characters is required."
        )
    source = db.session.get(KnowledgeSource, source_id)
    if source is None or not source.is_active:
        raise MedicalDocumentError("Active source document not found.")
    publisher, _ = _validate_source(source.publisher, source.original_url)
    source.publisher = publisher
    source.review_status = review_status
    source.reviewed_by = reviewed_by.strip()
    _index_source(source)
    other_versions = db.session.scalars(
        select(KnowledgeSource).where(
            KnowledgeSource.original_url == source.original_url,
            KnowledgeSource.id != source.id,
            KnowledgeSource.is_active.is_(True),
        )
    )
    for other in other_versions:
        other.is_active = False
    source.is_active = True
    db.session.commit()
    return source


def remove_document(source_id):
    source = db.session.get(KnowledgeSource, source_id)
    if source is None:
        return False
    db.session.delete(source)
    db.session.commit()
    return True
