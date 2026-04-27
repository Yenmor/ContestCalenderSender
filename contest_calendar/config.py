from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
from typing import Any


@dataclass(frozen=True)
class PlatformConfig:
    name: str
    enabled: bool = True
    tags: tuple[str, ...] = field(default_factory=tuple)
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CalendarConfig:
    provider: str = "google"
    enabled: bool = False
    dry_run: bool = True
    calendar_id: str = "primary"
    credentials_file: str = "secrets/google_oauth_client.json"
    token_file: str = "secrets/google_token.json"
    scopes: tuple[str, ...] = ("https://www.googleapis.com/auth/calendar.events",)
    event_prefix: str = ""
    reminders: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppConfig:
    database_path: str = "data/contest_calendar.sqlite3"
    default_timezone: str = "Asia/Shanghai"
    lookahead_days: int = 90
    run_interval_minutes: int = 360
    request_timeout_seconds: int = 20
    user_agent: str = "contest-calendar/0.1 (+https://local)"
    auto_sync_enabled: bool = True


@dataclass(frozen=True)
class Config:
    app: AppConfig
    calendar: CalendarConfig
    platforms: tuple[PlatformConfig, ...]
    path: Path


def load_config(path: str | Path) -> Config:
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    data = json.loads(config_path.read_text(encoding="utf-8"))

    app_data = data.get("app", {})
    calendar_data = data.get("calendar", {})
    platforms_data = data.get("platforms", [])

    app = AppConfig(
        database_path=app_data.get("database_path", AppConfig.database_path),
        default_timezone=app_data.get("default_timezone", AppConfig.default_timezone),
        lookahead_days=int(app_data.get("lookahead_days", AppConfig.lookahead_days)),
        run_interval_minutes=int(
            app_data.get("run_interval_minutes", AppConfig.run_interval_minutes)
        ),
        request_timeout_seconds=int(
            app_data.get(
                "request_timeout_seconds", AppConfig.request_timeout_seconds
            )
        ),
        user_agent=app_data.get("user_agent", AppConfig.user_agent),
        auto_sync_enabled=bool(
            app_data.get("auto_sync_enabled", AppConfig.auto_sync_enabled)
        ),
    )

    calendar = CalendarConfig(
        provider=calendar_data.get("provider", CalendarConfig.provider),
        enabled=bool(calendar_data.get("enabled", CalendarConfig.enabled)),
        dry_run=bool(calendar_data.get("dry_run", CalendarConfig.dry_run)),
        calendar_id=calendar_data.get("calendar_id", CalendarConfig.calendar_id),
        credentials_file=calendar_data.get(
            "credentials_file", CalendarConfig.credentials_file
        ),
        token_file=calendar_data.get("token_file", CalendarConfig.token_file),
        scopes=tuple(calendar_data.get("scopes", CalendarConfig.scopes)),
        event_prefix=calendar_data.get("event_prefix", CalendarConfig.event_prefix),
        reminders=dict(calendar_data.get("reminders", {})),
    )

    platforms = []
    for item in platforms_data:
        platforms.append(
            PlatformConfig(
                name=item["name"].strip().lower(),
                enabled=bool(item.get("enabled", True)),
                tags=tuple(item.get("tags", [])),
                options=dict(item.get("options", {})),
            )
        )

    return Config(app=app, calendar=calendar, platforms=tuple(platforms), path=config_path)
