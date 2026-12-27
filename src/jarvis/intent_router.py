"""Bilingual English + Telugu Unicode + Tenglish (code-mixed) intent router."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Map English, Telugu script, and Tenglish aliases to canonical app/site keys
APP_ALIASES: dict[str, str] = {
    "chrome": "chrome", "google chrome": "chrome", "క్రోమ్": "chrome", "బ్రౌజర్": "chrome",
    "edge": "edge", "microsoft edge": "edge", "ఎడ్జ్": "edge",
    "notepad": "notepad", "నోట్‌ప్యాడ్": "notepad", "నోట్ప్యాడ్": "notepad",
    "calculator": "calculator", "calc": "calculator", "కాలిక్యులేటర్": "calculator",
    "explorer": "explorer", "file explorer": "explorer", "files": "explorer", "ఫైల్స్": "explorer",
    "settings": "settings", "సెట్టింగ్స్": "settings",
    "terminal": "terminal", "టెర్మినల్": "terminal",
    "vscode": "vscode", "vs code": "vscode", "code": "vscode", "విఎస్ కోడ్": "vscode",
    "task manager": "task manager", "టాస్క్ మేనేజర్": "task manager",
    "spotify": "spotify", "స్పాటిఫై": "spotify",
    "word": "word", "excel": "excel",
}

SITE_ALIASES: dict[str, str] = {
    "youtube": "youtube", "యూట్యూబ్": "youtube",
    "google": "google", "గూగుల్": "google",
    "github": "github", "గిట్‌హబ్": "github", "గిట్హబ్": "github",
    "linkedin": "linkedin", "లింక్డ్‌ఇన్": "linkedin", "లింక్డ్ఇన్": "linkedin",
    "gmail": "gmail", "email": "gmail", "జీమెయిల్": "gmail",
    "drive": "drive", "google drive": "drive", "డ్రైవ్": "drive",
    "portfolio": "portfolio", "my portfolio": "portfolio", "పోర్ట్‌ఫోలియో": "portfolio", "పోర్ట్ఫోలియో": "portfolio",
    "chatgpt": "chatgpt", "maps": "maps", "whatsapp": "whatsapp", "వాట్సాప్": "whatsapp",
}


@dataclass(frozen=True)
class ParsedIntent:
    intent: str
    params: dict[str, Any] = field(default_factory=dict)


def _match_minutes(text: str) -> int | None:
    m = re.search(r"(\d+)\s*(min|minute|minutes|నిమిష|నిమిషాలు|నిమిషం)", text, re.I)
    if m:
        return int(m.group(1))
    m_sec = re.search(r"(\d+)\s*(sec|second|seconds|సెకన్)", text, re.I)
    if m_sec:
        return max(1, int(m_sec.group(1)) // 60)
    return None


def parse_intent(text: str) -> ParsedIntent:
    raw = text.strip()
    low = raw.lower()

    # Greetings / Status
    if any(k in low for k in ("how are you", "bagunnava", "బాగున్నావా", "good morning", "good evening", "namaskaram", "నమస్కారం", "hello", "hi there")):
        return ParsedIntent("greeting")

    # Gratitude
    if any(k in low for k in ("thank you", "thanks", "dhanyavadalu", "ధన్యవాదాలు")):
        return ParsedIntent("thanks")

    # Time & Date
    if any(k in low for k in ("what time", "time is it", "current time", "time entha", "samayam", "టైమ్ ఎంత", "టైం ఎంత", "సమయం ఎంత")) or low in {"time", "టైమ్"}:
        return ParsedIntent("get_time")
    if any(k in low for k in ("what date", "today's date", "date entha", "eeroju date", "తేదీ", "ఈరోజు తేదీ", "what day")):
        return ParsedIntent("get_date")

    # Battery & System Vitals
    if any(k in low for k in ("battery", "charge", "బ్యాటరీ", "చార్జింగ్")):
        return ParsedIntent("get_battery")
    if any(k in low for k in ("cpu", "ram", "memory", "system status", "system vitals", "సిస్టమ్ స్టేటస్", "laptop status", "performance")):
        return ParsedIntent("get_vitals")

    # Volume & Media Controls
    if any(k in low for k in ("mute", "unmute", "మ్యూట్", "sound off", "sound aapa")):
        return ParsedIntent("volume_mute")
    if any(k in low for k in ("volume up", "increase volume", "louder", "volume penchu", "sound penchu", "వాల్యూమ్ పెంచు", "సౌండ్ పెంచు")):
        return ParsedIntent("volume_up")
    if any(k in low for k in ("volume down", "decrease volume", "quieter", "lower volume", "volume tagginchu", "volume thaggichu", "sound tagginchu", "వాల్యూమ్ తగ్గించు", "సౌండ్ తగ్గించు")):
        return ParsedIntent("volume_down")
    if any(k in low for k in ("next song", "next track", "skip song", "next paata", "తర్వాతి పాట", "నెక్స్ట్ సాంగ్")):
        return ParsedIntent("media_next")
    if any(k in low for k in ("pause", "play music", "resume music", "stop music", "paata aapu", "పాట ఆపు", "పాజ్", "ప్లే")):
        return ParsedIntent("media_play_pause")

    # Screenshot
    if any(k in low for k in ("screenshot", "screen shot", "capture screen", "స్క్రీన్ షాట్", "స్క్రీన్‌షాట్")):
        return ParsedIntent("take_screenshot")

    # High-risk OS actions (gated by SafetyGate!)
    if any(k in low for k in ("shutdown", "shut down", "turn off laptop", "power off", "షట్‌డౌన్", "షట్డౌన్", "ఆఫ్ చెయ్")):
        return ParsedIntent("system_shutdown")
    if any(k in low for k in ("restart", "reboot", "రీస్టార్ట్")):
        return ParsedIntent("system_restart")
    if any(k in low for k in ("sleep mode", "go to sleep", "put laptop to sleep", "స్లీప్ మోడ్")):
        return ParsedIntent("system_sleep")
    if any(k in low for k in ("lock laptop", "lock screen", "lock computer", "ల్యాప్‌టాప్ లాక్", "లాక్ చెయ్")):
        return ParsedIntent("system_lock")

    # Notes & Reminders
    note_m = re.search(r"(?:take a note|note down|save note|note|rasuko|నోట్ రాసుకో|నోట్స్)\s*[:\-]?\s*(.+)", raw, re.I)
    if note_m and not any(k in low for k in ("show notes", "list notes", "read notes", "my notes", "నా నోట్స్")):
        return ParsedIntent("add_note", {"content": note_m.group(1).strip()})
    if any(k in low for k in ("show notes", "list notes", "read notes", "my notes", "నోట్స్ చూపించు", "నా నోట్స్")):
        return ParsedIntent("list_notes")

    rem_m = re.search(r"(?:remind me to|add reminder|set reminder|reminder|gurthu chey|గుర్తు చెయ్|రిమైండర్)\s*[:\-]?\s*(.+)", raw, re.I)
    if rem_m and not any(k in low for k in ("show reminders", "list reminders", "my reminders")):
        return ParsedIntent("add_reminder", {"text": rem_m.group(1).strip()})
    if any(k in low for k in ("show reminders", "list reminders", "my reminders", "రిమైండర్లు చూపించు")):
        return ParsedIntent("list_reminders")

    # Timer
    if any(k in low for k in ("timer", "టైమర్")):
        mins = _match_minutes(raw) or 5
        return ParsedIntent("set_timer", {"minutes": mins})

    # YouTube Search & Play (EN + Telugu + Tenglish)
    yt_m = re.search(r"(?:play|search youtube for|youtube lo|యూట్యూబ్‌లో|యూట్యూబ్ లో)\s+(.+?)(?:\s+(?:on youtube|in youtube|pettu|పెట్టు))?$", raw, re.I)
    if yt_m and ("youtube" in low or "యూట్యూబ్" in low or low.startswith("play ")):
        query = yt_m.group(1).strip()
        if query and query.lower() not in {"music", "song"}:
            return ParsedIntent("search_youtube", {"query": query})

    # Google Search
    g_m = re.search(r"(?:search google for|search for|google lo|look up|గూగుల్ లో|వెతుకు)\s+(.+?)(?:\s+(?:on google|in google|chudu|చూడు))?$", raw, re.I)
    if g_m:
        return ParsedIntent("search_google", {"query": g_m.group(1).strip()})

    # Open App or Website (EN + Telugu + Tenglish)
    if any(k in low for k in ("open", "launch", "start", "teruvu", "ఓపెన్", "తెరువు")):
        for alias, canonical in sorted(SITE_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True):
            if alias in low:
                return ParsedIntent("open_site", {"site": canonical})
        for alias, canonical in sorted(APP_ALIASES.items(), key=lambda kv: len(kv[0]), reverse=True):
            if alias in low:
                return ParsedIntent("open_app", {"app": canonical})

    # Help
    if any(k in low for k in ("what can you do", "help", "commands", "సహాయం", "ఏం చేయగలవు")):
        return ParsedIntent("help")

    # Fallback: math or general LLM/chat
    return ParsedIntent("general_query", {"query": raw})
