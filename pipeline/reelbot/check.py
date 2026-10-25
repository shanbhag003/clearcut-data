"""Checks each configured service from wherever this runs (locally or in GitHub Actions)."""

from __future__ import annotations

import requests

from . import config, publish, telegram
from .llm import _claude
from .store import R2Store, get_store


def check() -> bool:
    results: list[tuple[str, str]] = []

    def run(name: str, fn) -> None:
        try:
            results.append((name, "✅ " + fn()))
        except Exception as e:
            results.append((name, f"❌ {str(e)[:200]}"))

    def claude() -> str:
        reply = _claude('Return {"ok": true} as JSON.')
        if "ok" not in reply:
            raise RuntimeError(f"unexpected reply: {reply[:100]}")
        return f"answered ({config.CLAUDE_MODEL})"

    def r2() -> str:
        store = get_store()
        if not isinstance(store, R2Store):
            raise RuntimeError("R2_* not set")
        state = store.get_json("state.json", {})
        store.put_json("check.json", {"ok": True})
        return f"read/write ok, {len(state.get('drafts', {}))} drafts, {len(state.get('topics', {}))} topics"

    def tg() -> str:
        if not telegram.enabled():
            raise RuntimeError("TELEGRAM_* not set")
        return "bot @" + telegram._call("getMe")["username"]

    def instagram() -> str:
        token = config.env("IG_ACCESS_TOKEN")
        if not token:
            raise RuntimeError("IG_ACCESS_TOKEN not set")
        me = requests.get(f"{publish.IG_API}/me", params={"fields": "username,account_type", "access_token": token}, timeout=30).json()
        if "error" in me:
            raise RuntimeError(me["error"].get("message"))
        return f"@{me['username']} ({me.get('account_type')})"

    def youtube() -> str:
        if not publish.youtube_enabled():
            raise RuntimeError("YT_* not set")
        publish._youtube_access_token()
        return "refresh token works"

    for name, fn in [("Claude", claude), ("R2", r2), ("Telegram", tg), ("Instagram", instagram), ("YouTube", youtube)]:
        run(name, fn)
    report = "\n".join(f"{name}: {status}" for name, status in results)
    print(report)
    if telegram.enabled():
        telegram.send_message("Setup check\n" + report)
    return all(s.startswith("✅") for _, s in results)
