from __future__ import annotations

from typing import Any

import yaml

from . import config


def sync_topics(state: dict[str, Any]) -> None:
    """Adds topics from topics.yaml that the state has not seen yet."""
    topics = state.setdefault("topics", {})
    if config.TOPICS_FILE.exists():
        for t in yaml.safe_load(config.TOPICS_FILE.read_text(encoding="utf-8")) or []:
            topics.setdefault(t["id"], {**t, "status": "queued"})
