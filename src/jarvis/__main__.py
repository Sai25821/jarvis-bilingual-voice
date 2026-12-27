"""CLI entry point: python -m jarvis {serve|run|listen|vitals}."""

from __future__ import annotations

import argparse
import json
import webbrowser
from threading import Timer

from jarvis.engine import JarvisEngine
from jarvis.overlay import run_floating_overlay
from jarvis.server import create_app
from jarvis.voice_daemon import run_desktop_daemon
from jarvis.windows_actions import WindowsController


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jarvis", description="Bilingual EN+TE Hands-Free Jarvis Assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Start the animated hands-free Jarvis HUD web app.")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8090)
    p_serve.add_argument("--open-browser", action="store_true")

    p_run = sub.add_parser("run", help="Execute a single English/Telugu/Tenglish command.")
    p_run.add_argument("text")
    p_run.add_argument("--dry-run", action="store_true")

    p_listen = sub.add_parser("listen", help="Start optional headless desktop microphone daemon.")
    p_listen.add_argument("--lang", default="en-IN", help="Speech recognition locale (e.g. en-IN, te-IN, en-IE).")

    p_hud = sub.add_parser("hud", help="Launch floating Iron-Man Arc Reactor desktop overlay + hands-free mic.")
    p_hud.add_argument("--lang", default="en-IN", help="Speech recognition locale (e.g. en-IN, te-IN, en-IE).")

    sub.add_parser("vitals", help="Print live CPU/RAM/Disk/Battery vitals.")

    args = parser.parse_args(argv)

    if args.command == "serve":
        app = create_app()
        url = f"http://{args.host}:{args.port}"
        print(f"Jarvis HUD online at {url}")
        if args.open_browser:
            Timer(1.0, lambda: webbrowser.open(url)).start()
        app.run(host=args.host, port=args.port, debug=False)
        return 0

    if args.command == "run":
        engine = JarvisEngine(controller=WindowsController(dry_run=args.dry_run))
        print(json.dumps(engine.handle_text(args.text), ensure_ascii=False, indent=2))
        return 0

    if args.command == "listen":
        return run_desktop_daemon(lang_code=args.lang)

    if args.command == "hud":
        return run_floating_overlay(lang_code=args.lang)

    if args.command == "vitals":
        print(json.dumps(WindowsController().get_system_vitals(), indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
