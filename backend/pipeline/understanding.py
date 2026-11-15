"""Small, fast text helpers (no LLM): caller's name, email address, phone numbers."""

import re

_NAME_PATTERNS = [
    r"\b(?:main|mai)\s+([a-z]+(?:\s+[a-z]+)?)\s+(?:bol|baat)\s+(?:raha|rahi)",
    r"\bmera\s+naam\s+([a-z]+(?:\s+[a-z]+)?)",
    r"\bmy\s+name\s+is\s+([a-z]+(?:\s+[a-z]+)?)",
    r"\b(?:this\s+is|i\s+am|i'm)\s+([a-z]+(?:\s+[a-z]+)?)(?:\s+(?:from|here|calling|speaking))?",
    r"मैं\s+([ऀ-ॿ]+(?:\s+[ऀ-ॿ]+)?)\s+(?:बोल|बात)",
    r"मेरा\s+नाम\s+([ऀ-ॿ]+)",
]
_NOT_NAMES = {"calling", "speaking", "here", "fine", "good", "busy", "free", "the", "a", "an", "from", "aapka",
              "aapse", "unse", "just", "about", "for", "to", "regarding", "with", "on", "not", "very", "so", "also", "going", "trying", "looking", "interested"}


def extract_name(text: str) -> str | None:
    t = text.lower()
    for pattern in _NAME_PATTERNS:
        m = re.search(pattern, t)
        if not m:
            continue
        raw = m.group(1).split()
        if raw[0] in _NOT_NAMES:  # "I am calling about..." is not a name
            continue
        words = [raw[0]] + [w for w in raw[1:2] if w not in _NOT_NAMES]
        return " ".join(w.capitalize() for w in words)
    return None


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def extract_email(text: str) -> str | None:
    m = _EMAIL.search(text)
    return m.group(0) if m else None


def normalize_phone(raw: str | None) -> str | None:
    """'+91 98765-43210', '09876543210', '9876543210', 'whatsapp:+91...' -> '+919876543210'."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return "+91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "+91" + digits[1:]
    if len(digits) >= 11:
        return "+" + digits
    return None
