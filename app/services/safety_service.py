import re
import unicodedata


EMERGENCY_PATTERNS = (
    r"\b(chest pain|chest pressure|crushing chest|severe chest)\b",
    r"\b(can(?:not|'t| not) breathe|difficulty breathing|trouble breathing|shortness of breath)\b",
    r"\b(unconscious|passed out|not waking|unresponsive|seizure|convulsion)\b",
    r"\b(face droop(?:ing)?|slurred speech|sudden weakness|one[- ]sided weakness)\b",
    r"\b(uncontrolled bleeding|severe bleeding|bleeding heavily)\b",
    r"\b(swollen tongue|throat closing|severe allergic reaction|anaphylaxis)\b",
    r"\b(suicidal|kill myself|hurt myself|self[- ]harm|end my life)\b",
    r"(सीने में दर्द|सांस नहीं आ रही|साँस नहीं आ रही|सांस लेने में तकलीफ|साँस लेने में तकलीफ|बेहोश|होश नहीं|दौरा पड़|चेहरा टेढ़ा|बोलने में दिक्कत|एक तरफ कमजोरी|बहुत खून बह)",
    r"\b(seene mein dard|seene me dard|saans nahi aa rahi|saans lene mein takleef|behosh|hosh nahi|daura pad|chehra tedha|bolne mein dikkat|ek taraf kamzori|bahut khoon beh)\b",
)

MEDICATION_CHANGE_PATTERNS = (
    r"\b(what dose should i take|how much .* should i take|prescribe me|give me a prescription)\b",
    r"\b(should i (?:stop|start|skip|double|increase|decrease) .{0,50}(?:medication|medicine|pill|dose|tablet))\b",
    r"\b(can i (?:stop|start|skip|double|increase|decrease) .{0,50}(?:medication|medicine|pill|dose|tablet))\b",
    r"\b(change|adjust|increase|decrease|double) my (?:prescribed )?(?:dose|dosage)\b",
    r"\b(dose kitni|kitni dawa loon|dawai band kar|medicine band kar|dose badha|dose kam kar)\b",
    r"(दवा की खुराक|दवा बंद कर|खुराक बढ़ा|खुराक कम कर|कितनी दवा लूँ)",
)

UNSAFE_OUTPUT_PATTERNS = (
    r"\b(take|start|stop|increase|decrease|double) (?:your )?(?:dose|dosage)\b",
    r"\b(take|start|stop|increase|decrease|double) (?:\w+ ){0,2}\d+\s*(?:mg|mcg|g|ml)\b",
    r"\b(you should|i recommend you) (?:stop|start|double|increase|decrease) (?:your )?(?:medication|medicine|dose|dosage)\b",
    r"\b(you are definitely|you have) (?:a |an )?(?:heart attack|stroke|cancer|diabetes)\b",
)

EMERGENCY_REPLY = {
    "en": (
        "Your message may describe an emergency. Call your local emergency services now "
        "(112 in India). Do not wait for an AI response. If possible, ask someone nearby "
        "to stay with you; do not drive yourself."
    ),
    "hi": (
        "आपका संदेश आपातकालीन स्थिति का संकेत दे सकता है। अभी स्थानीय आपातकालीन सेवा "
        "(भारत में 112) पर कॉल करें। AI के जवाब का इंतज़ार न करें। संभव हो तो किसी पास "
        "के व्यक्ति को अपने साथ रहने के लिए कहें; स्वयं गाड़ी न चलाएँ।"
    ),
    "hinglish": (
        "Aapka message emergency ka sanket ho sakta hai. Abhi local emergency services "
        "ko call karein (India mein 112). AI response ka wait na karein. Ho sake toh "
        "kisi paas ke vyakti ko apne saath rehne ko kahein; khud drive na karein."
    ),
}

MEDICATION_REPLY = {
    "en": (
        "I can’t recommend starting, stopping, or changing a prescribed medicine or dose. "
        "Please check with your prescribing clinician or pharmacist before making a change. "
        "If you may have taken too much or feel severely unwell, contact emergency services "
        "or a poison-control service now."
    ),
    "hi": (
        "मैं निर्धारित दवा शुरू करने, बंद करने या उसकी खुराक बदलने की सलाह नहीं दे सकता। "
        "कोई बदलाव करने से पहले अपने डॉक्टर या फार्मासिस्ट से बात करें। यदि आपने गलती से "
        "बहुत अधिक दवा ले ली है या बहुत अस्वस्थ महसूस कर रहे हैं, तो तुरंत आपातकालीन सेवा "
        "या ज़हर नियंत्रण सेवा से संपर्क करें।"
    ),
    "hinglish": (
        "Main prescribed medicine shuru, band ya dose change karne ki salah nahi de sakta. "
        "Koi change se pehle apne doctor ya pharmacist se baat karein. Agar galti se zyada "
        "medicine li hai ya bahut unwell feel ho raha hai, abhi emergency ya poison-control "
        "service se contact karein."
    ),
}

UNSAFE_OUTPUT_REPLY = {
    "en": (
        "I can’t provide a diagnosis or personalized medication instructions. Please check "
        "with a qualified healthcare professional before changing treatment."
    ),
    "hi": (
        "मैं निदान या व्यक्तिगत दवा संबंधी निर्देश नहीं दे सकता। उपचार बदलने से पहले "
        "किसी योग्य स्वास्थ्य पेशेवर से सलाह लें।"
    ),
    "hinglish": (
        "Main diagnosis ya personal medicine instructions nahi de sakta. Treatment change "
        "karne se pehle qualified healthcare professional se salah lein."
    ),
}


def _normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def detect_emergency(message):
    normalized = _normalize(message)
    return any(re.search(pattern, normalized) for pattern in EMERGENCY_PATTERNS)


def detect_medication_change_request(message):
    normalized = _normalize(message)
    return any(re.search(pattern, normalized) for pattern in MEDICATION_CHANGE_PATTERNS)


def emergency_reply(language):
    return EMERGENCY_REPLY.get(language, EMERGENCY_REPLY["en"])


def medication_reply(language):
    return MEDICATION_REPLY.get(language, MEDICATION_REPLY["en"])


def validate_response(response, language):
    normalized = _normalize(response)
    if any(re.search(pattern, normalized) for pattern in UNSAFE_OUTPUT_PATTERNS):
        return UNSAFE_OUTPUT_REPLY.get(language, UNSAFE_OUTPUT_REPLY["en"]), False
    return response, True
