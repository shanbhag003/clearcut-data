"""Minimal Telegram Bot API client for the review step."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

from . import config


def enabled() -> bool:
    return bool(config.env("TELEGRAM_BOT_TOKEN") and config.env("TELEGRAM_CHAT_ID"))


def _call(method: str, files: dict | None = None, **params: Any) -> Any:
    url = f"https://api.telegram.org/bot{config.env('TELEGRAM_BOT_TOKEN')}/{method}"
    if files:
        r = requests.post(url, data={k: v for k, v in params.items() if v is not None}, files=files, timeout=300)
    else:
        r = requests.post(url, json={k: v for k, v in params.items() if v is not None}, timeout=60)
    body = r.json()
    if not body.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {body.get('description')}")
    return body["result"]


def buttons(*rows: list[tuple[str, str]]) -> dict:
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def esc(text: str) -> str:
    """Escapes text for parse_mode=HTML."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def send_message(text: str, markup: dict | None = None, parse_mode: str | None = None) -> dict:
    return _call(
        "sendMessage",
        chat_id=config.env("TELEGRAM_CHAT_ID"),
        text=text[:4096],
        reply_markup=markup,
        parse_mode=parse_mode,
        link_preview_options={"is_disabled": True},
    )


def send_video(path: Path, caption: str, markup: dict | None = None) -> dict:
    import json

    with open(path, "rb") as f:
        return _call(
            "sendVideo",
            files={"video": (path.name, f, "video/mp4")},
            chat_id=config.env("TELEGRAM_CHAT_ID"),
            caption=caption[:1024],
            supports_streaming="true",
            reply_markup=json.dumps(markup) if markup else None,
        )


def send_photo(path: Path, caption: str) -> dict:
    with open(path, "rb") as f:
        return _call("sendPhoto", files={"photo": (path.name, f, "image/jpeg")}, chat_id=config.env("TELEGRAM_CHAT_ID"), caption=caption[:1024])


def get_updates(offset: int | None) -> list[dict]:
    return _call("getUpdates", offset=offset, timeout=0, allowed_updates=["callback_query", "message"])


def answer_callback(callback_id: str, text: str) -> None:
    try:
        _call("answerCallbackQuery", callback_query_id=callback_id, text=text)
    except RuntimeError:
        pass  # taps can only be answered for a few minutes; the hourly poll is usually later



def clear_buttons(chat_id: int, message_id: int) -> None:
    try:
        _call("editMessageReplyMarkup", chat_id=chat_id, message_id=message_id, reply_markup={"inline_keyboard": []})
    except RuntimeError:
        pass  # message too old or already edited
