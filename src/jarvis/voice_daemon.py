"""Ultra-low-latency desktop hands-free voice daemon with persistent mic, cached neural TTS & non-blocking playback."""

from __future__ import annotations

import asyncio
import hashlib
import sys
import tempfile
import threading
from pathlib import Path

from jarvis.engine import JarvisEngine
from jarvis.memory import JarvisMemory
from jarvis.windows_actions import WindowsController

_TTS_CACHE_DIR = Path.cwd() / "data" / "tts_cache"
_AUDIO_LOCK = threading.Lock()
_MIXER_READY = False


def _ensure_utf8_console() -> None:
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _init_mixer() -> bool:
    global _MIXER_READY
    if _MIXER_READY:
        return True
    try:
        import pygame  # type: ignore

        pygame.mixer.init(frequency=24000, buffer=512)
        _MIXER_READY = True
        return True
    except Exception:
        return False


def _play_mp3(path: Path) -> None:
    import pygame  # type: ignore

    with _AUDIO_LOCK:
        if not _init_mixer():
            raise RuntimeError("pygame mixer unavailable")
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(40)
        if hasattr(pygame.mixer.music, "unload"):
            pygame.mixer.music.unload()
        else:
            pygame.mixer.music.stop()


def speak_text(
    text: str,
    tts_lang: str,
    controller: WindowsController,
    *,
    offline_only: bool = False,
    voice_override: str | None = None,
) -> None:
    """Speak using cached Edge Neural MALE voices (British Jarvis / Telugu Mohan) or offline SAPI Male."""
    if not text.strip():
        return
    if offline_only:
        controller.speak_local_sapi(text)
        return

    voice = voice_override or ("te-IN-MohanNeural" if tts_lang == "te-IN" else "en-GB-RyanNeural")
    _TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_key = hashlib.sha1(f"{voice}|{text}".encode("utf-8")).hexdigest()[:16]
    cached_mp3 = _TTS_CACHE_DIR / f"{cache_key}.mp3"

    try:
        if cached_mp3.exists() and cached_mp3.stat().st_size > 0:
            _play_mp3(cached_mp3)
            return

        import edge_tts  # type: ignore

        async def _synth(out_path: str) -> None:
            comm = edge_tts.Communicate(text, voice)
            await comm.save(out_path)

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_path = Path(tf.name)
        asyncio.run(_synth(str(tmp_path)))
        if len(text) <= 80:
            try:
                tmp_path.replace(cached_mp3)
                _play_mp3(cached_mp3)
                return
            except OSError:
                pass
        _play_mp3(tmp_path)
        tmp_path.unlink(missing_ok=True)
    except Exception as exc:
        print(f"[TTS Fallback -> Windows SAPI] ({exc})", flush=True)
        controller.speak_local_sapi(text)


def speak_async(
    text: str,
    tts_lang: str,
    controller: WindowsController,
    *,
    offline_only: bool = False,
    voice_override: str | None = None,
) -> None:
    """Speak in a daemon thread so actions & mic listening never wait for audio playback."""
    threading.Thread(
        target=speak_text,
        args=(text, tts_lang, controller),
        kwargs={"offline_only": offline_only, "voice_override": voice_override},
        daemon=True,
    ).start()


def configure_fast_recognizer(recognizer: object) -> None:
    """Tune SpeechRecognition for snappy end-of-speech detection."""
    recognizer.dynamic_energy_threshold = True  # type: ignore[attr-defined]
    recognizer.pause_threshold = 0.45  # type: ignore[attr-defined]
    recognizer.non_speaking_duration = 0.30  # type: ignore[attr-defined]
    recognizer.phrase_threshold = 0.20  # type: ignore[attr-defined]


def run_desktop_daemon(lang_code: str = "en-IN", *, require_wake_word: bool = True) -> int:
    _ensure_utf8_console()
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError:
        print("Optional microphone dependencies are not installed. Run SETUP_OPTIONAL_VOICE.bat first.", file=sys.stderr)
        return 1

    memory = JarvisMemory(Path.cwd() / "data" / "jarvis.db")
    controller = WindowsController(captures_dir=Path.cwd() / "captures")
    engine = JarvisEngine(controller=controller, memory=memory)

    _init_mixer()
    recognizer = sr.Recognizer()
    configure_fast_recognizer(recognizer)
    mic = sr.Microphone()

    print(
        f"\n=== JARVIS Fast Desktop Daemon ONLINE (lang={lang_code}) ===\n"
        "Persistent mic + cached neural voices + instant Windows actions active. Ctrl+C to exit.\n",
        flush=True,
    )

    boot_msg = "జార్విస్ సిద్ధంగా ఉంది సాయి." if lang_code.lower().startswith("te") else "Jarvis online and ready, Sai."
    speak_async(boot_msg, "te-IN" if lang_code.lower().startswith("te") else "en-IE", controller)

    # Keep the hardware microphone stream OPEN ONCE across the entire session (huge latency win!)
    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.45)
        print("[Listening...]", flush=True)
        try:
            while True:
                try:
                    audio = recognizer.listen(source, timeout=3, phrase_time_limit=6)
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
                res = engine.handle_text(spoken, require_wake_word=require_wake_word, allow_direct_commands=True)
                if res.get("status") == "sleeping":
                    continue
                reply = res.get("reply", "")
                print(f"[Action] {res.get('intent')} -> {reply}", flush=True)
                if reply:
                    speak_async(reply, res.get("tts_lang", "en-IE"), controller)
        except KeyboardInterrupt:
            print("\nJarvis Daemon stopped.", flush=True)
    return 0
