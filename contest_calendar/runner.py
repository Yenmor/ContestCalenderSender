from __future__ import annotations

from .config import Config
from .db import Store
from .platforms import get_client_class
from .sync import SyncService


def run_once(config: Config) -> tuple[int, int]:
    store = Store(config.app.database_path)
    try:
        store.init()
        events = []
        for platform_config in config.platforms:
            if not platform_config.enabled:
                continue
            try:
                client_type = get_client_class(platform_config.name)
                if client_type is None:
                    print(f"[skip] unknown platform: {platform_config.name}")
                    continue
                client = client_type(config.app, platform_config)
                platform_events = client.fetch()
                print(f"[fetch] {platform_config.name}: {len(platform_events)} events")
                events.extend(platform_events)
            except Exception as exc:
                print(f"[error] {platform_config.name} failed: {exc}")

        changes = store.upsert_events(events)
        sync_service = SyncService(config, store)
        sync_candidates = store.events_needing_sync(sync_service.calendar.provider)
        print(
            f"[store] {len(events)} fetched, {len(changes)} changed, "
            f"{len(sync_candidates)} need sync"
        )
        sync_service.sync_changes(sync_candidates)
        print(f"[sync] {len(sync_candidates)} pushed")
        return len(events), len(sync_candidates)
    finally:
        store.close()
