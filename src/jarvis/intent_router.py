"""Bilingual English + Telugu + Tenglish intent router with multi-step chained commands."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Canonical app aliases (handles Microsoft Word, MS Word, Office, Telugu, etc.)
APP_ALIASES: dict[str, str] = {
    "antigravity": "antigravity", "anti gravity": "antigravity", "anti-gravity": "antigravity", "యాంటీ గ్రావిటీ": "antigravity",
    "microsoft word": "word", "ms word": "word", "word": "word", "వర్డ్": "word",
    "microsoft excel": "excel", "ms excel": "excel", "excel": "excel", "ఎక్సెల్": "excel",
    "microsoft powerpoint": "powerpoint", "powerpoint": "powerpoint", "power point": "powerpoint", "ppt": "powerpoint",
    "outlook": "outlook", "microsoft outlook": "outlook",
    "chrome": "chrome", "google chrome": "chrome", "browser": "chrome", "క్రోమ్": "chrome", "బ్రౌజర్": "chrome",
    "edge": "edge", "microsoft edge": "edge", "ఎడ్జ్": "edge",
    "notepad": "notepad", "నోట్‌ప్యాడ్": "notepad", "నోట్ప్యాడ్": "notepad",
    "calculator": "calculator", "calc": "calculator", "కాలిక్యులేటర్": "calculator",
    "file explorer": "explorer", "explorer": "explorer", "files": "explorer", "ఫైల్స్": "explorer",
    "settings": "settings", "సెట్టింగ్స్": "settings",
    "terminal": "terminal", "powershell": "terminal", "టెర్మినల్": "terminal",
    "vs code": "vscode", "vscode": "vscode", "visual studio code": "vscode", "code": "vscode", "విఎస్ కోడ్": "vscode",
    "task manager": "task manager", "టాస్క్ మేనేజర్": "task manager",
    "spotify": "spotify", "స్పాటిఫై": "spotify",
    "teams": "teams", "microsoft teams": "teams",
    "whatsapp": "whatsapp", "వాట్సాప్": "whatsapp",
}

FOLDER_ALIASES: dict[str, str] = {
    "downloads folder": "downloads", "download folder": "downloads", "downloads": "downloads", "download": "downloads", "డౌన్‌లోడ్స్": "downloads", "డౌన్లోడ్స్": "downloads",
    "documents folder": "documents", "document folder": "documents", "documents": "documents", "డాక్యుమెంట్స్": "documents",
    "desktop folder": "desktop", "desktop": "desktop", "డెస్క్‌టాప్": "desktop",
    "pictures folder": "pictures", "pictures": "pictures", "photos folder": "photos", "photos": "photos", "ఫోటోలు": "photos",
    "videos folder": "videos", "videos": "videos", "వీడియోలు": "videos",
    "music folder": "music", "music": "music", "మ్యూజిక్": "music",
    "home folder": "home", "user folder": "home",
    "c drive": "c drive", "local disk c": "c drive",
    "ai portfolio folder": "portfolio", "portfolio folder": "portfolio",
    "jarvis folder": "jarvis",
}

SITE_ALIASES: dict[str, str] = {
    "youtube": "youtube", "you tube": "youtube", "యూట్యూబ్": "youtube",
    "google": "google", "గూగుల్": "google",
    "github": "github", "git hub": "github", "గిట్‌హబ్": "github", "గిట్హబ్": "github",
    "linkedin": "linkedin", "linked in": "linkedin", "లింక్డ్‌ఇన్": "linkedin", "లింక్డ్ఇన్": "linkedin",
    "gmail": "gmail", "email": "gmail", "mail": "gmail", "జీమెయిల్": "gmail",
    "google drive": "drive", "drive": "drive", "డ్రైవ్": "drive",
    "my portfolio": "portfolio", "portfolio": "portfolio", "పోర్ట్‌ఫోలియో": "portfolio", "పోర్ట్ఫోలియో": "portfolio",
    "chatgpt": "chatgpt", "chat gpt": "chatgpt",
    "netflix": "netflix", "instagram": "instagram",
    "maps": "maps", "google maps": "maps",
    "whatsapp web": "whatsapp",
}

# Fix common Google STT mishearings of Tenglish/English phrases
_STT_FIXES = [
    (r"\bopen desi\b", "open chesi"),
    (r"\bippodo\b", "ippudu"),
    (r"\byou tube\b", "youtube"),
    (r"\blinked in\b", "linkedin"),
    (r"\bgit hub\b", "github"),
    (r"\bms\s+word\b", "microsoft word"),
    (r"\bhey service\b", "hey jarvis"),
    (r"\bhey java\b", "hey jarvis"),
    (r"\banti\s+gravity\b", "antigravity"),
    (r"\bjarves\b", "jarvis"),
]


@dataclass(frozen=True)
class ParsedIntent:
    intent: str
    params: dict[str, Any] = field(default_factory=dict)


def normalize_stt(text: str) -> str:
    s = text.strip()
    for pat, repl in _STT_FIXES:
        s = re.sub(pat, repl, s, flags=re.I)
    return s


def _match_minutes(text: str) -> int | None:
    m = re.search(r"(\d+)\s*(min|minute|minutes|నిమిష|నిమిషాలు|నిమిషం)", text, re.I)
    if m:
        return int(m.group(1))
    m_sec = re.search(r"(\d+)\s*(sec|second|seconds|సెకన్)", text, re.I)
    if m_sec:
        return max(1, int(m_sec.group(1)) // 60)
    return None


def _find_alias(text_low: str, table: dict[str, str]) -> str | None:
    for alias, canonical in sorted(table.items(), key=lambda kv: len(kv[0]), reverse=True):
        if alias in text_low:
            return canonical
    return None


def is_actionable_command(text: str) -> bool:
    """Return True if the utterance clearly looks like an actionable Jarvis command."""
    parsed = parse_intent(text)
    return parsed.intent != "general_query"


def parse_intent(text: str) -> ParsedIntent:
    raw = normalize_stt(text)
    low = raw.lower()

    # Multi-step: "open antigravity and type hello world" / "open notepad and type notes"
    open_type_m = re.search(
        r"(?:open|launch|start)\s+(.+?)\s+(?:and\s+)?type\s+(.+)$",
        raw,
        re.I,
    )
    if open_type_m:
        app_candidate = _find_alias(open_type_m.group(1).lower(), APP_ALIASES)
        typed_body = open_type_m.group(2).strip()
        if app_candidate and typed_body:
            return ParsedIntent("open_and_type", {"app": app_candidate, "text": typed_body})

    # Type text directly into active window (check BEFORE greeting so 'type hello world' works!)
    type_m = re.search(r"^\s*type\s+(.+)$", raw, re.I)
    if type_m:
        return ParsedIntent("type_text", {"text": type_m.group(1).strip()})

    # Greetings / Status / Help
    if any(k in low for k in ("how are you", "bagunnava", "బాగున్నావా", "good morning", "good evening", "namaskaram", "నమస్కారం", "hello", "hi jarvis")):
        return ParsedIntent("greeting")
    if any(k in low for k in ("thank you", "thanks", "dhanyavadalu", "ధన్యవాదాలు")):
        return ParsedIntent("thanks")
    if any(k in low for k in ("what can you do", "help me", "list commands", "సహాయం", "ఏం చేయగలవు")):
        return ParsedIntent("help")

    # Time & Date
    if any(k in low for k in ("what time", "time is it", "current time", "time entha", "samayam", "టైమ్ ఎంత", "టైం ఎంత", "సమయం ఎంత")) or low in {"time", "టైమ్"}:
        return ParsedIntent("get_time")
    if any(k in low for k in ("what date", "today's date", "date entha", "eeroju date", "తేదీ", "ఈరోజు తేదీ", "what day")):
        return ParsedIntent("get_date")

    # Battery & System Vitals (word-boundary check so 'Kaaram' never matches 'ram'!)
    if re.search(r"\b(battery|charge)\b|బ్యాటరీ|చార్జింగ్", low):
        return ParsedIntent("get_battery")
    if re.search(r"\b(cpu|ram|memory|system status|system vitals|laptop status|performance)\b|సిస్టమ్ స్టేటస్", low):
        return ParsedIntent("get_vitals")

    # Browser / Window / Scroll Controls
    if any(k in low for k in ("new tab", "open tab", "కొత్త ట్యాబ్")):
        return ParsedIntent("new_tab")
    if any(k in low for k in ("close tab", "ట్యాబ్ మూయ్")):
        return ParsedIntent("close_tab")
    if any(k in low for k in ("switch window", "next window", "alt tab")):
        return ParsedIntent("switch_window")
    if any(k in low for k in ("show desktop", "minimize all", "minimise all")):
        return ParsedIntent("show_desktop")
    if any(k in low for k in ("open windows", "start menu", "windows menu", "విండోస్ ఓపెన్")):
        return ParsedIntent("open_start_menu")
    if any(k in low for k in ("scroll down", "page down", "కిందికి స్క్రోల్")):
        return ParsedIntent("scroll_down")
    if any(k in low for k in ("scroll up", "page up", "పైకి స్క్రోల్")):
        return ParsedIntent("scroll_up")
    if any(k in low for k in ("press enter", "hit enter")):
        return ParsedIntent("press_enter")
    if any(k in low for k in ("press save", "save file", "control s")):
        return ParsedIntent("save")
    if any(k in low for k in ("copy that", "copy this", "control c")):
        return ParsedIntent("copy")
    if any(k in low for k in ("paste that", "paste this", "paste it", "control v")):
        return ParsedIntent("paste")

    # Volume & Media Controls
    if any(k in low for k in ("mute", "unmute", "మ్యూట్", "sound off")):
        return ParsedIntent("volume_mute")
    if any(k in low for k in ("volume up", "increase volume", "louder", "volume penchu", "sound penchu", "వాల్యూమ్ పెంచు", "సౌండ్ పెంచు")):
        return ParsedIntent("volume_up")
    if any(k in low for k in ("volume down", "decrease volume", "quieter", "lower volume", "volume tagginchu", "volume thaggichu", "sound tagginchu", "వాల్యూమ్ తగ్గించు", "సౌండ్ తగ్గించు")):
        return ParsedIntent("volume_down")
    if any(k in low for k in ("next song", "next track", "skip song", "next paata", "తర్వాతి పాట")):
        return ParsedIntent("media_next")
    if any(k in low for k in ("pause music", "pause", "play music", "resume music", "stop music", "paata aapu", "పాట ఆపు", "పాజ్")):
        return ParsedIntent("media_play_pause")

    # Screenshot
    if any(k in low for k in ("screenshot", "screen shot", "capture screen", "స్క్రీన్ షాట్", "స్క్రీన్‌షాట్")):
        return ParsedIntent("take_screenshot")

    # High-risk OS actions (gated by SafetyGate!)
    if any(k in low for k in ("shutdown", "shut down", "turn off laptop", "power off", "షట్‌డౌన్", "షట్డౌన్")):
        return ParsedIntent("system_shutdown")
    if any(k in low for k in ("restart", "reboot", "రీస్టార్ట్")):
        return ParsedIntent("system_restart")
    if any(k in low for k in ("sleep mode", "go to sleep", "put laptop to sleep", "స్లీప్ మోడ్")):
        return ParsedIntent("system_sleep")
    if any(k in low for k in ("lock laptop", "lock screen", "lock computer", "ల్యాప్‌టాప్ లాక్", "లాక్ చెయ్")):
        return ParsedIntent("system_lock")

    # Type text directly after another phrase
    type_m2 = re.search(r"\btype\s+(.+)$", raw, re.I)
    if type_m2 and not any(k in low for k in ("open", "go to")):
        return ParsedIntent("type_text", {"text": type_m2.group(1).strip()})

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
        return ParsedIntent("set_timer", {"minutes": _match_minutes(raw) or 5})

    # === MULTI-STEP CHAINED COMMANDS ===
    # e.g. "go to browser open youtube and search telugu songs"
    #      "open chrome, open youtube and search python tutorial"
    #      "open google and search dublin weather"
    #      "open youtube and play lo-fi beats"
    preferred_browser = "edge" if "edge" in low else ("chrome" if ("chrome" in low or "browser" in low or "బ్రౌజర్" in low) else None)

    yt_chain = re.search(
        r"(?:youtube|యూట్యూబ్)\s*(?:and\s+|lo\s+|లో\s+)?(?:search(?:\s+for)?|play|find|pettu|వెతుకు)\s+(.+?)(?:\s+(?:on youtube|in youtube|pettu|పెట్టు))?$",
        raw,
        re.I,
    )
    if yt_chain:
        q = yt_chain.group(1).strip(" ,.")
        if q:
            return ParsedIntent("search_youtube", {"query": q, "browser": preferred_browser})

    # Trailing Tenglish / Hindi / short song play commands:
    # "YouTube lo Guntur Kaaram song play chey", "Guntur Kaaram song play karo", "YouTube Guntur Karam song play"
    yt_trailing = re.search(
        r"^(?:youtube\s+(?:lo|లో)\s+|on\s+youtube\s+)?(.+?)\s+(?:play\s+chey|play\s+cheyi|play\s+cheyyi|play\s+karo|play\s+cheyyandi|paata\s+pettu|song\s+pettu|ప్లే\s+చెయ్|పెట్టు|play)$",
        raw,
        re.I,
    )
    if yt_trailing and ("youtube" in low or "యూట్యూబ్" in low or "song" in low or "paata" in low or "play " in low or "pettu" in low or "పెట్టు" in low):
        q = yt_trailing.group(1).strip(" ,.")
        q = re.sub(r"^(?:youtube|యూట్యూబ్)\s*(?:lo|లో)?\s*", "", q, flags=re.I).strip()
        if q and len(q) >= 2:
            return ParsedIntent("search_youtube", {"query": q, "browser": preferred_browser})

    yt_simple = re.search(
        r"(?:play|search youtube for|youtube lo|యూట్యూబ్‌లో|యూట్యూబ్ లో)\s+(.+?)(?:\s+(?:on youtube|in youtube|pettu|పెట్టు))?$",
        raw,
        re.I,
    )
    if yt_simple and ("youtube" in low or "యూట్యూబ్" in low or low.startswith("play ")):
        q = yt_simple.group(1).strip(" ,.")
        if q and q.lower() not in {"music", "song"}:
            return ParsedIntent("search_youtube", {"query": q, "browser": preferred_browser})

    g_chain = re.search(
        r"(?:google|గూగుల్|browser|chrome)\s*(?:and\s+|lo\s+|లో\s+)?(?:search(?:\s+for)?|look up|find|వెతుకు)\s+(.+?)(?:\s+(?:on google|in google|chudu|చూడు))?$",
        raw,
        re.I,
    )
    if g_chain:
        q = g_chain.group(1).strip(" ,.")
        if q:
            return ParsedIntent("search_google", {"query": q, "browser": preferred_browser})

    g_simple = re.search(r"(?:search google for|search for|search|google lo|look up|గూగుల్ లో|వెతుకు)\s+(.+?)(?:\s+(?:on google|in google|chudu|చూడు))?$", raw, re.I)
    if g_simple and g_simple.group(1).strip():
        return ParsedIntent("search_google", {"query": g_simple.group(1).strip(" ,."), "browser": preferred_browser})

    # Close app (e.g. "close chrome", "close microsoft word", "word close chey")
    if any(k in low for k in ("close ", "exit ", "quit ", "మూయ్", "close chey")):
        app = _find_alias(low, APP_ALIASES)
        if app:
            return ParsedIntent("close_app", {"app": app})

    # Open folder, site, or app (handles "go to my folder and open my downloads folder", "open microsoft word", etc.)
    if any(k in low for k in ("open", "launch", "start", "go to", "teruvu", "ఓపెన్", "తెరువు")):
        # Check folders FIRST so "go to my folder and open my downloads folder" opens Downloads directly!
        if "folder" in low or "drive" in low or any(w in low for w in ("downloads", "documents", "pictures", "డౌన్‌లోడ్స్", "డౌన్లోడ్స్")):
            folder = _find_alias(low, FOLDER_ALIASES)
            if folder:
                return ParsedIntent("open_folder", {"folder": folder})
        # Check site next so "open browser and go to github" goes straight to GitHub!
        site = _find_alias(low, SITE_ALIASES)
        if site:
            return ParsedIntent("open_site", {"site": site, "browser": preferred_browser})
        app = _find_alias(low, APP_ALIASES)
        if app:
            return ParsedIntent("open_app", {"app": app})

    # Help fallback check for single-word "help"
    if low.strip(" .,!?") == "help":
        return ParsedIntent("help")

    return ParsedIntent("general_query", {"query": raw})
