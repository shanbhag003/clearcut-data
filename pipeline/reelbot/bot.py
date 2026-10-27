"""Everything you can do from Telegram.

Updates arrive in R2 under inbox/ (the Cloudflare Worker writes them the moment you
tap or type), or via getUpdates when no webhook is set. Quick actions happen here;
anything that needs a render (a new draft, a revision) is queued in state["jobs"]
for the `work` command, which runs on a machine with Node and the voice model.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from typing import Any

from . import config, telegram
from .llm import LLMUnavailable, complete_json
from .recipes import CATALOG, run_recipe
from .store import draft_key, get_store
from .topics import sync_topics

HELP = """clearcut.data bot

/topic <claim> — suggest something to test, e.g. /topic Is it always windy in Chicago?
/queue — topics waiting to be made
/wishlist — claims we can't test yet (need new data)
/make — make the next queued topic now
/help — this message

On a draft: ✅ Approve (posts at the daily slot), 🚀 Publish now, ✏️ Request changes (then type what to change), 🗑 Drop."""

TOPIC_PROMPT = """A creator suggested a claim for a short data video: "{text}"

These recipes can test claims with real data:
{catalog}

Prefer a data recipe (weather, climate) when it genuinely tests the claim. Otherwise use "sourced_claim"
for anything published facts plus simple maths can settle (sizes, distances, speeds, physics, history with
numbers), with params {{"claim": "...", "hook": "..."}}. For a contested decision with real costs on both sides
(a dam, a project clearing forest, a new airport), use "tradeoff" with the same params: it explains, it never
picks a side. For "who is / what is / how does X work" (a person, company, technology), use "explainer" with
the same params. Only opinions, predictions, or claims needing private or non-public data cannot be tested.
If a recipe can test it, return:
{{"recipe": "<name>", "id": "kebab-case-id", "claim": "the claim as a clean question",
  "params": {{...exactly the recipe's params..., "hook": "short headline with the key phrase in *asterisks*, ending in ?"}}}}
If none can, return:
{{"recipe": null, "claim": "the claim as a clean question", "data_needed": "what dataset would be needed to test it"}}
"""

DRAFT_ID = re.compile(r"\b(h\d{3})\b")


def _is_owner(user: dict[str, Any] | None) -> bool:
    return bool(user) and str(user.get("id")) == str(config.env("TELEGRAM_CHAT_ID"))


FINAL = ("dropped", "published", "expired", "blocked")


def _set_draft_status(store, state, did: str, status: str, **extra: Any) -> dict[str, Any] | None:
    """None if the draft is missing or already final (old buttons on a dropped draft do nothing)."""
    draft = store.get_json(draft_key(did))
    if not draft or draft.get("status") in FINAL:
        return None
    draft.update(status=status, **extra)
    store.put_json(draft_key(did), draft)
    state.setdefault("drafts", {})[did] = status
    return draft


def _callback(store, state: dict[str, Any], cb: dict[str, Any]) -> None:
    action, _, ref = cb.get("data", "").partition(":")
    msg = cb.get("message") or {}
    clear = True
    if action == "a":
        ok = _set_draft_status(store, state, ref, "approved")
        reply = f"✅ {ref} approved — posts at {config.PUBLISH_LABEL}" if ok else f"{ref} can't be changed (not found, or already dropped or published)"
    elif action == "p":
        ok = _set_draft_status(store, state, ref, "approved", publish_now=True)
        reply = f"🚀 {ref} publishing now…" if ok else f"{ref} can't be changed (not found, or already dropped or published)"
    elif action == "d":
        draft = _set_draft_status(store, state, ref, "dropped")
        reply = f"🗑 {ref} dropped" if draft else f"{ref} can't be changed (not found, or already dropped or published)"
    elif action == "c":
        state["awaiting_feedback"] = ref
        clear = False  # you can still approve this version instead
        telegram.send_message(
            f"✏️ What should change in {ref}? Reply with anything: wording, hook, caption, hashtags, "
            "or the data (e.g. 'use 30 years', 'compare Saturdays only').",
            {"force_reply": True, "input_field_placeholder": f"Changes for {ref}…"},
        )
        reply = ""
    elif action == "n":
        draft = store.get_json(draft_key(ref))
        clear = False
        reply = ""
        if draft:
            from .summary import full_notes

            for chunk in full_notes(draft):
                telegram.send_message(chunk)
    elif action in ("q", "s"):
        topic = state.get("topics", {}).get(ref)
        if topic:
            topic["status"] = "queued" if action == "q" else "skipped"
        reply = f"{'➕ Queued' if action == 'q' else 'Skipped'}: {ref}"
    elif action == "m":
        state.setdefault("jobs", []).append({"kind": "make", "topic": ref})
        if ref in state.get("topics", {}):
            state["topics"][ref]["status"] = "queued"
        reply = f"🎬 Making {ref} now — the draft arrives in ~5 minutes."
    else:
        return
    if msg and clear:
        telegram.clear_buttons(msg["chat"]["id"], msg["message_id"])
    if reply:
        telegram.send_message(reply)


def _suggest(state: dict[str, Any], text: str) -> None:
    if not text:
        telegram.send_message("Add the claim after the command, e.g. /topic Does it rain more on Mondays in Dublin?")
        return
    try:
        out = complete_json(TOPIC_PROMPT.format(text=text, catalog="\n".join(f"- {k}: {v}" for k, v in CATALOG.items())))
    except LLMUnavailable as e:
        telegram.send_message(f"Couldn't reach the writer ({e}). Try again in a bit.")
        return
    claim = str(out.get("claim") or text)
    if not out.get("recipe") or out.get("recipe") not in CATALOG:
        state.setdefault("wishlist", []).append(
            {"claim": claim, "data_needed": out.get("data_needed", ""), "added": dt.date.today().isoformat()}
        )
        telegram.send_message(
            f"📝 Saved to your wishlist: {claim}\n\nI can't test this yet. It needs: {out.get('data_needed', 'new data')}.\n"
            "New data sources get added as recipes in a coding session. /wishlist shows the list."
        )
        return
    tid = re.sub(r"[^a-z0-9-]", "", str(out.get("id", "")).lower())[:40] or f"topic-{len(state.get('topics', {})) + 1}"
    while tid in state.get("topics", {}):
        tid += "-2"
    topic = {"id": tid, "recipe": out["recipe"], "claim": claim, "params": out.get("params") or {}, "status": "proposed"}
    try:
        result = run_recipe(topic["recipe"], topic["params"])
    except Exception as e:
        telegram.send_message(f"⚠️ I understood it as {topic['params']}, but the data check failed: {e}\nTry rephrasing.")
        return
    state.setdefault("topics", {})[tid] = topic
    preview = "\n".join(f"{k}: {v}" for k, v in list(result.facts.items())[:5])
    telegram.send_message(
        f"✅ I can test this: {claim}\nRecipe: {topic['recipe']} {json.dumps(topic['params'], ensure_ascii=False)}\n\n"
        f"Data check passed:\n{preview}",
        telegram.buttons([("🎬 Make now", f"m:{tid}"), ("➕ Queue", f"q:{tid}"), ("Skip", f"s:{tid}")]),
    )


def _message(state: dict[str, Any], msg: dict[str, Any]) -> None:
    text = (msg.get("text") or "").strip()
    command, _, rest = text.partition(" ")
    command = command.split("@")[0].lower()
    if command in ("/start", "/help"):
        telegram.send_message(HELP)
    elif command == "/topic":
        _suggest(state, rest.strip())
    elif command == "/queue":
        queued = [t for t in state.get("topics", {}).values() if t["status"] == "queued"]
        telegram.send_message("Queued topics:\n" + ("\n".join(f"• {t['id']}: {t['claim']}" for t in queued) or "none — use /topic"))
    elif command == "/wishlist":
        items = state.get("wishlist", [])
        telegram.send_message("Wishlist (needs new data):\n" + ("\n".join(f"• {w['claim']} — {w['data_needed']}" for w in items) or "empty"))
    elif command == "/make":
        state.setdefault("jobs", []).append({"kind": "make", "topic": None})
        telegram.send_message("🎬 Making the next queued topic — the draft arrives in ~5 minutes.")
    elif text.startswith("/"):
        telegram.send_message("Unknown command.\n\n" + HELP)
    else:
        replied = DRAFT_ID.search((msg.get("reply_to_message") or {}).get("text", ""))
        target = replied.group(1) if replied else state.get("awaiting_feedback")
        if not target:
            telegram.send_message("Tap ✏️ Request changes on a draft first, then send what to change. /help for commands.")
            return
        state.setdefault("jobs", []).append({"kind": "revise", "draft": target, "feedback": text})
        state.pop("awaiting_feedback", None)
        telegram.send_message(f"Got it. Revising {target}: the writer, reviewer and render take ~5 minutes.")


def handle(store, state: dict[str, Any], update: dict[str, Any]) -> None:
    seen = state.setdefault("handled_updates", [])
    if update.get("update_id") in seen:
        return
    seen.append(update.get("update_id"))
    del seen[:-200]
    if "callback_query" in update and _is_owner(update["callback_query"].get("from")):
        telegram.answer_callback(update["callback_query"]["id"], "Got it")
        _callback(store, state, update["callback_query"])
    elif "message" in update and _is_owner(update["message"].get("from")):
        _message(state, update["message"])


def drain_inbox() -> bool:
    """Handles every waiting update. Returns True if render jobs are queued."""
    store = get_store()
    state = store.get_json("state.json", {})
    sync_topics(state)
    for key in sorted(store.list_keys("inbox/")):
        update = store.get_json(key)
        if update:
            handle(store, state, update)
        store.put_json("state.json", state)
        store.delete(key)
    if telegram.enabled() and not state.get("webhook"):
        try:
            for u in telegram.get_updates(state.get("tg_offset")):
                state["tg_offset"] = u["update_id"] + 1
                handle(store, state, u)
        except RuntimeError as e:
            if "webhook" not in str(e).lower():
                raise
    store.put_json("state.json", state)
    return bool(state.get("jobs"))


def work() -> None:
    """Runs queued render jobs one at a time; each re-reads state, so nothing is lost."""
    from .make import make, revise

    store = get_store()
    while True:
        state = store.get_json("state.json", {})
        jobs = state.get("jobs") or []
        if not jobs:
            return
        job = jobs.pop(0)
        store.put_json("state.json", state)
        try:
            if job["kind"] == "make":
                make(job.get("topic"))
            elif job["kind"] == "revise":
                revise(job["draft"], job["feedback"])
        except BaseException as e:  # SystemExit from "no topics" included
            telegram.send_message(f"⚠️ Job {job['kind']} failed: {str(e)[:300]}")
            if not isinstance(e, (Exception, SystemExit)):
                raise
