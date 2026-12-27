"""Optional headless desktop hands-free voice daemon.

Requires optional packages installed via SETUP_OPTIONAL_VOICE.bat:
    pip install SpeechRecognition pyaudio edge-tts pygame
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from jarvis.engine import JarvisEngine
from jarvis.memory import JarvisMemory
from jarvis.windows_actions import WindowsController


def _speak_edge_or_sapi(text: str, tts_lang: str, controller: WindowsController) -> None:
    try:
        import edge_tts  # type: ignore
        import pygame  # type: ignore

        voice = "te-IN-ShrutiNeural" if tts_lang == "te-IN" else "en-IE-EmilyNeural"

        async def _synth(out_path: str) -> None:
            comm = edge_tts.Communicate(text, voice)
            await comm.save(out_path)

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_mp3 = tf.name
        asyncio.run(_synth(tmp_mp3))
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(tmp_mp3)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(100)
        Path(tmp_mp3).unlink(missing_ok=True)
    except Exception:
        controller.speak_local_sapi(text)


def run_desktop_daemon(lang_code: str = "en-IN") -> int:
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError:
        print(
            "Optional microphone dependencies are not installed.\n"
            "Option 1 (Zero Install): Run START_JARVIS.bat to use the hands-free Browser HUD.\n"
            "Option 2 (Desktop Daemon): Run SETUP_OPTIONAL_VOICE.bat first.",
            file=sys.stderr,
        )
        return 1

    memory = JarvisMemory(Path.cwd() / "data" / "jarvis.db")
    controller = WindowsController(captures_dir=Path.cwd() / "captures")
    engine = JarvisEngine(controller=controller, memory=memory)

    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    mic = sr.Microphone()

    print(f"Jarvis Desktop Daemon active (lang={lang_code}). Say 'Hey Jarvis ...' or 'హే జార్విస్ ...'. Ctrl+C to exit.")
    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.8)

    try:
        while True:
            with mic as source:
                try:
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=8)
                except sr.WaitTimeoutError:
                    continue
            try:
                spoken = recognizer.recognize_google(audio, language=lang_code)
            except Exception:
                continue

            print(f"[Heard] {spoken}")
            res = engine.handle_text(spoken, require_wake_word=True)
            if res.get("reply"):
                print(f"[Jarvis/{res['lang']}] {res['reply']}")
                _speak_edge_or_sapi(res["reply"], res.get("tts_lang", "en-IE"), controller)
    except KeyboardInterrupt:
        print("\nJarvis Daemon stopped.")
    return 0
