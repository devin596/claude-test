#!/usr/bin/env python3
"""Follow Up Boss tasks helper: list open tasks, and complete them safely.

Auth: reads FUB_API_KEY from the environment (never hardcoded/committed) and
uses HTTP Basic Auth with the API key as username and an empty password.

Examples:
    # List open tasks (no changes)
    python fub_tasks.py list

    # List only overdue open tasks
    python fub_tasks.py list --overdue

    # Preview what completing overdue tasks would do (DRY RUN — default)
    python fub_tasks.py complete --overdue

    # Actually complete them (requires explicit --confirm)
    python fub_tasks.py complete --overdue --confirm

    # Complete specific task IDs
    python fub_tasks.py complete --id 123 --id 456 --confirm

Completing a task is a write to your live CRM. The `complete` command does a
dry run by default and only writes when you pass --confirm.
"""

import argparse
import base64
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.followupboss.com/v1"


def get_api_key() -> str:
    key = os.environ.get("FUB_API_KEY")
    if not key:
        sys.exit(
            "ERROR: FUB_API_KEY is not set.\n"
            "Set it first, e.g.:  export FUB_API_KEY='your_key_here'"
        )
    return key


def _auth_header(api_key: str) -> str:
    token = base64.b64encode(f"{api_key}:".encode()).decode()
    return f"Basic {token}"


def _request(method: str, path: str, api_key: str, body: dict | None = None) -> dict:
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "Authorization": _auth_header(api_key),
        "Accept": "application/json",
        "User-Agent": "fub-tasks/1.0",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        if e.code == 401:
            sys.exit("FAILED: 401 Unauthorized — the API key was rejected.")
        sys.exit(f"FAILED: HTTP {e.code} {e.reason} for {method} {path}\n{detail}")
    except urllib.error.URLError as e:
        sys.exit(
            f"FAILED: could not reach {API_BASE} — {e.reason}\n"
            "This environment's network policy may block outbound calls; "
            "run from a machine with internet access."
        )


def fetch_open_tasks(api_key: str) -> list[dict]:
    """Return all incomplete tasks, following pagination."""
    tasks: list[dict] = []
    offset = 0
    limit = 100
    while True:
        query = urllib.parse.urlencode(
            {"isCompleted": "false", "limit": limit, "offset": offset}
        )
        data = _request("GET", f"/tasks?{query}", api_key)
        batch = data.get("tasks", [])
        tasks.extend(batch)
        meta = data.get("_metadata", {})
        total = meta.get("total")
        offset += len(batch)
        if not batch or (total is not None and offset >= total):
            break
    return tasks


def _due_date(task: dict) -> dt.date | None:
    raw = task.get("dueDate") or task.get("date")
    if not raw:
        return None
    try:
        return dt.date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def is_overdue(task: dict, today: dt.date) -> bool:
    due = _due_date(task)
    return due is not None and due < today


def filter_tasks(tasks: list[dict], args) -> list[dict]:
    today = dt.date.today()
    selected = tasks
    if getattr(args, "today", False):
        selected = [t for t in selected if _due_date(t) == today]
    if getattr(args, "due", None):
        target = dt.date.fromisoformat(args.due)
        selected = [t for t in selected if _due_date(t) == target]
    if args.overdue:
        selected = [t for t in selected if is_overdue(t, today)]
    if getattr(args, "id", None):
        wanted = {str(i) for i in args.id}
        selected = [t for t in selected if str(t.get("id")) in wanted]
    return selected


def print_tasks(tasks: list[dict]) -> None:
    if not tasks:
        print("No matching open tasks.")
        return
    print(f"{'ID':<10} {'DUE':<12} NAME")
    print("-" * 60)
    for t in tasks:
        due = _due_date(t)
        due_str = due.isoformat() if due else "(none)"
        name = t.get("name") or t.get("type") or "(unnamed task)"
        print(f"{str(t.get('id','?')):<10} {due_str:<12} {name}")
    print(f"\n{len(tasks)} task(s).")


def cmd_list(api_key: str, args) -> int:
    tasks = filter_tasks(fetch_open_tasks(api_key), args)
    print_tasks(tasks)
    return 0


def cmd_complete(api_key: str, args) -> int:
    # Guard against completing everything by accident (before any network call).
    if not (args.id or args.overdue or args.today or args.due or args.all):
        sys.exit(
            "Refusing to target ALL open tasks without an explicit filter.\n"
            "Use --today, --due, --overdue, --id, or pass --all to confirm you mean everything."
        )

    tasks = filter_tasks(fetch_open_tasks(api_key), args)

    if not tasks:
        print("No matching open tasks to complete.")
        return 0

    print("The following task(s) would be completed:")
    print_tasks(tasks)

    if not args.confirm:
        print("\nDRY RUN — nothing was changed. Re-run with --confirm to apply.")
        return 0

    print("\nCompleting tasks ...")
    done = 0
    for t in tasks:
        tid = t.get("id")
        _request("PUT", f"/tasks/{tid}", api_key, body={"isCompleted": True})
        print(f"  completed task {tid}")
        done += 1
    print(f"\nDone. Completed {done} task(s).")
    return 0


def _next_day(d: dt.date, weekdays_only: bool) -> dt.date:
    d += dt.timedelta(days=1)
    while weekdays_only and d.weekday() >= 5:  # Sat=5, Sun=6
        d += dt.timedelta(days=1)
    return d


def _assign_new_dates(tasks: list[dict], args) -> list[tuple[dict, dt.date]]:
    """Pair each task with its new due date based on --to / --spread / --by / --per-day."""
    if args.to:
        target = dt.date.fromisoformat(args.to)
        return [(t, target) for t in tasks]
    if args.by is not None:
        return [
            (t, (_due_date(t) or dt.date.today()) + dt.timedelta(days=args.by))
            for t in tasks
        ]
    if getattr(args, "per_day", None):
        # Distribute N tasks per day across consecutive (week)days, computing
        # dates from the local clock so there is no manual date entry.
        start = (
            dt.date.fromisoformat(args.start)
            if getattr(args, "start", None)
            else dt.date.today() + dt.timedelta(days=1)
        )
        while args.weekdays and start.weekday() >= 5:
            start += dt.timedelta(days=1)
        pairs: list[tuple[dict, dt.date]] = []
        date, on_day = start, 0
        for t in tasks:
            if on_day >= args.per_day:
                date = _next_day(date, args.weekdays)
                on_day = 0
            pairs.append((t, date))
            on_day += 1
        return pairs
    if args.spread:
        dates = [dt.date.fromisoformat(d) for d in args.spread]
        n, k = len(tasks), len(dates)
        base, rem = divmod(n, k)
        pairs = []
        idx = 0
        for i, d in enumerate(dates):
            size = base + (1 if i < rem else 0)
            for t in tasks[idx : idx + size]:
                pairs.append((t, d))
            idx += size
        return pairs
    return []


def cmd_reschedule(api_key: str, args) -> int:
    # Same safety guard as complete: require an explicit filter.
    if not (args.id or args.overdue or args.today or args.due or args.all):
        sys.exit(
            "Refusing to target ALL open tasks without an explicit filter.\n"
            "Use --today, --due, --overdue, --id, or pass --all."
        )
    if not (args.to or args.spread or args.by is not None or getattr(args, "per_day", None)):
        sys.exit(
            "Specify where to move tasks: --to DATE, --spread DATE DATE..., "
            "--by N, or --per-day N"
        )

    tasks = filter_tasks(fetch_open_tasks(api_key), args)
    if not tasks:
        print("No matching open tasks to reschedule.")
        return 0

    pairs = _assign_new_dates(tasks, args)

    print("The following task(s) would be rescheduled:")
    print(f"{'ID':<10} {'OLD DUE':<12} {'NEW DUE':<12} NAME")
    print("-" * 72)
    for t, new_due in pairs:
        old = _due_date(t)
        old_str = old.isoformat() if old else "(none)"
        name = t.get("name") or t.get("type") or "(unnamed task)"
        print(f"{str(t.get('id','?')):<10} {old_str:<12} {new_due.isoformat():<12} {name}")
    print(f"\n{len(pairs)} task(s).")

    if not args.confirm:
        print("\nDRY RUN — nothing was changed. Re-run with --confirm to apply.")
        return 0

    print("\nRescheduling tasks ...")
    done = 0
    for t, new_due in pairs:
        tid = t.get("id")
        _request("PUT", f"/tasks/{tid}", api_key, body={"dueDate": new_due.isoformat()})
        print(f"  moved task {tid} -> {new_due.isoformat()}")
        done += 1
    print(f"\nDone. Rescheduled {done} task(s).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Follow Up Boss tasks helper")
    sub = p.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List open tasks (no changes)")
    p_list.add_argument("--today", action="store_true", help="Only tasks due today")
    p_list.add_argument("--due", metavar="YYYY-MM-DD", help="Only tasks due on this date")
    p_list.add_argument("--overdue", action="store_true", help="Only overdue tasks")
    p_list.add_argument("--id", action="append", help="Filter to specific task ID(s)")

    p_done = sub.add_parser("complete", help="Complete tasks (dry run unless --confirm)")
    p_done.add_argument("--today", action="store_true", help="Target tasks due today")
    p_done.add_argument("--due", metavar="YYYY-MM-DD", help="Target tasks due on this date")
    p_done.add_argument("--overdue", action="store_true", help="Target overdue tasks")
    p_done.add_argument("--id", action="append", help="Target specific task ID(s)")
    p_done.add_argument("--all", action="store_true", help="Target ALL open tasks")
    p_done.add_argument("--confirm", action="store_true", help="Actually apply changes")

    p_re = sub.add_parser("reschedule", help="Move task due dates (dry run unless --confirm)")
    p_re.add_argument("--today", action="store_true", help="Target tasks due today")
    p_re.add_argument("--due", metavar="YYYY-MM-DD", help="Target tasks due on this date")
    p_re.add_argument("--overdue", action="store_true", help="Target overdue tasks")
    p_re.add_argument("--id", action="append", help="Target specific task ID(s)")
    p_re.add_argument("--all", action="store_true", help="Target ALL open tasks")
    p_re.add_argument("--to", metavar="YYYY-MM-DD", help="Move all matched tasks to this date")
    p_re.add_argument("--spread", nargs="+", metavar="YYYY-MM-DD",
                      help="Distribute matched tasks evenly across these dates")
    p_re.add_argument("--by", type=int, metavar="N", help="Shift each task's due date by N days")
    p_re.add_argument("--per-day", type=int, metavar="N", dest="per_day",
                      help="Put N tasks per day across consecutive days (auto-computes dates)")
    p_re.add_argument("--start", metavar="YYYY-MM-DD",
                      help="Start date for --per-day (default: tomorrow)")
    p_re.add_argument("--weekdays", action="store_true",
                      help="With --per-day, skip Saturdays and Sundays")
    p_re.add_argument("--confirm", action="store_true", help="Actually apply changes")
    return p


def main(argv: list[str]) -> int:
    # Windows consoles default to cp1252, which can't print emoji in task
    # names; force UTF-8 output so listing never crashes on those characters.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    args = build_parser().parse_args(argv)
    api_key = get_api_key()
    if args.command == "list":
        return cmd_list(api_key, args)
    if args.command == "complete":
        return cmd_complete(api_key, args)
    if args.command == "reschedule":
        return cmd_reschedule(api_key, args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
