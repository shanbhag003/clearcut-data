"""Hourly job: read Telegram button presses, then publish approved drafts at the scheduled hour."""

from __future__ import annotations

import datetime as dt
import tempfile
from pathlib import Path
from typing import Any

from . import config, publish, telegram
from .store import draft_key, get_store, video_key


def _handle_callback(store, state: dict[str, Any], cb: dict[str, Any]) -> None:
    if str(cb["from"]["id"]) != str(config.env("TELEGRAM_CHAT_ID")):
        return  # only the owner can approve
    action, _, ref = cb.get("data", "").partition(":")
    msg = cb.get("message") or {}
    reply = "Done"
    if action in ("a", "p", "r", "g"):
        draft = store.get_json(draft_key(ref))
        if not draft:
            telegram.answer_callback(cb["id"], "Draft not found")
            return
        if action == "a":
            draft["status"] = "approved"
            reply = f"Approved — publishes at {config.PUBLISH_HOUR_UTC:02d}:00 UTC"
        elif action == "p":
            draft["status"] = "approved"
            draft["publish_now"] = True
            reply = "Publishing on this run"
        elif action == "r":
            draft["status"] = "rejected"
            reply = "Rejected"
        elif action == "g":
            draft["status"] = "rejected"
            state["topics"][draft["topic_id"]]["status"] = "queued"
            reply = "Topic re-queued for the next make run"
        store.put_json(draft_key(ref), draft)
        state.setdefault("drafts", {})[ref] = draft["status"]
    elif action in ("q", "s"):
        topic = state.get("topics", {}).get(ref)
        if topic:
            topic["status"] = "queued" if action == "q" else "skipped"
            reply = "Queued" if action == "q" else "Skipped"
    telegram.answer_callback(cb["id"], reply)
    if msg:
        telegram.clear_buttons(msg["chat"]["id"], msg["message_id"])
        telegram.send_message(f"{ref}: {reply}")


def _publish(store, state: dict[str, Any], draft: dict[str, Any]) -> None:
    did = draft["id"]
    results = draft.setdefault("published", {})
    video = video_key(did)
    if not store.exists(video):
        # Approved but never published before the 30-day cleanup removed the video.
        draft["status"] = state["drafts"][did] = "expired"
        store.put_json(draft_key(did), draft)
        telegram.send_message(f"{did}: video expired before publishing; tap Redo next time or re-queue the topic.")
        return
    errors = []

    ig_token = publish.instagram_token(state)
    if ig_token and "instagram" not in results:
        try:
            results["instagram"] = publish.publish_instagram(ig_token, store.public_url(video), draft["caption"])
        except Exception as e:
            errors.append(f"Instagram: {e}")

    if publish.youtube_enabled() and "youtube" not in results:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                local = store.get_file(video, Path(tmp) / "reel.mp4")
                results["youtube"] = publish.publish_youtube(local, draft["title"], draft["caption"])
        except Exception as e:
            errors.append(f"YouTube: {e}")

    if not ig_token and not publish.youtube_enabled():
        errors.append("No platform configured (IG_ACCESS_TOKEN / YT_* secrets)")
    # Retry failed platforms next hour; published ones are not posted twice.
    draft["status"] = "published" if results and not errors else "approved"
    draft["publish_errors"] = errors
    if draft["status"] == "published":
        draft.pop("publish_now", None)
        state["last_published"] = dt.datetime.now(dt.timezone.utc).date().isoformat()
    store.put_json(draft_key(did), draft)
    state["drafts"][did] = draft["status"]
    links = []
    if "instagram" in results:
        links.append(f"Instagram media {results['instagram']}")
    if "youtube" in results:
        links.append(f"https://youtube.com/shorts/{results['youtube']}")
    telegram.send_message(f"{did}: {draft['status'].upper()}\n" + "\n".join(links + errors))


def poll() -> None:
    store = get_store()
    state = store.get_json("state.json", {})
    if telegram.enabled():
        updates = telegram.get_updates(state.get("tg_offset"))
        for u in updates:
            state["tg_offset"] = u["update_id"] + 1
            if "callback_query" in u:
                _handle_callback(store, state, u["callback_query"])
        store.put_json("state.json", state)

    now = dt.datetime.now(dt.timezone.utc)
    for did, status in list(state.get("drafts", {}).items()):
        if status != "approved":
            continue
        draft = store.get_json(draft_key(did))
        if not draft:
            continue
        scheduled = now.hour >= config.PUBLISH_HOUR_UTC and state.get("last_published") != now.date().isoformat()
        if draft.get("publish_now") or scheduled:
            _publish(store, state, draft)
            store.put_json("state.json", state)
            break  # one reel per run; scheduled ones go out at most once a day
