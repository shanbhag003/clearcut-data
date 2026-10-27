"""Publish an approved draft to Instagram Reels and YouTube Shorts (both free APIs)."""

from __future__ import annotations

import datetime as dt
import time
from pathlib import Path
from typing import Any

import requests

from . import config

IG_API = f"https://graph.instagram.com/{config.env('IG_API_VERSION', 'v23.0')}"


# ---------- Instagram (Instagram API with Instagram Login; no Facebook Page needed) ----------

def _check(r: requests.Response) -> requests.Response:
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    return r


def instagram_token(state: dict[str, Any]) -> str | None:
    """Long-lived tokens last 60 days; refresh weekly and keep the newest in state."""
    saved = state.get("ig_token") or {}
    token = saved.get("token") or config.env("IG_ACCESS_TOKEN")
    if not token:
        return None
    refreshed = dt.datetime.fromisoformat(saved["refreshed"]) if saved.get("refreshed") else None
    if not refreshed or dt.datetime.now(dt.timezone.utc) - refreshed > dt.timedelta(days=7):
        r = requests.get(
            "https://graph.instagram.com/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": token},
            timeout=30,
        )
        if r.ok:
            token = r.json()["access_token"]
            state["ig_token"] = {"token": token, "refreshed": dt.datetime.now(dt.timezone.utc).isoformat()}
    return token


def publish_instagram(token: str, video_url: str, caption: str, cover_url: str | None = None) -> str:
    user = config.env("IG_USER_ID", "me")
    data = {"media_type": "REELS", "video_url": video_url, "caption": caption[:2200], "share_to_feed": "true", "access_token": token}
    if cover_url:
        data["cover_url"] = cover_url  # the designed cover instead of a random frame
    r = requests.post(
        f"{IG_API}/{user}/media",
        data=data,
        timeout=60,
    )
    _check(r)
    container = r.json()["id"]
    for _ in range(60):  # Instagram fetches and transcodes the video; usually under a minute
        status = requests.get(f"{IG_API}/{container}", params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
        if status.get("status_code") == "FINISHED":
            break
        if status.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram processing failed: {status.get('status')}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram processing timed out")
    r = requests.post(f"{IG_API}/{user}/media_publish", data={"creation_id": container, "access_token": token}, timeout=60)
    _check(r)
    return r.json()["id"]


# ---------- YouTube Shorts ----------

def youtube_enabled() -> bool:
    return all(config.env(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"))


def _youtube_access_token() -> str:
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": config.env("YT_CLIENT_ID"),
            "client_secret": config.env("YT_CLIENT_SECRET"),
            "refresh_token": config.env("YT_REFRESH_TOKEN"),
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    _check(r)
    return r.json()["access_token"]


def _youtube_safe(text: str) -> str:
    """YouTube rejects < and > anywhere in titles and descriptions ("invalid video description")."""
    return text.replace(" < ", " less than ").replace(" > ", " more than ").replace("<", "‹").replace(">", "›")


def publish_youtube(video: Path, title: str, description: str) -> str:
    token = _youtube_access_token()
    meta = {
        "snippet": {
            "title": _youtube_safe(f"{title} #Shorts")[:100],
            "description": _youtube_safe(description)[:4900],
            "categoryId": "27",  # Education
        },
        "status": {"privacyStatus": config.env("YT_PRIVACY", "public"), "selfDeclaredMadeForKids": False},
    }
    size = video.stat().st_size
    r = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {token}",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(size),
        },
        json=meta,
        timeout=60,
    )
    _check(r)
    with open(video, "rb") as f:
        up = requests.put(r.headers["Location"], data=f, headers={"Content-Type": "video/mp4", "Content-Length": str(size)}, timeout=600)
    _check(up)
    return up.json()["id"]
