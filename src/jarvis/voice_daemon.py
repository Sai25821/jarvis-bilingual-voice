"""Headless desktop hands-free voice daemon with neural EN/TE speech & reliable playback."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from jarvis.engine import JarvisEngine
from jarvis.memory import JarvisMemory
from jarvis.windows_actions import WindowsController


def _ensure_utf8_console() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def speak_text(
    text: str,
    tts_lang: str,
    controller: WindowsController,
    *,
    offline_only: bool = False,
    voice_override: str | None = None,
) -> None:
    """Speak using Microsoft Edge Neural MALE voices (British Jarvis & Telugu Mohan), falling back to Windows SAPI Male."""
    if not text.strip():
        return
    if offline_only:
        controller.speak_local_sapi(text)
        return
    # Classic male Jarvis voice for English + natural male voice for Telugu (or user-selected override)
    voice = voice_override or ("te-IN-MohanNeural" if tts_lang == "te-IN" else "en-GB-RyanNeural")
    tmp_mp3 = ""
    try:
        import edge_tts  # type: ignore
        import pygame  # type: ignore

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
            pygame.time.wait(80)
        # Release Windows file handle before unlinking
        if hasattr(pygame.mixer.music, "unload"):
            pygame.mixer.music.unload()
        else:
            pygame.mixer.music.stop()
        return
    except Exception as exc:
        print(f"[TTS Fallback -> Windows SAPI] ({exc})", flush=True)
        controller.speak_local_sapi(text)
    finally:
        if tmp_mp3:
            try:
                Path(tmp_mp3).unlink(missing_ok=True)
            except OSError:
                pass


def run_desktop_daemon(lang_code: str = "en-IN", *, require_wake_word: bool = True) -> int:
    _ensure_utf8_console()
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError:
        print(
            "Optional microphone dependencies are not installed.\n"
            "Run SETUP_OPTIONAL_VOICE.bat first.",
            file=sys.stderr,
        )
        return 1

    memory = JarvisMemory(Path.cwd() / "data" / "jarvis.db")
    controller = WindowsController(captures_dir=Path.cwd() / "captures")
    engine = JarvisEngine(controller=controller, memory=memory)

    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8
    mic = sr.Microphone()

    print(
        f"\n=== JARVIS Desktop Daemon ONLINE (lang={lang_code}) ===\n"
        "Speak directly! Examples:\n"
        "  - 'Open Microsoft Word'\n"
        "  - 'Go to browser open YouTube and search Telugu songs'\n"
        "  - 'Battery entha undi' / 'Volume penchu'\n"
        "  - Switch to Telugu mic: python -m jarvis listen --lang te-IN\n"
        "Press Ctrl+C to exit.\n",
        flush=True,
    )

    # Confirm speakers/TTS work immediately at startup!
    boot_msg = "జార్విస్ సిద్ధంగా ఉంది సాయి. కమాండ్ చెప్పండి." if lang_code.lower().startswith("te") else "Jarvis is online and listening, Sai. Just speak your command."
    boot_tts = "te-IN" if lang_code.lower().startswith("te") else "en-IE"
    print(f"[Jarvis] {boot_msg}", flush=True)
    speak_text(boot_msg, boot_tts, controller)

    with mic as source:
        print("[Calibrating mic noise floor...]", flush=True)
        recognizer.adjust_for_ambient_noise(source, duration=0.8)
        print("[Listening...]", flush=True)

    try:
        while True:
            with mic as source:
                try:
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
                except sr.WaitTimeoutError:
                    continue
            try:
                spoken = recognizer.recognize_google(audio, language=lang_code)
            except sr.UnknownValueError:
                continue
            except Exception as exc:
                print(f"[STT Error] {exc}", flush=True)
                continue

            print(f"[Heard] {spoken}", flush=True)
            res = engine.handle_text(
                spoken,
                require_wake_word=require_wake_word,
                allow_direct_commands=True,
            )
            if res.get("status") == "sleeping":
                print(f"[Ignored non-command noise] (say 'Hey Jarvis ...' or a clear command)", flush=True)
                continue

            print(f"[Action] intent={res.get('intent')} lang={res.get('lang')}", flush=True)
            reply = res.get("reply", "")
            if reply:
                print(f"[Jarvis] {reply}", flush=True)
                speak_text(reply, res.get("tts_lang", "en-IE"), controller)
    except KeyboardInterrupt:
        print("\nJarvis Daemon stopped.", flush=True)
    return 0
