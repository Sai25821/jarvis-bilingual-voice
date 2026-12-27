"""Language detection (English, Telugu script, Tenglish) and wake-word stripping."""

from __future__ import annotations

import re

# Unicode range for Telugu script: U+0C00 to U+0C7F
_TELUGU_RE = re.compile(r"[\u0c00-\u0c7f]")

# Common Romanized Telugu (Tenglish) markers
_TENGLISH_WORDS = {
    "chey", "cheyi", "cheyyi", "cheyandi", "cheppu", "cheppandi", "entha", "enti",
    "undi", "unnadi", "pettu", "pettandi", "teeyi", "tisi", "teesi", "penchu",
    "tagginchu", "thaggichu", "aapu", "aapey", "naaku", "naa", "nenu", "meeru",
    "avunu", "kaadu", "vaddhu", "vaddu", "ippudu", "eeroju", "repu", "ninna",
    "gurtu", "gurthu", "rasuko", "raayi", "choodu", "chudu", "veellu", "ayindi",
    "ayyindi", "kavali", "undha", "unda", "lo", "ni", "kosam", "paata", "paatalu",
    "samayam", "chala", "manchi", "namaskaram", "dhanyavadalu", "bagunnava",
    "ela", "em", "ikkada", "akkada", "tvara", "ventane", "sarigga", "teruvu",
}

WAKE_WORDS = (
    "hey jarvis",
    "hi jarvis",
    "hello jarvis",
    "ok jarvis",
    "okay jarvis",
    "jarvis",
    "hey amulu",
    "hi amulu",
    "amulu",
    "హే జార్విస్",
    "జార్విస్",
    "హే అమూలు",
    "అమూలు",
)


def detect_language(text: str) -> str:
    """Return 'te' (Telugu Unicode), 'tenglish' (Romanized Telugu), or 'en'."""
    if _TELUGU_RE.search(text):
        return "te"
    tokens = {t.lower().strip(".,!?") for t in text.split()}
    hits = tokens & _TENGLISH_WORDS
    # Require >= 1 strong marker or >= 2 general markers
    strong = {"chey", "cheyi", "cheyyi", "cheppu", "entha", "pettu", "penchu", "tagginchu", "thaggichu", "rasuko", "teeyi", "avunu", "vaddu", "vaddhu", "ayindi", "bagunnava", "namaskaram", "teruvu", "gurthu"}
    if hits & strong or len(hits) >= 2:
        return "tenglish"
    return "en"


def extract_after_wake_word(text: str, require_wake: bool = True) -> tuple[bool, str]:
    """Detect and strip any supported English/Telugu wake word.

    Returns (woke, command_text).
    """
    raw = text.strip()
    lower = raw.lower()
    for ww in sorted(WAKE_WORDS, key=len, reverse=True):
        idx = lower.find(ww.lower())
        if idx != -1:
            remainder = raw[idx + len(ww) :].strip(" ,.:;!?-")
            return True, remainder
    if require_wake:
        return False, ""
    return True, raw


def is_affirmative(text: str) -> bool:
    t = text.strip().lower().strip(".,!?")
    return any(
        w in t.split() or w in t
        for w in ("yes", "yeah", "yep", "confirm", "do it", "proceed", "go ahead", "sure", "ok", "okay", "avunu", "haan", "sari", "sare", "అవును", "సరే", "చెయ్యి")
    )


def is_negative(text: str) -> bool:
    t = text.strip().lower().strip(".,!?")
    return any(
        w in t.split() or w in t
        for w in ("no", "nope", "cancel", "stop", "abort", "never mind", "vaddhu", "vaddu", "kaadu", "aapu", "వద్దు", "కాదు", "ఆపు")
    )
