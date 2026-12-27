"""Central Jarvis orchestrator combining wake words, smart direct commands, safety gate, memory & OS control."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from jarvis.brain import ask_optional_llm, safe_eval_math
from jarvis.intent_router import is_actionable_command, parse_intent
from jarvis.language import detect_language, extract_after_wake_word, is_affirmative, is_negative
from jarvis.memory import JarvisMemory
from jarvis.safety import SafetyGate
from jarvis.windows_actions import WindowsController


class JarvisEngine:
    def __init__(
        self,
        *,
        controller: WindowsController | None = None,
        memory: JarvisMemory | None = None,
        safety: SafetyGate | None = None,
    ) -> None:
        self.controller = controller or WindowsController()
        self.memory = memory or JarvisMemory()
        self.safety = safety or SafetyGate()

    @staticmethod
    def _pick(lang: str, en: str, te: str) -> str:
        return te if lang in {"te", "tenglish"} else en

    def handle_text(
        self,
        raw_text: str,
        *,
        require_wake_word: bool = False,
        allow_direct_commands: bool = True,
    ) -> dict[str, Any]:
        """Process a spoken/typed utterance and return a bilingual response payload.

        When require_wake_word=True and allow_direct_commands=True, clear commands like
        'open Microsoft Word' or 'go to browser open YouTube and search...' still execute
        immediately even if Google STT missed 'Hey Jarvis'!
        """
        text = raw_text.strip()
        if not text:
            return {"status": "ignored", "reply": "", "lang": "en", "intent": "empty"}

        lang = detect_language(text)

        # 1. Active safety confirmation gate takes top priority
        pending = self.safety.active_pending()
        if pending is not None:
            if is_affirmative(text):
                self.safety.pop_pending()
                return self._execute_confirmed(pending.intent, lang, text)
            if is_negative(text):
                self.safety.pop_pending()
                reply = self._pick(lang, "Okay, cancelled.", "సరే, రద్దు చేశాను.")
                self.memory.log_turn(text, reply, "confirm_cancel", lang)
                return {"status": "ok", "intent": "confirm_cancel", "lang": lang, "reply": reply, "tts_lang": "te-IN" if lang != "en" else "en-IE"}

        # 2. Wake-word check (smart hybrid: let clear commands through if STT dropped wake word!)
        woke, cmd_text = extract_after_wake_word(text, require_wake=require_wake_word)
        if not woke:
            if allow_direct_commands and (self.memory.find_macro(text) or is_actionable_command(text)):
                cmd_text = text
            else:
                return {"status": "sleeping", "intent": "no_wake_word", "lang": lang, "reply": ""}
        elif not cmd_text:
            reply = self._pick(lang, "Yes Sai, I'm listening.", "చెప్పండి సాయి, నేను వింటున్నాను.")
            return {"status": "awake", "intent": "wake_ack", "lang": lang, "reply": reply, "tts_lang": "te-IN" if lang != "en" else "en-IE"}

        cmd_lang = detect_language(cmd_text)
        if cmd_lang != "en":
            lang = cmd_lang

        # 3. Custom voice shortcut lookup
        macro_target = self.memory.find_macro(cmd_text)
        if macro_target:
            cmd_text = macro_target

        # 4. Parse intent
        parsed = parse_intent(cmd_text)

        # 5. High-risk confirmation gate
        if self.safety.requires_confirmation(parsed.intent):
            label_map = {
                "system_shutdown": ("shut down your laptop", "మీ ల్యాప్‌టాప్‌ను షట్‌డౌన్ చేయాలా"),
                "system_restart": ("restart your laptop", "మీ ల్యాప్‌టాప్‌ను రీస్టార్ట్ చేయాలా"),
                "system_sleep": ("put your laptop to sleep", "మీ ల్యాప్‌టాప్‌ను స్లీప్ మోడ్‌లో పెట్టాలా"),
                "system_lock": ("lock your screen", "మీ స్క్రీన్‌ను లాక్ చేయాలా"),
            }
            en_lbl, te_lbl = label_map[parsed.intent]
            p = self.safety.create_pending(
                parsed.intent,
                parsed.params,
                prompt_en=f"Confirm: should I {en_lbl}? Say yes or cancel.",
                prompt_te=f"నిర్ధారించండి: {te_lbl}? అవును లేదా వద్దు అని చెప్పండి.",
            )
            reply = self._pick(lang, p.prompt_en, p.prompt_te)
            self.memory.log_turn(text, reply, f"confirm_request:{parsed.intent}", lang)
            return {
                "status": "awaiting_confirmation",
                "intent": parsed.intent,
                "lang": lang,
                "reply": reply,
                "tts_lang": "te-IN" if lang != "en" else "en-IE",
            }

        # 6. Execute command
        result = self._execute_intent(parsed.intent, parsed.params, lang, cmd_text)
        self.memory.log_turn(text, result["reply"], result["intent"], lang)
        return result

    def _execute_confirmed(self, intent: str, lang: str, user_text: str) -> dict[str, Any]:
        if intent == "system_lock":
            self.controller.lock_screen()
            reply = self._pick(lang, "Screen locked.", "స్క్రీన్ లాక్ చేశాను.")
        elif intent == "system_sleep":
            self.controller.system_sleep()
            reply = self._pick(lang, "Putting your laptop to sleep.", "ల్యాప్‌టాప్ స్లీప్ మోడ్‌లో పెడుతున్నాను.")
        elif intent == "system_shutdown":
            self.controller.system_shutdown()
            reply = self._pick(lang, "Shutting down in 10 seconds.", "10 సెకన్లలో షట్‌డౌన్ అవుతుంది.")
        elif intent == "system_restart":
            self.controller.system_restart()
            reply = self._pick(lang, "Restarting in 10 seconds.", "10 సెకన్లలో రీస్టార్ట్ అవుతుంది.")
        else:
            reply = self._pick(lang, "Done.", "పూర్తయింది.")
        self.memory.log_turn(user_text, reply, intent, lang)
        return {"status": "ok", "intent": intent, "lang": lang, "reply": reply, "tts_lang": "te-IN" if lang != "en" else "en-IE"}

    def _execute_intent(self, intent: str, params: dict[str, Any], lang: str, raw_cmd: str) -> dict[str, Any]:
        tts_lang = "te-IN" if lang in {"te", "tenglish"} else "en-IE"
        payload: dict[str, Any] = {}

        if intent == "greeting":
            reply = self._pick(lang, "Hello Sai! All systems are online. What should I do?", "నమస్కారం సాయి! అన్నీ సిద్ధంగా ఉన్నాయి. ఏం చేయమంటారు?")
        elif intent == "thanks":
            reply = self._pick(lang, "Always happy to help, Sai.", "ఎప్పుడూ సహాయం చేయడానికి సిద్ధమే, సాయి.")
        elif intent == "get_time":
            now = datetime.now().strftime("%I:%M %p")
            reply = self._pick(lang, f"It is {now}.", f"ఇప్పుడు సమయం {now}.")
        elif intent == "get_date":
            today = datetime.now().strftime("%A, %d %B %Y")
            reply = self._pick(lang, f"Today is {today}.", f"ఈరోజు {today}.")
        elif intent == "get_battery":
            v = self.controller.get_system_vitals()
            if v["battery_pct"] is None:
                reply = self._pick(lang, "No battery sensor detected.", "బ్యాటరీ సెన్సార్ కనిపించలేదు.")
            else:
                state_en = "charging" if v["charging"] else "on battery"
                state_te = "చార్జింగ్ అవుతోంది" if v["charging"] else "బ్యాటరీపై ఉంది"
                reply = self._pick(
                    lang,
                    f"Battery is at {int(v['battery_pct'])} percent, {state_en}.",
                    f"బ్యాటరీ {int(v['battery_pct'])} శాతం ఉంది, {state_te}.",
                )
            payload["vitals"] = v
        elif intent == "get_vitals":
            v = self.controller.get_system_vitals()
            reply = self._pick(
                lang,
                f"CPU is {v['cpu_pct']} percent, RAM is {v['ram_pct']} percent, disk is {v['disk_pct']} percent used.",
                f"CPU {v['cpu_pct']} శాతం, RAM {v['ram_pct']} శాతం, డిస్క్ {v['disk_pct']} శాతం వాడుకలో ఉంది.",
            )
            payload["vitals"] = v
        elif intent == "open_folder":
            ok, msg = self.controller.open_folder(params["folder"])
            reply = self._pick(lang, f"Opened {params['folder']}." if ok else msg, f"{params['folder']} ఫోల్డర్ ఓపెన్ చేశాను." if ok else msg)
        elif intent == "open_app":
            ok, msg = self.controller.open_app(params["app"])
            reply = self._pick(lang, f"Opening {params['app']}." if ok else msg, f"{params['app']} ఓపెన్ చేస్తున్నాను." if ok else msg)
        elif intent == "close_app":
            ok, msg = self.controller.close_app(params["app"])
            reply = self._pick(lang, f"Closed {params['app']}." if ok else msg, f"{params['app']} క్లోజ్ చేశాను." if ok else msg)
        elif intent == "open_site":
            ok, msg = self.controller.open_site(params["site"], preferred_browser=params.get("browser"))
            reply = self._pick(lang, f"Opening {params['site']}." if ok else msg, f"{params['site']} ఓపెన్ చేస్తున్నాను." if ok else msg)
        elif intent == "search_youtube":
            q = params["query"]
            self.controller.search_youtube(q, preferred_browser=params.get("browser"))
            reply = self._pick(lang, f"Opening YouTube and searching for {q}.", f"యూట్యూబ్‌లో {q} కోసం వెతుకుతున్నాను.")
        elif intent == "search_google":
            q = params["query"]
            self.controller.search_google(q, preferred_browser=params.get("browser"))
            reply = self._pick(lang, f"Searching Google for {q}.", f"గూగుల్‌లో {q} కోసం వెతుకుతున్నాను.")
        elif intent == "new_tab":
            self.controller.new_tab()
            reply = self._pick(lang, "Opened a new tab.", "కొత్త ట్యాబ్ ఓపెన్ చేశాను.")
        elif intent == "close_tab":
            self.controller.close_tab()
            reply = self._pick(lang, "Closed current tab.", "ట్యాబ్ క్లోజ్ చేశాను.")
        elif intent == "switch_window":
            self.controller.switch_window()
            reply = self._pick(lang, "Switched window.", "విండో మార్చాను.")
        elif intent == "show_desktop":
            self.controller.show_desktop()
            reply = self._pick(lang, "Showing desktop.", "డెస్క్‌టాప్ చూపిస్తున్నాను.")
        elif intent == "open_start_menu":
            self.controller.press_start()
            reply = self._pick(lang, "Opened Windows menu.", "విండోస్ మెనూ ఓపెన్ చేశాను.")
        elif intent == "scroll_down":
            self.controller.scroll_down()
            reply = self._pick(lang, "Scrolling down.", "కిందికి స్క్రోల్ చేశాను.")
        elif intent == "scroll_up":
            self.controller.scroll_up()
            reply = self._pick(lang, "Scrolling up.", "పైకి స్క్రోల్ చేశాను.")
        elif intent == "press_enter":
            self.controller.press_enter()
            reply = self._pick(lang, "Pressed enter.", "ఎంటర్ నొక్కాను.")
        elif intent == "save":
            self.controller.save()
            reply = self._pick(lang, "Saved.", "సేవ్ చేశాను.")
        elif intent == "copy":
            self.controller.copy()
            reply = self._pick(lang, "Copied.", "కాపీ చేశాను.")
        elif intent == "paste":
            self.controller.paste()
            reply = self._pick(lang, "Pasted.", "పేస్ట్ చేశాను.")
        elif intent == "open_and_type":
            ok, msg = self.controller.open_and_type(params["app"], params["text"])
            reply = self._pick(
                lang,
                f"Opening {params['app']} and typing {params['text']}." if ok else msg,
                f"{params['app']} ఓపెన్ చేసి టైప్ చేస్తున్నాను." if ok else msg,
            )
        elif intent == "type_text":
            self.controller.type_text(params["text"])
            reply = self._pick(lang, f"Typed: {params['text']}", f"టైప్ చేశాను: {params['text']}")
        elif intent == "volume_up":
            self.controller.volume_up()
            reply = self._pick(lang, "Volume increased.", "వాల్యూమ్ పెంచాను.")
        elif intent == "volume_down":
            self.controller.volume_down()
            reply = self._pick(lang, "Volume decreased.", "వాల్యూమ్ తగ్గించాను.")
        elif intent == "volume_mute":
            self.controller.volume_mute()
            reply = self._pick(lang, "Toggled mute.", "మ్యూట్ మార్చాను.")
        elif intent == "media_play_pause":
            self.controller.media_play_pause()
            reply = self._pick(lang, "Toggled playback.", "ప్లే లేదా పాజ్ చేశాను.")
        elif intent == "media_next":
            self.controller.media_next()
            reply = self._pick(lang, "Skipped to the next track.", "తర్వాతి పాటకు మార్చాను.")
        elif intent == "take_screenshot":
            ok, path = self.controller.take_screenshot()
            reply = self._pick(lang, "Screenshot saved." if ok else f"Screenshot failed: {path}", "స్క్రీన్‌షాట్ సేవ్ చేశాను." if ok else f"స్క్రీన్‌షాట్ కాలేదు: {path}")
            payload["path"] = path
        elif intent == "add_note":
            nid = self.memory.add_note(params["content"], lang=lang)
            reply = self._pick(lang, f"Saved note #{nid}.", f"నోట్ #{nid} సేవ్ చేశాను.")
        elif intent == "list_notes":
            notes = self.memory.list_notes(5)
            payload["notes"] = notes
            reply = (
                self._pick(lang, "You have no saved notes yet.", "ఇప్పటివరకు ఎలాంటి నోట్స్ లేవు.")
                if not notes
                else self._pick(lang, f"Your latest notes: {'; '.join(n['content'] for n in notes[:3])}.", f"మీ తాజా నోట్స్: {'; '.join(n['content'] for n in notes[:3])}.")
            )
        elif intent == "add_reminder":
            rid = self.memory.add_reminder(params["text"])
            reply = self._pick(lang, f"Reminder #{rid} added: {params['text']}.", f"రిమైండర్ #{rid} సేవ్ చేశాను: {params['text']}.")
        elif intent == "list_reminders":
            rems = self.memory.list_reminders()
            payload["reminders"] = rems
            reply = (
                self._pick(lang, "You have no active reminders.", "ప్రస్తుతం ఎలాంటి రిమైండర్లు లేవు.")
                if not rems
                else self._pick(lang, f"Your reminders: {'; '.join(r['text'] for r in rems[:3])}.", f"మీ రిమైండర్లు: {'; '.join(r['text'] for r in rems[:3])}.")
            )
        elif intent == "set_timer":
            mins = int(params["minutes"])
            payload["timer_seconds"] = mins * 60
            reply = self._pick(lang, f"Starting a {mins} minute timer.", f"{mins} నిమిషాల టైమర్ ప్రారంభించాను.")
        elif intent == "help":
            reply = self._pick(
                lang,
                "Say: open Microsoft Word, go to browser open YouTube and search Telugu songs, battery status, volume up, take screenshot, scroll down, or lock laptop.",
                "ఇలా చెప్పండి: క్రోమ్ ఓపెన్ చెయ్, యూట్యూబ్ లో పాటలు పెట్టు, బ్యాటరీ ఎంత ఉంది, వాల్యూమ్ పెంచు, స్క్రీన్‌షాట్, లేదా ల్యాప్‌టాప్ లాక్ చెయ్.",
            )
        else:
            math_ans = safe_eval_math(raw_cmd)
            if math_ans is not None:
                pretty = int(math_ans) if math_ans.is_integer() else round(math_ans, 4)
                reply = self._pick(lang, f"The answer is {pretty}.", f"సమాధానం {pretty}.")
            else:
                llm_reply = ask_optional_llm(raw_cmd, lang=lang)
                reply = llm_reply or self._pick(
                    lang,
                    "I heard you, Sai. Say a command like open Microsoft Word, or search YouTube, or add a Gemini or OpenAI key for open-ended chat.",
                    "నేను విన్నాను సాయి. క్రోమ్ ఓపెన్ చెయ్, లేదా యూట్యూబ్‌లో పాటలు పెట్టు లాంటి కమాండ్ చెప్పండి.",
                )

        return {"status": "ok", "intent": intent, "lang": lang, "reply": reply, "tts_lang": tts_lang, **payload}
