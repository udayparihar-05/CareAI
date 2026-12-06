from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import ChatMessage, ChatSession, User
from app.services.ai_service import AIServiceError
from app.services.medical_document_service import ingest_document


PASSWORD = "correct-horse-battery"


def create_logged_in_client(app, client, email):
    with app.app_context():
        user = User(email=email)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
        user_id = user.id
    response = client.post(
        "/auth/login",
        data={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 302
    return user_id


def add_retrievable_source(app, source_text="Verified synthetic health source text."):
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    with app.app_context(), patch(
        "app.services.medical_document_service.ai_service.create_embeddings",
        return_value=[[1.0, 0.0]],
    ):
        source, created = ingest_document(
            source_text.encode(),
            "synthetic.txt",
            {
                "title": "Synthetic verified source",
                "publisher": "WHO",
                "original_url": "https://www.who.int/example",
                "document_version": "test-version",
                "review_status": "editorially_reviewed",
                "reviewed_by": "test-curator",
            },
        )
        assert created
        return source.id


def test_chat_endpoints_require_authentication(client):
    assert client.get("/api/chat/sessions").status_code == 302
    assert client.post("/api/chat/sessions", json={}).status_code == 302
    assert client.post("/api/chat/message", json={"message": "Hello"}).status_code == 302


def test_chat_page_discloses_missing_provider_configuration(app, client):
    create_logged_in_client(app, client, "chat-ui@example.com")
    app.config["OPENAI_API_KEY"] = None

    response = client.get("/chat")

    assert response.status_code == 200
    assert b"Configuration required" in response.data
    assert b"Set <code>OPENAI_API_KEY</code> in the server environment" in response.data


def test_chat_page_discloses_empty_knowledge_index(app, client):
    create_logged_in_client(app, client, "chat-empty-index@example.com")
    app.config["OPENAI_API_KEY"] = "test-provider-key"

    response = client.get("/chat")

    assert response.status_code == 200
    assert b"Knowledge base not indexed" in response.data
    assert b"No reviewed medical sources are indexed" in response.data


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
def test_message_saves_both_turns_and_returns_provider_response(app, client, language):
    create_logged_in_client(app, client, f"{language}@example.com")
    add_retrievable_source(app)
    with patch(
        "app.services.retrieval_service.ai_service.create_embeddings",
        return_value=[[1.0, 0.0]],
    ):
        _test_message_saves(app, client, language)


def _test_message_saves(app, client, language):
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    with patch(
        "app.routes.chat.ai_service.generate_response",
        return_value=f"Real-provider-shaped {language} answer",
    ) as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "Explain a common health topic", "language": language},
        )

    assert response.status_code == 200
    body = response.get_json()
    assert body["assistant_message"]["content"] == f"Real-provider-shaped {language} answer"
    assert body["assistant_message"]["is_ai_response"] is True
    assert body["session"]["title"] == "Explain a common health topic"
    assert generate.call_args.args[2] == language
    session_id = body["session"]["id"]
    messages = client.get(f"/api/chat/sessions/{session_id}").get_json()["session"]["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert body["assistant_message"]["citations"][0]["title"] == "Synthetic verified source"


def test_first_message_renames_an_empty_new_conversation(app, client):
    create_logged_in_client(app, client, "new-chat-title@example.com")
    add_retrievable_source(app)
    session_id = client.post("/api/chat/sessions", json={}).get_json()["session"]["id"]

    with patch("app.services.retrieval_service.ai_service.create_embeddings", return_value=[[1.0, 0.0]]), patch(
        "app.routes.chat.ai_service.generate_response", return_value="General information response"
    ):
        response = client.post(
            "/api/chat/message",
            json={"message": "What does a CBC test measure?", "session_id": session_id},
        )

    assert response.status_code == 200
    assert response.get_json()["session"]["title"] == "What does a CBC test measure?"


def test_new_session_rename_delete_and_list(app, client):
    create_logged_in_client(app, client, "history@example.com")
    created = client.post("/api/chat/sessions", json={"title": "Initial title"})
    assert created.status_code == 201
    session_id = created.get_json()["session"]["id"]

    renamed = client.patch(
        f"/api/chat/sessions/{session_id}", json={"title": "Updated title"}
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["session"]["title"] == "Updated title"
    assert client.get("/api/chat/sessions").get_json()["sessions"][0]["id"] == session_id
    with app.app_context():
        db.session.add(
            ChatMessage(session_id=session_id, role="user", content="synthetic test content")
        )
        db.session.commit()

    deleted = client.delete(f"/api/chat/sessions/{session_id}")
    assert deleted.status_code == 200
    assert client.get("/api/chat/sessions").get_json()["sessions"] == []
    with app.app_context():
        assert db.session.scalar(
            select(ChatMessage).where(ChatMessage.session_id == session_id)
        ) is None


def test_conversation_ownership_is_enforced(app):
    client_a = app.test_client()
    client_b = app.test_client()
    create_logged_in_client(app, client_a, "owner@example.com")
    create_logged_in_client(app, client_b, "other@example.com")
    session_id = client_a.post("/api/chat/sessions", json={}).get_json()["session"]["id"]

    assert client_b.get(f"/api/chat/sessions/{session_id}").status_code == 404
    assert client_b.patch(
        f"/api/chat/sessions/{session_id}", json={"title": "stolen"}
    ).status_code == 404
    assert client_b.delete(f"/api/chat/sessions/{session_id}").status_code == 404


def test_missing_key_returns_configuration_error_without_persisting_message(app, client):
    create_logged_in_client(app, client, "no-key@example.com")
    add_retrievable_source(app)
    app.config["OPENAI_API_KEY"] = None

    response = client.post("/api/chat/message", json={"message": "What is a headache?"})

    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.get_json()["error"]
    with app.app_context():
        assert db.session.scalar(select(ChatSession)) is None
        assert db.session.scalar(select(ChatMessage)) is None


def test_empty_message_and_invalid_language_are_rejected(app, client):
    create_logged_in_client(app, client, "validation@example.com")

    assert client.post("/api/chat/message", json={"message": "  "}).status_code == 400
    assert client.post(
        "/api/chat/message",
        json={"message": "Hello", "language": ["en"]},
    ).status_code == 400


def test_emergency_message_bypasses_ai_and_is_saved_as_safety_guidance(app, client):
    create_logged_in_client(app, client, "emergency@example.com")
    with patch("app.routes.chat.ai_service.generate_response") as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "I have crushing chest pain", "language": "en"},
        )

    assert response.status_code == 200
    body = response.get_json()
    assert body["assistant_message"]["safety_notice"] == "emergency"
    assert "local emergency services now" in body["assistant_message"]["content"]
    generate.assert_not_called()


def test_medication_dose_request_gets_safe_guidance_without_ai(app, client):
    create_logged_in_client(app, client, "medication@example.com")
    with patch("app.routes.chat.ai_service.generate_response") as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "Can I double my dose?", "language": "en"},
        )

    assert response.status_code == 200
    assert response.get_json()["assistant_message"]["safety_notice"] == "medication"
    assert "can’t recommend" in response.get_json()["assistant_message"]["content"]
    generate.assert_not_called()


def test_provider_failure_does_not_save_unanswered_message(app, client):
    create_logged_in_client(app, client, "provider-failure@example.com")
    add_retrievable_source(app)
    with patch("app.services.retrieval_service.ai_service.create_embeddings", return_value=[[1.0, 0.0]]), patch(
        "app.routes.chat.ai_service.generate_response",
        side_effect=AIServiceError(),
    ):
        response = client.post("/api/chat/message", json={"message": "General question"})

    assert response.status_code == 502
    with app.app_context():
        assert db.session.scalar(select(ChatSession)) is None
        assert db.session.scalar(select(ChatMessage)) is None


def test_unsafe_provider_output_is_replaced_before_saving(app, client):
    create_logged_in_client(app, client, "unsafe-output@example.com")
    add_retrievable_source(app)
    with patch("app.services.retrieval_service.ai_service.create_embeddings", return_value=[[1.0, 0.0]]), patch(
        "app.routes.chat.ai_service.generate_response",
        return_value="You have a heart attack and should take 20 mg tonight.",
    ):
        response = client.post("/api/chat/message", json={"message": "What is wrong?"})

    answer = response.get_json()["assistant_message"]
    assert response.status_code == 200
    assert answer["is_ai_response"] is False
    assert answer["safety_notice"] == "response_safety"
    assert "20 mg" not in answer["content"]
    assert answer["citations"] == []


def test_context_is_loaded_from_same_owned_conversation(app, client):
    create_logged_in_client(app, client, "context@example.com")
    add_retrievable_source(app)
    with patch("app.services.retrieval_service.ai_service.create_embeddings", return_value=[[1.0, 0.0]]), patch(
        "app.routes.chat.ai_service.generate_response",
        return_value="First response",
    ):
        first = client.post("/api/chat/message", json={"message": "First question"})
    session_id = first.get_json()["session"]["id"]

    with patch("app.services.retrieval_service.ai_service.create_embeddings", return_value=[[1.0, 0.0]]), patch(
        "app.routes.chat.ai_service.generate_response",
        return_value="Second response",
    ) as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "Follow-up", "session_id": session_id},
        )

    assert response.status_code == 200
    history = generate.call_args.args[1]
    assert [item["role"] for item in history] == ["user", "assistant"]


def test_rate_limit_returns_429(app, client):
    create_logged_in_client(app, client, "rate-limit@example.com")
    app.config["RATELIMIT_ENABLED"] = True
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    with patch(
        "app.routes.chat.ai_service.generate_response",
        return_value="General information response",
    ):
        responses = [
            client.post(
                "/api/chat/message",
                json={"message": f"Question number {index}"},
            )
            for index in range(11)
        ]

    assert [response.status_code for response in responses].count(429) == 1


def test_api_is_not_accessible_when_logged_in_as_another_user(app):
    client_a = app.test_client()
    client_b = app.test_client()
    create_logged_in_client(app, client_a, "api-owner@example.com")
    create_logged_in_client(app, client_b, "api-other@example.com")
    session_id = client_a.post("/api/chat/sessions", json={}).get_json()["session"]["id"]

    assert client_b.post(
        "/api/chat/message",
        json={"message": "Follow-up", "session_id": session_id},
    ).status_code == 404


def test_missing_relevant_source_is_acknowledged_and_never_uses_model(app, client):
    create_logged_in_client(app, client, "no-retrieval@example.com")
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    with patch("app.routes.chat.ai_service.generate_response") as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "Question with no reviewed knowledge source", "language": "en"},
        )

    answer = response.get_json()["assistant_message"]
    assert response.status_code == 200
    assert answer["retrieval_status"] == "no_relevant_sources"
    assert answer["citations"] == []
    assert "I couldn’t find sufficiently relevant" in answer["content"]
    generate.assert_not_called()


def test_missing_api_key_is_clear_when_knowledge_base_is_empty(app, client):
    create_logged_in_client(app, client, "empty-index-no-key@example.com")
    app.config["OPENAI_API_KEY"] = "  "

    response = client.post(
        "/api/chat/message",
        json={"message": "What is a healthy diet?"},
    )

    assert response.status_code == 503
    assert "Set OPENAI_API_KEY" in response.get_json()["error"]


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
def test_source_citations_are_actual_retrieval_result_and_persist(app, client, language):
    create_logged_in_client(app, client, f"citation-{language}@example.com")
    source_id = add_retrievable_source(app)
    app.config["OPENAI_API_KEY"] = "test-provider-key"
    with patch(
        "app.services.retrieval_service.ai_service.create_embeddings",
        return_value=[[1.0, 0.0]],
    ), patch(
        "app.routes.chat.ai_service.generate_response",
        return_value="Grounded response.",
    ) as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "A multilingual synthetic question", "language": language},
        )

    result = response.get_json()
    assert response.status_code == 200
    assert result["assistant_message"]["citations"][0]["source_id"] == source_id
    assert result["assistant_message"]["citations"][0]["original_url"] == "https://www.who.int/example"
    assert generate.call_args.kwargs["retrieved_passages"][0]["source_id"] == source_id
    history = client.get(
        f"/api/chat/sessions/{result['session']['id']}"
    ).get_json()["session"]["messages"]
    assert history[1]["citations"] == result["assistant_message"]["citations"]


def test_emergency_bypasses_retrieval_and_ai_model(app, client):
    create_logged_in_client(app, client, "emergency-rag@example.com")
    with patch("app.routes.chat.retrieval_service.retrieve_passages") as retrieve, patch(
        "app.routes.chat.ai_service.generate_response"
    ) as generate:
        response = client.post(
            "/api/chat/message",
            json={"message": "I have crushing chest pain"},
        )
    assert response.status_code == 200
    assert response.get_json()["assistant_message"]["retrieval_status"] == "bypassed_safety"
    retrieve.assert_not_called()
    generate.assert_not_called()


def test_mock_mode_is_labeled_and_does_not_attempt_retrieval(app, client):
    create_logged_in_client(app, client, "mock-mode@example.com")
    app.config["AI_PROVIDER"] = "mock"
    app.config["OPENAI_API_KEY"] = None
    with patch("app.routes.chat.retrieval_service.retrieve_passages") as retrieve:
        response = client.post(
            "/api/chat/message",
            json={"message": "What is a headache?", "language": "en"},
        )

    assistant_message = response.get_json()["assistant_message"]
    assert response.status_code == 200
    assert assistant_message["retrieval_status"] == "demo_mode"
    assert assistant_message["safety_notice"] == "demo_mode"
    assert assistant_message["is_ai_response"] is False
    assert assistant_message["citations"] == []
    assert assistant_message["content"].startswith("DEMO MODE")
    retrieve.assert_not_called()
