"""CLI: python -m reelbot <make|poll|ideas|check> [options]"""

from __future__ import annotations

import argparse
import sys


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    parser = argparse.ArgumentParser(prog="reelbot")
    sub = parser.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="produce one draft reel and send it for review")
    m.add_argument("--topic", help="topic id from topics.yaml (default: next queued)")
    m.add_argument("--no-llm", action="store_true", help="keep template narration")
    m.add_argument("--no-notify", action="store_true", help="don't send to Telegram")
    sub.add_parser("poll", help="handle Telegram buttons and publish approved reels")
    i = sub.add_parser("ideas", help="ask the LLM for new topics and send them to Telegram")
    i.add_argument("-n", type=int, default=5)
    sub.add_parser("check", help="test every configured service and report to Telegram")
    args = parser.parse_args()

    if args.cmd == "make":
        from .make import make

        make(args.topic, use_llm=not args.no_llm, notify=not args.no_notify)
    elif args.cmd == "poll":
        from .review import poll

        poll()
    elif args.cmd == "ideas":
        from .ideas import propose

        propose(args.n)
    elif args.cmd == "check":
        from .check import check

        check()


if __name__ == "__main__":
    main()
