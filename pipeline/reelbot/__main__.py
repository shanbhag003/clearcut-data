"""CLI: python -m reelbot <make|inbox|work|poll|ideas|check> [options]"""

from __future__ import annotations

import argparse
import os
import sys


def _github_output(**values: str) -> None:
    """Lets a workflow decide whether to start the (slower) render job."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.writelines(f"{k}={v}\n" for k, v in values.items())


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    parser = argparse.ArgumentParser(prog="reelbot")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="produce one draft reel and send it for review")
    m.add_argument("--topic", help="topic id (default: next queued)")
    m.add_argument("--no-notify", action="store_true", help="don't send to Telegram")
    m.add_argument("--only", choices=["instagram", "youtube"], help="publish this draft to one platform only")
    m.add_argument("--if-free", action="store_true", help="skip if a draft is already waiting for review or its slot")
    sub.add_parser("inbox", help="handle Telegram taps and messages (quick)")
    sub.add_parser("work", help="run queued render jobs: new drafts and revisions")
    sub.add_parser("poll", help="inbox + publish approved reels that are due")
    i = sub.add_parser("ideas", help="ask the LLM for new topics and send them to Telegram")
    i.add_argument("-n", type=int, default=5)
    sub.add_parser("check", help="test every configured service and report to Telegram")
    args = parser.parse_args()

    if args.cmd == "make":
        from .make import draft_waiting, make

        if args.if_free and (waiting := draft_waiting()):
            print(f"Skipped: {waiting} is still waiting for review or its posting slot (one reel a day).")
            return
        make(args.topic, notify=not args.no_notify, platforms=(args.only,) if args.only else ("instagram", "youtube"))
    elif args.cmd == "inbox":
        from .bot import drain_inbox

        _github_output(has_jobs=str(drain_inbox()).lower())
    elif args.cmd == "work":
        from .bot import work

        work()
    elif args.cmd == "poll":
        from .review import poll

        _github_output(has_jobs=str(poll()).lower())
    elif args.cmd == "ideas":
        from .ideas import propose

        propose(args.n)
    elif args.cmd == "check":
        from .check import check

        check()


if __name__ == "__main__":
    main()
