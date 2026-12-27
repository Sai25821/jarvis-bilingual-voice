# J.A.R.V.I.S. — Bilingual Hands-Free Voice Assistant (English + తెలుగు + Tenglish)

Built **100% from scratch** for Windows — hands-free wake-word control (**zero keyboard touching!**) in **English**, **Telugu (`తెలుగు`)**, and **Tenglish** (code-mixed Telugu in English letters), with an animated Iron-Man-style orb HUD, real Windows OS control, SQLite memory, custom voice shortcuts, and safety confirmation gates.

## Why This Is Better Than Generic GitHub Jarvis Clones
1. **True Bilingual + Code-Mixed Support:** Speaks & understands **English**, **Telugu Unicode**, and **Tenglish** (`"battery entha undi"`, `"volume penchu"`, `"youtube lo telugu songs pettu"`, `"క్రోమ్ ఓపెన్ చెయ్"`).
2. **Wake-Word Aliases:** Responds to **`"Hey Jarvis"`**, **`"Jarvis"`**, **`"హే జార్విస్"`**, **`"జార్విస్"`**, and **`"Hey Amulu"` / `"అమూలు"`**.
3. **Zero-Install Hands-Free Browser HUD:** Double-click **`START_JARVIS.bat`** — Chrome/Edge handles continuous hands-free mic listening & voice synthesis right out of the box!
4. **Optional Headless Desktop Daemon:** Run **`SETUP_OPTIONAL_VOICE.bat`** for background mic listening with Microsoft neural voices (`te-IN-ShrutiNeural` & `en-IE-EmilyNeural`).
5. **Safety Confirmation Gate:** High-risk OS commands (`shutdown`, `restart`, `sleep`, `lock`) **always ask for spoken confirmation** (`"Yes / అవును"` or `"Cancel / వద్దు"`) so TV/background noise never shuts down your laptop!
6. **Persistent SQLite Memory & Custom Macros:** Save notes, reminders, and custom phrases (e.g., `"study mode"` → `"open vscode"`).

## Quickstart (Windows — 1 Click)
Double-click **`START_JARVIS.bat`** inside this folder, **or** run:
```powershell
cd C:\Users\saika\.gemini\antigravity\scratch\jarvis-bilingual-voice
$env:PYTHONPATH = "src"
python -m jarvis serve --port 8090 --open-browser
```
Click **Start Hands-Free Mic** once in Chrome/Edge → after that, talk freely without touching your keyboard!

## Voice Command Cheat Sheet

| Action | English | Tenglish | తెలుగు |
|---|---|---|---|
| Open app | `Hey Jarvis open Chrome` | `Jarvis chrome open chey` | `జార్విస్ క్రోమ్ ఓపెన్ చెయ్` |
| Battery / CPU | `battery status` / `system status` | `battery entha undi` | `బ్యాటరీ ఎంత ఉంది` |
| Time / Date | `what time is it` | `time entha` | `టైమ్ ఎంత అయింది` |
| Volume | `volume up` / `volume down` / `mute` | `volume penchu` / `tagginchu` | `వాల్యూమ్ పెంచు` / `తగ్గించు` |
| Media | `pause` / `next song` | `paata aapu` / `next paata` | `పాట ఆపు` / `తర్వాతి పాట` |
| YouTube | `play lo-fi on YouTube` | `youtube lo telugu songs pettu` | `యూట్యూబ్‌లో పాటలు పెట్టు` |
| Screenshot | `take a screenshot` | `screenshot teeyi` | `స్క్రీన్‌షాట్` |
| Notes | `take a note call Alex` | `note rasuko call Alex` | `నోట్ రాసుకో call Alex` |
| Timer | `set timer for 5 minutes` | `5 minutes timer pettu` | `5 నిమిషాలు టైమర్ పెట్టు` |
| Lock / Shutdown *(asks confirm!)* | `lock laptop` / `shutdown` | `avunu` / `vaddu` | `లాక్ చెయ్` (`అవును` / `వద్దు`) |

## Optional: Full AI Brain for Open-Ended Questions
Copy `.env.example` to `.env` and add `OPENAI_API_KEY` or `GEMINI_API_KEY` so Jarvis answers *any* general coding, news, or career question in English or Telugu.

## Run Tests
```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```
