from __future__ import annotations

from importlib import import_module


REGISTRY: dict[str, str] = {
    "atcoder": "contest_calendar.platforms.atcoder:AtCoderClient",
    "codeforces": "contest_calendar.platforms.codeforces:CodeforcesClient",
    "ctftime": "contest_calendar.platforms.ctftime:CTFtimeClient",
}


def get_client_class(name: str):
    target = REGISTRY.get(name)
    if target is None:
        return None
    module_name, class_name = target.split(":", 1)
    module = import_module(module_name)
    return getattr(module, class_name)
