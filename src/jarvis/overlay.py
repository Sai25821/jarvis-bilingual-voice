"""Frameless, always-on-top floating Iron-Man Arc Reactor desktop overlay for Jarvis."""

from __future__ import annotations

import math
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path

from jarvis.engine import JarvisEngine
from jarvis.memory import JarvisMemory
from jarvis.voice_daemon import _ensure_utf8_console, _init_mixer, configure_fast_recognizer, speak_async
from jarvis.windows_actions import WindowsController

# Transparency key color for Windows frameless floating effect
_CHROMA = "#010203"

_MODE_COLORS = {
    "listening": ("#38bdf8", "#0284c7", "#e0f2fe"),
    "thinking": ("#f59e0b", "#d97706", "#fef3c7"),
    "speaking": ("#2dd4bf", "#0d9488", "#ccfbf1"),
    "idle": ("#0ea5e9", "#0369a1", "#bae6fd"),
    "error": ("#ef4444", "#b91c1c", "#fee2e2"),
}


class ArcReactorOverlay:
    """Floating Iron-Man Arc Reactor symbol that glows and displays live Jarvis status."""

    def __init__(self, lang_code: str = "en-IN") -> None:
        self.lang_code = lang_code
        self.voice_override: str | None = None
        self.offline_only = False
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.stop_event = threading.Event()
        self.mode = "idle"
        self.caption = "JARVIS ONLINE"
        self.angle = 0.0
        self.pulse = 0.0
        self._drag_x = 0
        self._drag_y = 0

        self.root = tk.Tk()
        self.root.title("JARVIS Arc Reactor")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        if sys.platform == "win32":
            self.root.wm_attributes("-transparentcolor", _CHROMA)
        self.root.configure(bg=_CHROMA)

        w, h = 290, 220
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{sw - w - 26}+{sh - h - 70}")

        self.canvas = tk.Canvas(self.root, width=w, height=h, bg=_CHROMA, highlightthickness=0)
        self.canvas.pack()

        # Drag support + right-click context menu
        self.canvas.bind("<Button-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._on_drag)

        self.menu = tk.Menu(self.root, tearoff=0, bg="#0f172a", fg="#e2e8f0")
        self.menu.add_command(label="Mic: English + Tenglish (en-IN)", command=lambda: self._set_lang("en-IN"))
        self.menu.add_command(label="Mic: తెలుగు (te-IN)", command=lambda: self._set_lang("te-IN"))
        self.menu.add_command(label="Mic: Irish English (en-IE)", command=lambda: self._set_lang("en-IE"))
        self.menu.add_separator()
        self.menu.add_command(label="Voice: British Jarvis Male (Ryan)", command=lambda: self._set_voice("en-GB-RyanNeural", False))
        self.menu.add_command(label="Voice: Irish Male (Connor)", command=lambda: self._set_voice("en-IE-ConnorNeural", False))
        self.menu.add_command(label="Voice: Indian English Male (Prabhat)", command=lambda: self._set_voice("en-IN-PrabhatNeural", False))
        self.menu.add_command(label="Voice: Telugu Male (Mohan)", command=lambda: self._set_voice("te-IN-MohanNeural", False))
        self.menu.add_command(label="Voice: Offline Windows Male (Private)", command=lambda: self._set_voice(None, True))
        self.menu.add_separator()
        self.menu.add_command(label="Quit JARVIS", command=self._quit)
        self.canvas.bind("<Button-3>", self._show_menu)

        self.worker = threading.Thread(target=self._voice_loop, daemon=True)
        self.worker.start()

        self._tick()

    def _set_lang(self, code: str) -> None:
        self.lang_code = code
        self.events.put(("listening", f"Mic -> {code}"))

    def _set_voice(self, voice: str | None, offline: bool) -> None:
        self.voice_override = voice
        self.offline_only = offline
        lbl = "Offline Male" if offline else (voice or "Auto")
        self.events.put(("speaking", f"Voice -> {lbl}"))

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event: tk.Event) -> None:
        x = self.root.winfo_x() + event.x - self._drag_x
        y = self.root.winfo_y() + event.y - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def _show_menu(self, event: tk.Event) -> None:
        self.menu.tk_popup(event.x_root, event.y_root)

    def _quit(self) -> None:
        self.stop_event.set()
        self.root.destroy()

    def _voice_loop(self) -> None:
        _ensure_utf8_console()
        try:
            import speech_recognition as sr  # type: ignore
        except ImportError:
            self.events.put(("error", "Run SETUP_OPTIONAL_VOICE.bat"))
            return

        memory = JarvisMemory(Path.cwd() / "data" / "jarvis.db")
        controller = WindowsController(captures_dir=Path.cwd() / "captures")
        engine = JarvisEngine(controller=controller, memory=memory)

        _init_mixer()
        recognizer = sr.Recognizer()
        configure_fast_recognizer(recognizer)
        mic = sr.Microphone()

        greet = "జార్విస్ సిద్ధంగా ఉంది సాయి." if self.lang_code.startswith("te") else "Jarvis online, Sai. Ready."
        self.events.put(("speaking", greet))
        print(f"[Jarvis] {greet}", flush=True)
        speak_async(
            greet,
            "te-IN" if self.lang_code.startswith("te") else "en-IE",
            controller,
            offline_only=self.offline_only,
            voice_override=self.voice_override,
        )

        # Keep microphone stream OPEN ONCE (eliminates 300-800ms reopen delay per phrase!)
        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.45)
            while not self.stop_event.is_set():
                self.events.put(("listening", f"Listening ({self.lang_code})"))
                try:
                    audio = recognizer.listen(source, timeout=3, phrase_time_limit=6)
                except sr.WaitTimeoutError:
                    continue
                except Exception:
                    continue
                try:
                    spoken = recognizer.recognize_google(audio, language=self.lang_code)
                except sr.UnknownValueError:
                    continue
                except Exception as exc:
                    self.events.put(("error", "Mic/STT retry..."))
                    print(f"[STT Error] {exc}", flush=True)
                    continue

                print(f"[Heard] {spoken}", flush=True)
                self.events.put(("thinking", spoken[:38]))
                res = engine.handle_text(spoken, require_wake_word=True, allow_direct_commands=True)
                if res.get("status") == "sleeping":
                    continue

                reply = res.get("reply", "")
                print(f"[Action] {res.get('intent')} -> {reply}", flush=True)
                self.events.put(("speaking", reply[:46]))
                if reply:
                    speak_async(
                        reply,
                        res.get("tts_lang", "en-IE"),
                        controller,
                        offline_only=self.offline_only,
                        voice_override=self.voice_override,
                    )

    def _tick(self) -> None:
        while not self.events.empty():
            self.mode, self.caption = self.events.get_nowait()

        speed = {"listening": 3.0, "thinking": 9.0, "speaking": 6.0, "idle": 1.4, "error": 2.0}.get(self.mode, 2.0)
        self.angle = (self.angle + speed) % 360.0
        self.pulse = (self.pulse + (0.24 if self.mode == "speaking" else 0.1)) % (2 * math.pi)
        self._draw_reactor()
        self.root.after(33, self._tick)

    def _draw_reactor(self) -> None:
        c = self.canvas
        c.delete("all")
        primary, secondary, core = _MODE_COLORS.get(self.mode, _MODE_COLORS["idle"])
        cx, cy = 145, 132
        p = math.sin(self.pulse) * (6 if self.mode == "speaking" else 3)

        # Status pill above Arc Reactor
        c.create_rectangle(14, 12, 276, 46, fill="#081326", outline=primary, width=1.5)
        c.create_text(145, 29, text=self.caption, fill=core, font=("Segoe UI", 9, "bold"), width=246)

        # Outer dark ring backdrop
        c.create_oval(cx - 72 - p * 0.4, cy - 72 - p * 0.4, cx + 72 + p * 0.4, cy + 72 + p * 0.4, fill="#071224", outline=secondary, width=2)

        # Rotating Arc Reactor segments
        for i in range(6):
            start = self.angle + i * 60
            c.create_arc(
                cx - 64, cy - 64, cx + 64, cy + 64,
                start=start, extent=38, style=tk.ARC, outline=primary, width=5,
            )

        # Counter-rotating inner ring
        for i in range(4):
            start = -self.angle * 1.6 + i * 90
            c.create_arc(
                cx - 46, cy - 46, cx + 46, cy + 46,
                start=start, extent=52, style=tk.ARC, outline=core, width=2.5,
            )

        # Iconic Iron-Man inverted triangle core
        r_tri = 30 + p * 0.5
        pts = [
            cx - r_tri, cy - r_tri * 0.58,
            cx + r_tri, cy - r_tri * 0.58,
            cx, cy + r_tri * 0.92,
        ]
        c.create_polygon(pts, fill=secondary, outline=core, width=3)
        c.create_oval(cx - 10 - p * 0.3, cy - 10 - p * 0.3, cx + 10 + p * 0.3, cy + 10 + p * 0.3, fill=core, outline="")

        # Label underneath
        c.create_text(cx, cy + 80, text="J.A.R.V.I.S.", fill=primary, font=("Consolas", 8, "bold"))

    def run(self) -> int:
        self.root.mainloop()
        return 0


def run_floating_overlay(lang_code: str = "en-IN") -> int:
    overlay = ArcReactorOverlay(lang_code=lang_code)
    return overlay.run()
