from __future__ import annotations

import unittest

from jarvis.engine import JarvisEngine
from jarvis.language import detect_language, extract_after_wake_word
from jarvis.memory import JarvisMemory
from jarvis.server import create_app
from jarvis.windows_actions import WindowsController


class TestJarvis(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = JarvisEngine(
            controller=WindowsController(dry_run=True),
            memory=JarvisMemory(":memory:"),
        )

    def test_language_detection_en_te_tenglish(self) -> None:
        self.assertEqual(detect_language("open chrome and check battery"), "en")
        self.assertEqual(detect_language("క్రోమ్ ఓపెన్ చెయ్"), "te")
        self.assertEqual(detect_language("battery entha undi"), "tenglish")

    def test_wake_word_stripping_english_telugu_amulu(self) -> None:
        self.assertEqual(extract_after_wake_word("Hey Jarvis open chrome"), (True, "open chrome"))
        self.assertEqual(extract_after_wake_word("హే జార్విస్ బ్యాటరీ ఎంత ఉంది"), (True, "బ్యాటరీ ఎంత ఉంది"))
        self.assertEqual(extract_after_wake_word("Hey Amulu system status"), (True, "system status"))
        self.assertEqual(extract_after_wake_word("random background tv noise", require_wake=True), (False, ""))

    def test_bilingual_commands_and_math(self) -> None:
        r_en = self.engine.handle_text("open chrome")
        self.assertEqual(r_en["intent"], "open_app")
        self.assertEqual(r_en["lang"], "en")

        r_te = self.engine.handle_text("టైమ్ ఎంత అయింది")
        self.assertEqual(r_te["intent"], "get_time")
        self.assertEqual(r_te["tts_lang"], "te-IN")

        r_tg = self.engine.handle_text("volume penchu")
        self.assertEqual(r_tg["intent"], "volume_up")
        self.assertEqual(r_tg["tts_lang"], "te-IN")

        r_math = self.engine.handle_text("what is 24 * 17 + 8")
        self.assertIn("416", r_math["reply"])

        r_note = self.engine.handle_text("note rasuko finish Dublin AI applications")
        self.assertEqual(r_note["intent"], "add_note")
        r_list = self.engine.handle_text("show notes")
        self.assertIn("Dublin AI applications", r_list["reply"])

    def test_safety_confirmation_gate_for_destructive_commands(self) -> None:
        res = self.engine.handle_text("shutdown laptop")
        self.assertEqual(res["status"], "awaiting_confirmation")
        self.assertEqual(res["intent"], "system_shutdown")

        cancelled = self.engine.handle_text("vaddu")
        self.assertEqual(cancelled["intent"], "confirm_cancel")

        res2 = self.engine.handle_text("lock laptop")
        self.assertEqual(res2["status"], "awaiting_confirmation")
        confirmed = self.engine.handle_text("avunu")
        self.assertEqual(confirmed["intent"], "system_lock")
        self.assertEqual(confirmed["status"], "ok")

    def test_direct_and_multistep_commands_without_wake_word(self) -> None:
        # Exact phrase from user's real screenshot!
        r_word = self.engine.handle_text("open Microsoft Word", require_wake_word=True, allow_direct_commands=True)
        self.assertEqual(r_word["intent"], "open_app")
        self.assertIn("word", r_word["reply"].lower())

        # Multi-step browser + YouTube search chain
        r_yt = self.engine.handle_text("go to browser, open YouTube and search Telugu songs", require_wake_word=True)
        self.assertEqual(r_yt["intent"], "search_youtube")
        self.assertIn("telugu songs", r_yt["reply"].lower())

        # Multi-step Google search chain
        r_g = self.engine.handle_text("open chrome and search dublin weather", require_wake_word=True)
        self.assertEqual(r_g["intent"], "search_google")

        # Multi-step browser + site shortcut
        r_gh = self.engine.handle_text("open browser and go to github", require_wake_word=True)
        self.assertEqual(r_gh["intent"], "open_site")
        self.assertIn("github", r_gh["reply"].lower())

        # Close app, tab & scroll controls
        self.assertEqual(self.engine.handle_text("close microsoft word", require_wake_word=True)["intent"], "close_app")
        self.assertEqual(self.engine.handle_text("new tab", require_wake_word=True)["intent"], "new_tab")
        self.assertEqual(self.engine.handle_text("scroll down", require_wake_word=True)["intent"], "scroll_down")
        self.assertEqual(self.engine.handle_text("type hello world", require_wake_word=True)["intent"], "type_text")
        self.assertEqual(self.engine.handle_text("open windows", require_wake_word=True)["intent"], "open_start_menu")

        r_ag = self.engine.handle_text("open antigravity and type build my portfolio", require_wake_word=True)
        self.assertEqual(r_ag["intent"], "open_and_type")
        self.assertIn("antigravity", r_ag["reply"].lower())

        # Exact folder & Telugu/Hindi song requests from user
        r_dl = self.engine.handle_text("go to my folder and open my downloads folder", require_wake_word=True)
        self.assertEqual(r_dl["intent"], "open_folder")
        self.assertIn("downloads", r_dl["reply"].lower())

        r_gk = self.engine.handle_text("Guntur Kaaram song play chey", require_wake_word=True)
        self.assertEqual(r_gk["intent"], "search_youtube")
        self.assertIn("guntur kaaram", r_gk["reply"].lower())

        r_gk2 = self.engine.handle_text("Guntur Kaaram song play karo", require_wake_word=True)
        self.assertEqual(r_gk2["intent"], "search_youtube")

        # Privacy check: secrets/emails scrubbed before writing local history
        self.engine.handle_text("note rasuko my email is test@example.com and key sk-AbCdEfGhIjKlMnOpQrStUv1234")
        latest = self.engine.memory.recent_history(1)[0]["user_text"]
        self.assertIn("[REDACTED_EMAIL]", latest)
        self.assertIn("[REDACTED_KEY]", latest)

        # Random background noise still stays asleep
        r_noise = self.engine.handle_text("Winnipeg thunder", require_wake_word=True)
        self.assertEqual(r_noise["status"], "sleeping")

    def test_server_api_and_macros(self) -> None:
        app = create_app(db_path=":memory:", dry_run=True)
        client = app.test_client()
        self.assertEqual(client.get("/api/health").status_code, 200)
        self.assertEqual(client.get("/api/vitals").status_code, 200)
        self.assertEqual(client.post("/api/macros", json={"phrase": "work mode", "target_command": "open vscode"}).status_code, 201)
        out = client.post("/api/command", json={"text": "Hey Jarvis work mode", "require_wake_word": True})
        self.assertEqual(out.status_code, 200)
        self.assertEqual(out.get_json()["intent"], "open_app")
        self.assertIn("vscode", out.get_json()["reply"])


if __name__ == "__main__":
    unittest.main()
