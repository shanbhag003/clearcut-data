"""Publishing approved drafts: "Publish now" ones immediately, the rest at the daily slot."""

from __future__ import annotations

import datetime as dt
import tempfile
from pathlib import Path
from typing import Any

from . import config, publish, telegram
from .bot import drain_inbox
from .store import draft_key, get_store, video_key


def _publish(store, state: dict[str, Any], draft: dict[str, Any]) -> None:
    did = draft["id"]
    results = draft.setdefault("published", {})
    video = video_key(did)
    if not store.exists(video):
        # Approved but never published before the 30-day cleanup removed the video.
        draft["status"] = state["drafts"][did] = "expired"
        store.put_json(draft_key(did), draft)
        telegram.send_message(f"{did}: video expired before publishing. /topic it again to remake it.")
        return
    errors = []

    platforms = draft.get("platforms") or ["instagram", "youtube"]
    ig_token = publish.instagram_token(state) if "instagram" in platforms else None
    if ig_token and "instagram" not in results:
        try:
            cover = f"videos/{did}-cover.jpg"
            cover_url = store.public_url(cover) if store.exists(cover) else None
            results["instagram"] = publish.publish_instagram(ig_token, store.public_url(video), draft["caption"], cover_url)
        except Exception as e:
            errors.append(f"Instagram: {e}")

    if "youtube" in platforms and publish.youtube_enabled() and "youtube" not in results:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                local = store.get_file(video, Path(tmp) / "reel.mp4")
                results["youtube"] = publish.publish_youtube(local, draft["title"], draft.get("caption_youtube") or draft["caption"])
        except Exception as e:
            errors.append(f"YouTube: {e}")

    if not results and not ig_token and not ("youtube" in platforms and publish.youtube_enabled()):
        errors.append("No platform configured (IG_ACCESS_TOKEN / YT_* secrets)")
    # Retry failed platforms next run; platforms already posted to are not posted twice.
    draft["status"] = "published" if results and not errors else "approved"
    draft["publish_errors"] = errors
    if draft["status"] == "published":
        draft.pop("publish_now", None)
        state["last_published"] = dt.datetime.now(dt.timezone.utc).date().isoformat()
    store.put_json(draft_key(did), draft)
    state["drafts"][did] = draft["status"]
    links = []
    if "instagram" in results:
        links.append(f"Instagram: posted (media {results['instagram']})")
    if "youtube" in results:
        links.append(f"YouTube: https://youtube.com/shorts/{results['youtube']}")
    telegram.send_message(f"{did}: {draft['status'].upper()}\n" + "\n".join(links + errors))


def publish_due() -> None:
    store = get_store()
    state = store.get_json("state.json", {})
    now = dt.datetime.now(dt.timezone.utc)
    slot_open = (now.hour, now.minute) >= config.PUBLISH_TIME_UTC and state.get("last_published") != now.date().isoformat()
    for did, status in list(state.get("drafts", {}).items()):
        if status != "approved":
            continue
        draft = store.get_json(draft_key(did))
        if draft and (draft.get("publish_now") or slot_open):
            _publish(store, state, draft)
            store.put_json("state.json", state)
            slot_open = False  # scheduled posts go out at most once a day; "publish now" ones always do


def poll() -> bool:
    """Handle Telegram, then publish whatever is due. Returns True if render jobs are waiting."""
    has_jobs = drain_inbox()
    publish_due()
    return has_jobs
