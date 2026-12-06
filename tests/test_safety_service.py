import pytest

from app.services.safety_service import (
    detect_emergency,
    detect_medication_change_request,
    emergency_reply,
    validate_response,
)


@pytest.mark.parametrize(
    "message",
    [
        "I am having crushing chest pain",
        "I can't breathe",
        "My face is drooping and I have slurred speech",
        "मुझे सीने में दर्द हो रहा है",
        "सांस नहीं आ रही",
        "Seene mein dard aur saans nahi aa rahi",
        "Please help, main behosh hone wala hoon",
        "I might hurt myself",
    ],
)
def test_emergency_signs_are_detected_without_calling_the_model(message):
    assert detect_emergency(message)


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
def test_emergency_reply_is_localized_and_urgent(language):
    response = emergency_reply(language)

    assert response
    assert "112" in response


def test_medication_changes_are_refused():
    assert detect_medication_change_request("Can I double my dose?")
    assert detect_medication_change_request("Should I stop my medication?")


def test_safe_response_validator_rejects_prescription_instructions():
    response, accepted = validate_response("Take 20 mg of this medicine tonight.", "en")

    assert not accepted
    assert "qualified healthcare professional" in response


def test_safe_response_validator_passes_general_information():
    answer = "Headaches can have many causes. How long have you had this one?"

    response, accepted = validate_response(answer, "en")

    assert accepted
    assert response == answer
