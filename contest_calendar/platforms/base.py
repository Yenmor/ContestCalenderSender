from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any

from ..config import AppConfig, PlatformConfig
from ..models import ContestEvent


class PlatformClient(ABC):
    name: str

    def __init__(self, app_config: AppConfig, platform_config: PlatformConfig):
        import requests

        self.app_config = app_config
        self.platform_config = platform_config
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": app_config.user_agent})

    @abstractmethod
    def fetch(self) -> list[ContestEvent]:
        raise NotImplementedError

    @property
    def lookahead_finish(self) -> datetime:
        return datetime.now(tz=timezone.utc) + timedelta(
            days=self.app_config.lookahead_days
        )

    def option(self, key: str, default: Any = None) -> Any:
        return self.platform_config.options.get(key, default)

    def get_json(self, url: str, **params: Any) -> Any:
        response = self.session.get(
            url,
            params=params,
            timeout=self.app_config.request_timeout_seconds,
        )
        response.raise_for_status()
        return response.json()

    def get_text(self, url: str, **params: Any) -> str:
        response = self.session.get(
            url,
            params=params,
            timeout=self.app_config.request_timeout_seconds,
        )
        response.raise_for_status()
        return response.text
