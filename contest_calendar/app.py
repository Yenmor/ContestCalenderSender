from __future__ import annotations

import argparse

from .config import load_config
from .runner import run_once


def main() -> None:
    parser = argparse.ArgumentParser(prog="contest-calendar")
    parser.add_argument("--config", dest="root_config", help="Path to config JSON")
    subparsers = parser.add_subparsers(dest="command")
    once_parser = subparsers.add_parser("once", help="Fetch and sync once")
    once_parser.add_argument("--config", dest="command_config", help="Path to config JSON")
    serve_parser = subparsers.add_parser("serve", help="Run scheduled fetch and sync")
    serve_parser.add_argument("--config", dest="command_config", help="Path to config JSON")
    auth_parser = subparsers.add_parser(
        "auth-google", help="Create or refresh Google Calendar OAuth token"
    )
    auth_parser.add_argument("--config", dest="command_config", help="Path to config JSON")
    web_parser = subparsers.add_parser("web", help="Run Web UI and background sync")
    web_parser.add_argument("--config", dest="command_config", help="Path to config JSON")
    web_parser.add_argument("--host", default="127.0.0.1")
    web_parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    command = args.command or "once"
    config_path = getattr(args, "command_config", None) or args.root_config or "config.json"

    from .bootstrap import ensure_runtime

    ensure_runtime(config_path)

    if command == "web":
        from .web import run_web

        run_web(config_path, host=args.host, port=args.port)
        return

    config = load_config(config_path)

    if command == "once":
        run_once(config)
        return

    if command == "auth-google":
        from .calendar import GoogleCalendarSync

        GoogleCalendarSync(config.calendar).authorize()
        print(f"[auth] token ready: {config.calendar.token_file}")
        return

    if command == "serve":
        from apscheduler.schedulers.blocking import BlockingScheduler

        scheduler = BlockingScheduler(timezone=config.app.default_timezone)
        scheduler.add_job(
            lambda: run_once(config),
            trigger="interval",
            minutes=config.app.run_interval_minutes,
            id="contest-calendar-sync",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        print("[serve] running initial sync")
        run_once(config)
        print(
            "[serve] scheduled every "
            f"{config.app.run_interval_minutes} minutes"
        )
        scheduler.start()
        return

    parser.error(f"Unknown command: {command}")
