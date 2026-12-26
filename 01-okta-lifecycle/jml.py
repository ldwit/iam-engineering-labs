#!/usr/bin/env python3
"""Make Okta match the HR file: joiners, movers and leavers.

  python3 01-okta-lifecycle/jml.py check          can we reach Okta, and as whom?
  python3 01-okta-lifecycle/jml.py setup-groups   create the groups (once)
  python3 01-okta-lifecycle/jml.py sync           compare HR with Okta and fix the differences
  python3 01-okta-lifecycle/jml.py status         list the lab's accounts in Okta
  python3 01-okta-lifecycle/jml.py cleanup        delete everything this lab created

Nothing changes unless DRY_RUN=false. Settings come from .env in the repo
folder; a setting typed in front of the command wins over .env.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parent / "data" / "generate_hr.py").exists():  # in the repo; in Lambda it sits next to this file
    sys.path.insert(0, str(HERE.parent / "data"))

import generate_hr
from lifecycle import (
    BASE_GROUP,
    SafetyStop,
    apply_plan,
    check_safety,
    dept_group,
    make_plan,
    read_okta,
)
from okta_client import OktaClient, OktaError

DEFAULT_HR = HERE / "sample" / "day0.csv"
DEFAULT_LOG = HERE / "logs" / "audit.jsonl"
LAB_GROUPS = [BASE_GROUP] + [dept_group(d) for d in (generate_hr.EXECUTIVE_DEPT, *generate_hr.DEPARTMENTS)]


def load_env(path: Path) -> None:
    """Read KEY=value lines from .env without overriding what is already set."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, equals, value = line.strip().partition("=")
        if equals and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def is_dry_run() -> bool:
    """Only the exact word 'false' turns dry-run off, so a typo is harmless."""
    return os.environ.get("DRY_RUN", "true").strip().lower() != "false"


def setting(name: str, default: int) -> int:
    value = int(os.environ.get(name) or default)
    if value < 0:
        raise ValueError(f"{name} can't be negative")
    return value


def lab_mailbox() -> str:
    value = os.environ.get("OKTA_LAB_MAILBOX", "").strip()
    if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError(f"OKTA_LAB_MAILBOX must be one email address, got {value!r}")
    return value


def make_logger(write_line, run_id: str, org: str, dry_run: bool):
    """Return log(action, result, **extra), which writes one JSON line per action."""
    def log(action, result: str, **extra) -> None:
        write_line(json.dumps({
            "time": datetime.now(UTC).isoformat(timespec="seconds"),
            "run_id": run_id,
            "org": org,
            "dry_run": dry_run,
            "action": action.kind,
            "employee_id": action.employee_id,
            "login": action.login,
            "detail": action.detail,
            "result": result,
            **extra,
        }))
    return log


def lab_groups(client: OktaClient) -> dict[str, str]:
    found = client.groups()
    missing = [g for g in LAB_GROUPS if g not in found]
    if missing:
        raise SafetyStop(f"Okta is missing the groups {', '.join(missing)}. Run 'setup-groups' first.")
    return {g: found[g] for g in LAB_GROUPS}


def sync(client: OktaClient, hr_path: Path, today: date, write_line, show=print) -> int:
    """One full run. Returns the number of people whose changes failed."""
    rows = generate_hr.read_csv(hr_path)
    problems = generate_hr.validate(rows)
    if not rows or problems:
        raise SafetyStop("The HR file has problems: " + "; ".join(problems or ["it is empty"]))

    unknown = {r["department"] for r in rows if r["status"] != "terminated" and dept_group(r["department"]) not in LAB_GROUPS}
    if unknown:
        raise SafetyStop(f"The HR file has departments with no Okta group: {', '.join(map(repr, sorted(unknown)))}")

    dry_run = is_dry_run()
    groups = lab_groups(client)
    users = read_okta(client, groups)
    plan = make_plan(rows, users, today, setting("GRACE_DAYS", 7), lab_mailbox())

    show(f"{'DRY RUN, nothing will change' if dry_run else 'LIVE RUN'} | {client.base} | {today} | {hr_path.name}")
    for action in plan:
        show(f"  {action.kind:<10} {action.employee_id}  {action.login:<34} {action.detail}")
    if not plan:
        show("  Nothing to do: Okta already matches HR.")
    check_safety(plan, users, setting("MAX_REMOVALS", 3), setting("MAX_ACCOUNTS", 8))

    run_id = uuid.uuid4().hex[:8]
    log = make_logger(write_line, run_id, client.base, dry_run)
    if dry_run:
        for action in plan:
            log(action, "planned")
        return 0

    failed = []

    def log_and_show(action, result, **extra):
        log(action, result, **extra)
        if result == "failed":
            failed.append(action)
            show(f"  FAILED {action.employee_id} {action.login}: {extra['error']}")

    apply_plan(client, plan, groups, users, log_and_show)
    changes = sum(a.kind != "review" for a in plan)
    show(f"Run {run_id}: {changes - len(failed)} done, {len(failed)} failed, {len(plan) - changes} need review")
    return len(failed)


def setup_groups(client: OktaClient) -> None:
    existing = client.groups()
    for name in LAB_GROUPS:
        if name in existing:
            print(f"  exists   {name}")
        elif is_dry_run():
            print(f"  would create {name}")
        else:
            client.create_group(name, "IAM lab Project 1. Membership is managed by jml.py")
            print(f"  created  {name}")


def status(client: OktaClient) -> None:
    users = read_okta(client, lab_groups(client))
    for u in sorted(users, key=lambda u: u["profile"].get("employeeNumber") or ""):
        p = u["profile"]
        print(f"  {p.get('employeeNumber') or '-':<6} {p['login']:<34} {u['status']:<14} "
              f"{', '.join(sorted(u['dept_groups'])) or '(no department group)'}")
    print(f"{len(users)} account(s) in {BASE_GROUP}")


def cleanup(client: OktaClient) -> None:
    """Delete the lab's fake people and groups, and nothing else."""
    dry_run, verb = is_dry_run(), "would delete" if is_dry_run() else "deleted"
    existing = client.groups()
    for user in client.members(existing[BASE_GROUP]) if BASE_GROUP in existing else []:
        login = user["profile"]["login"]
        if not login.endswith("@" + generate_hr.EMAIL_DOMAIN):
            raise SafetyStop(f"{login} is in {BASE_GROUP} but isn't a fake lab user. Remove them from the group first.")
    for user in client.members(existing[BASE_GROUP]) if BASE_GROUP in existing else []:
        if not dry_run:
            if user["status"] != "DEPROVISIONED":
                client.deactivate(user["id"])
            client.delete_user(user["id"])  # Okta only deletes accounts that are already deactivated
        print(f"  {verb} {user['profile']['login']}")
    for name in reversed(LAB_GROUPS):
        if name in existing:
            if not dry_run:
                client.delete_group(existing[name])
            print(f"  {verb} group {name}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make Okta match the HR file. Dry run unless DRY_RUN=false.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="test the connection and token")
    sub.add_parser("setup-groups", help="create the lab's groups")
    sub.add_parser("status", help="list the lab's accounts")
    sub.add_parser("cleanup", help="delete the lab's accounts and groups")
    run = sub.add_parser("sync", help="compare HR with Okta and fix the differences")
    run.add_argument("--hr", type=Path, default=DEFAULT_HR, help="HR file (default: sample/day0.csv)")
    run.add_argument("--as-of", type=date.fromisoformat, default=datetime.now().astimezone().date(), help="pretend today is YYYY-MM-DD")
    run.add_argument("--log", type=Path, default=DEFAULT_LOG, help="audit log (default: logs/audit.jsonl)")
    args = parser.parse_args(argv)

    load_env(HERE.parent / ".env")
    try:
        client = OktaClient(os.environ.get("OKTA_ORG_URL", ""), os.environ.get("OKTA_API_TOKEN", ""))
        if args.command == "check":
            print(f"Connected to {client.base} as {client.me()['profile']['login']}")
            print(f"Dry run is {'ON: nothing will change' if is_dry_run() else 'OFF: changes are real'}")
        elif args.command == "setup-groups":
            setup_groups(client)
        elif args.command == "status":
            status(client)
        elif args.command == "cleanup":
            cleanup(client)
        else:
            args.log.parent.mkdir(parents=True, exist_ok=True)
            with args.log.open("a", encoding="utf-8") as log_file:
                failures = sync(client, args.hr, args.as_of, lambda line: print(line, file=log_file, flush=True))
            return 1 if failures else 0
    except SafetyStop as exc:
        print(f"SAFETY STOP, nothing was changed: {exc}", file=sys.stderr)
        return 2
    except (OktaError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
