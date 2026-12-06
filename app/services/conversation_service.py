
import re
import unicodedata


GREETINGS = {
    "hi", "hii", "hiii", "hello", "hey", "heyy",
    "good morning", "good afternoon", "good evening",
    "namaste", "namaskar",
}

THANKS = {
    "thanks", "thank you", "thankyou", "thx",
}

GOODBYES = {
    "bye", "goodbye", "see you", "see you later",
}


def get_conversation_reply(message, language="en"):
    """Return a simple conversational reply, or None for other messages."""

    normalized = unicodedata.normalize("NFKC", message).casefold().strip()
    normalized = re.sub(r"[.!?,।]+$", "", normalized).strip()

    if normalized in GREETINGS:
        replies = {
            "en": "Hello! 👋 Welcome to CareAI. I can help with general health information. What would you like to know?",
            "hi": "नमस्ते! 👋 CareAI में आपका स्वागत है। मैं सामान्य स्वास्थ्य संबंधी जानकारी में मदद कर सकता हूँ। आप क्या जानना चाहेंगे?",
            "hinglish": "Hey! 👋 CareAI mein welcome! Main general health information mein help kar sakta hoon. Aap kya jaana chahenge?",
        }
        return replies.get(language, replies["en"])

    if normalized in THANKS:
        replies = {
            "en": "You're welcome! 😊 Let me know if you have another health-related question.",
            "hi": "आपका स्वागत है! 😊 अगर आपका कोई और स्वास्थ्य संबंधी सवाल है, तो पूछ सकते हैं।",
            "hinglish": "You're welcome! 😊 Koi aur health-related question ho toh pooch sakte hain.",
        }
        return replies.get(language, replies["en"])

    if normalized in GOODBYES:
        replies = {
            "en": "Goodbye! 👋 Take care and stay healthy.",
            "hi": "अलविदा! 👋 अपना ध्यान रखें और स्वस्थ रहें।",
            "hinglish": "Bye! 👋 Apna khayal rakhna aur healthy rehna.",
        }
        return replies.get(language, replies["en"])

    return None
