from datetime import datetime, timezone
from app.services.conversation_service import get_conversation_reply
from flask import Blueprint, abort, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func, select

from app.extensions import db, limiter
from app.models import ChatMessage, ChatSession, KnowledgeChunk, KnowledgeSource
from app.services import ai_service, retrieval_service, safety_service


chat_bp = Blueprint("chat", __name__)
SUPPORTED_LANGUAGES = {"en", "hi", "hinglish"}
MAX_MESSAGE_LENGTH = 4000
MAX_CONTEXT_MESSAGES = 12


@chat_bp.before_request
def require_patient_account():
    if current_user.is_authenticated and current_user.role != "patient":
        abort(403)


def _timestamp(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _serialize_session(session, include_messages=False):
    result = {
        "id": session.id,
        "title": session.title,
        "created_at": _timestamp(session.created_at),
        "updated_at": _timestamp(session.updated_at),
    }
    if include_messages:
        result["messages"] = [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": _timestamp(message.created_at),
                "citations": message.citations or [],
            }
            for message in session.messages
        ]
    return result


def _owned_session(session_id):
    return db.session.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )


@chat_bp.get("/chat")
@login_required
def chat_page():
    indexed_source_count = 0
    embedding_model = ai_service.embedding_model_name()
    if embedding_model:
        indexed_source_count = db.session.scalar(
            select(func.count(func.distinct(KnowledgeSource.id)))
            .select_from(KnowledgeSource)
            .join(KnowledgeChunk)
            .where(
                KnowledgeSource.is_active.is_(True),
                KnowledgeSource.review_status.in_(
                    ("editorially_reviewed", "clinically_reviewed")
                ),
                KnowledgeSource.embedding_model == embedding_model,
            )
        )
    return render_template(
        "chat.html",
        user=current_user,
        ai_chat_configured=ai_service.is_configured(),
        indexed_source_count=indexed_source_count,
        ai_provider=ai_service.selected_provider(),
    )


@chat_bp.get("/api/chat/sessions")
@login_required
@limiter.limit("60 per minute")
def list_sessions():
    sessions = db.session.scalars(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .limit(100)
    )
    return jsonify({"sessions": [_serialize_session(session) for session in sessions]})


@chat_bp.post("/api/chat/sessions")
@login_required
@limiter.limit("20 per minute")
def create_session():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required."}), 400
    title = data.get("title", "New conversation")
    if not isinstance(title, str):
        return jsonify({"error": "Title must be text."}), 400
    title = title.strip() or "New conversation"
    if len(title) > 100:
        return jsonify({"error": "Title must be 100 characters or fewer."}), 400

    session = ChatSession(user_id=current_user.id, title=title)
    db.session.add(session)
    db.session.commit()
    return jsonify({"session": _serialize_session(session)}), 201


@chat_bp.get("/api/chat/sessions/<int:session_id>")
@login_required
@limiter.limit("60 per minute")
def get_session(session_id):
    session = _owned_session(session_id)
    if session is None:
        return jsonify({"error": "Conversation not found."}), 404
    return jsonify({"session": _serialize_session(session, include_messages=True)})


@chat_bp.patch("/api/chat/sessions/<int:session_id>")
@login_required
@limiter.limit("30 per minute")
def rename_session(session_id):
    session = _owned_session(session_id)
    if session is None:
        return jsonify({"error": "Conversation not found."}), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("title"), str):
        return jsonify({"error": "A conversation title is required."}), 400
    title = data["title"].strip()
    if not title or len(title) > 100:
        return jsonify({"error": "Title must contain 1 to 100 characters."}), 400
    session.title = title
    session.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"session": _serialize_session(session)})


@chat_bp.delete("/api/chat/sessions/<int:session_id>")
@login_required
@limiter.limit("30 per minute")
def delete_session(session_id):
    session = _owned_session(session_id)
    if session is None:
        return jsonify({"error": "Conversation not found."}), 404
    db.session.delete(session)
    db.session.commit()
    return jsonify({"deleted": True, "id": session_id})


@chat_bp.post("/api/chat/message")
@login_required
@limiter.limit("10 per minute")
def send_message():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    message = data.get("message")
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Message cannot be empty."}), 400
    message = message.strip()
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({"error": f"Message must be {MAX_MESSAGE_LENGTH} characters or fewer."}), 400

    language = data.get("language", "en")
    if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
        return jsonify({"error": "Choose English, Hindi, or Hinglish."}), 400

    session_id = data.get("session_id")
    session = None
    if session_id is not None:
        if isinstance(session_id, bool) or not isinstance(session_id, int) or session_id < 1:
            return jsonify({"error": "Invalid conversation ID."}), 400
        session = _owned_session(session_id)
        if session is None:
            return jsonify({"error": "Conversation not found."}), 404

    if safety_service.detect_emergency(message):
        response_text = safety_service.emergency_reply(language)
        is_ai_response = False
        safety_notice = "emergency"
        citations = []
        retrieval_status = "bypassed_safety"
    elif safety_service.detect_medication_change_request(message):
        response_text = safety_service.medication_reply(language)
        is_ai_response = False
        safety_notice = "medication"
        citations = []
        retrieval_status = "bypassed_safety"
    elif (conversation_reply := get_conversation_reply(message, language)) is not None:
        response_text = conversation_reply
        is_ai_response = False
        safety_notice = None
        citations = []
        retrieval_status = "bypassed_conversation"
    elif not ai_service.is_configured():
        error = ai_service.AIConfigurationError()
        return jsonify({"error": error.public_message}), error.status_code
    else:
        history = []
        if session is not None:
            recent_messages = db.session.scalars(
                select(ChatMessage)
                .where(ChatMessage.session_id == session.id)
                .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
                .limit(MAX_CONTEXT_MESSAGES)
            ).all()
            history = [
                {"role": item.role, "content": item.content}
                for item in reversed(recent_messages)
            ]
        try:
            if ai_service.selected_provider() == "mock":
                passages = []
                citations = []
                retrieval_status = "demo_mode"
                response_text = ai_service.generate_response(message, history, language)
                is_ai_response = False
                safety_notice = "demo_mode"
            else:
                passages = retrieval_service.retrieve_passages(message)
                citations = retrieval_service.citations_for_passages(passages)
                retrieval_status = "sources_found" if passages else "no_relevant_sources"
            if ai_service.selected_provider() != "mock" and not passages:
                response_text = no_sources_reply(language)
                is_ai_response = False
                safety_notice = "no_sources"
            elif ai_service.selected_provider() != "mock":
                response_text = ai_service.generate_response(
                    message,
                    history,
                    language,
                    retrieved_passages=passages,
                )
                response_text, response_is_safe = safety_service.validate_response(response_text, language)
                is_ai_response = response_is_safe
                safety_notice = None if response_is_safe else "response_safety"
                if not response_is_safe:
                    citations = []
        except ai_service.AIServiceError as error:
            return jsonify({"error": error.public_message}), error.status_code

    if session is None:
        title = message[:97].rstrip()
        if len(message) > 97:
            title = f"{title}..."
        session = ChatSession(user_id=current_user.id, title=title or "New conversation")
        db.session.add(session)
    elif db.session.scalar(
        select(ChatMessage.id).where(ChatMessage.session_id == session.id).limit(1)
    ) is None:
        title = message[:97].rstrip()
        if len(message) > 97:
            title = f"{title}..."
        session.title = title or "New conversation"

    user_record = ChatMessage(session=session, role="user", content=message)
    assistant_record = ChatMessage(
        session=session,
        role="assistant",
        content=response_text,
        citations=citations,
    )
    session.updated_at = datetime.now(timezone.utc)
    db.session.add_all([user_record, assistant_record])
    db.session.commit()

    return jsonify(
        {
            "session": _serialize_session(session),
            "user_message": {
                "id": user_record.id,
                "role": user_record.role,
                "content": user_record.content,
                "created_at": _timestamp(user_record.created_at),
            },
            "assistant_message": {
                "id": assistant_record.id,
                "role": assistant_record.role,
                "content": assistant_record.content,
                "created_at": _timestamp(assistant_record.created_at),
                "is_ai_response": is_ai_response,
                "safety_notice": safety_notice,
                "retrieval_status": retrieval_status,
                "citations": citations,
            },
        }
    )


def no_sources_reply(language):
    replies = {
        "en": (
            "I couldn’t find sufficiently relevant, reviewed medical information in "
            "CareAI’s knowledge base to answer this reliably. I don’t want to guess. "
            "Please consult a qualified healthcare professional for personal guidance."
        ),
        "hi": (
            "CareAI के ज्ञान-संग्रह में इस प्रश्न का विश्वसनीय उत्तर देने के लिए पर्याप्त "
            "समीक्षित चिकित्सा जानकारी नहीं मिली। मैं अनुमान नहीं लगाना चाहता। व्यक्तिगत "
            "सलाह के लिए किसी योग्य स्वास्थ्य पेशेवर से संपर्क करें।"
        ),
        "hinglish": (
            "CareAI ke knowledge base mein is sawal ka reliable answer dene ke liye "
            "sufficient reviewed medical information nahi mili. Main guess nahi karna "
            "chahta. Personal guidance ke liye qualified healthcare professional se salah lein."
        ),
    }
    return replies[language]
