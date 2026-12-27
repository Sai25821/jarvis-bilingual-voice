"""Flask REST API & animated hands-free Jarvis HUD host."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request, send_from_directory

from jarvis.engine import JarvisEngine
from jarvis.memory import JarvisMemory
from jarvis.windows_actions import WindowsController

STATIC_DIR = Path(__file__).parent / "static"


def create_app(db_path: str | Path | None = None, *, dry_run: bool = False) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR))
    resolved_db = db_path or os.getenv("JARVIS_DB", str(Path.cwd() / "data" / "jarvis.db"))
    memory = JarvisMemory(resolved_db)
    controller = WindowsController(dry_run=dry_run, captures_dir=Path.cwd() / "captures")
    engine = JarvisEngine(controller=controller, memory=memory)

    @app.get("/")
    def index() -> Response:
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/api/health")
    def health() -> Response:
        return jsonify(
            {
                "status": "online",
                "llm_configured": bool(os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")),
                "dry_run": dry_run,
            }
        )

    @app.get("/api/vitals")
    def vitals() -> Response:
        return jsonify(controller.get_system_vitals())

    @app.post("/api/command")
    def command() -> tuple[Response, int] | Response:
        payload: dict[str, Any] = request.get_json(silent=True) or {}
        text = str(payload.get("text", "")).strip()
        require_wake = bool(payload.get("require_wake_word", False))
        if not text:
            return jsonify({"error": "text is required"}), 400
        return jsonify(engine.handle_text(text, require_wake_word=require_wake))

    @app.get("/api/notes")
    def notes() -> Response:
        return jsonify({"notes": memory.list_notes(15)})

    @app.get("/api/reminders")
    def reminders() -> Response:
        return jsonify({"reminders": memory.list_reminders()})

    @app.get("/api/history")
    def history() -> Response:
        return jsonify({"history": memory.recent_history(25)})

    @app.post("/api/macros")
    def add_macro() -> tuple[Response, int] | Response:
        payload: dict[str, Any] = request.get_json(silent=True) or {}
        phrase = str(payload.get("phrase", "")).strip()
        target = str(payload.get("target_command", "")).strip()
        if not phrase or not target:
            return jsonify({"error": "phrase and target_command are required"}), 400
        memory.set_macro(phrase, target)
        return jsonify({"saved": True, "phrase": phrase, "target_command": target}), 201

    return app
