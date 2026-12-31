"""The joiner/mover/leaver rules.

`make_plan` compares HR with Okta and returns a list of actions. It never
changes anything, so it is easy to read, test and dry-run.
`apply_plan` carries the actions out, one person at a time.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import date, timedelta

BASE_GROUP = "iam-lab-managed"  # only people in this group are ever touched
DEPT_PREFIX = "dept-"

# HR column -> Okta profile attribute (all part of Okta's default user profile)
PROFILE_MAP = {
    "first_name": "firstName",
    "last_name": "lastName",
    "department": "department",
    "title": "title",
    "manager_id": "managerId",
}


class SafetyStop(Exception):
    """The plan looks wrong, so nothing was changed."""


@dataclass
class Action:
    kind: str  # joiner, mover, update, leaver, deactivate or review
    employee_id: str
    login: str
    detail: str
    steps: list[tuple] = field(default_factory=list)  # (operation, argument)


def dept_group(department: str) -> str:
    """'Customer Success' -> 'dept-customer-success'"""
    return DEPT_PREFIX + re.sub(r"[^a-z0-9]+", "-", department.lower()).strip("-")


def contact_email(row: dict, lab_mailbox: str) -> str:
    """The address Okta stores as the person's email. Their login stays the fake one.

    A free Okta org only accepts emails at its creator's own domain. Real domains
    have real people, so every address is a "+" alias of one mailbox you own:
    me@company.com -> me+e1010@company.com
    """
    if not lab_mailbox:
        return row["email"]
    name, _, domain = lab_mailbox.partition("@")
    return f"{name}+{row['employee_id'].lower()}@{domain}"


def hr_profile(row: dict) -> dict:
    """What HR says the Okta profile should be. An empty value means "clear it"."""
    profile = {okta: row[hr] or None for hr, okta in PROFILE_MAP.items()}
    # AWS refuses to create anyone who has no display name (Project 2)
    return profile | {"displayName": f"{row['first_name']} {row['last_name']}"}


def okta_profile(row: dict, lab_mailbox: str) -> dict:
    profile = {name: value for name, value in hr_profile(row).items() if value}
    return profile | {"login": row["email"], "email": contact_email(row, lab_mailbox),
                      "employeeNumber": row["employee_id"]}


def read_okta(client, groups: dict[str, str]) -> list[dict]:
    """Everyone in the base group, each with the department groups they are in."""
    users = {u["id"]: u | {"dept_groups": set()} for u in client.members(groups[BASE_GROUP])}
    for name, group_id in groups.items():
        if name.startswith(DEPT_PREFIX):
            for member in client.members(group_id):
                if member["id"] in users:
                    users[member["id"]]["dept_groups"].add(name)
    return list(users.values())


def make_plan(hr_rows: list[dict], okta_users: list[dict], today: date, grace_days: int,
              lab_mailbox: str = "") -> list[Action]:
    by_number: dict[str, list[dict]] = {}
    for user in okta_users:
        by_number.setdefault(user["profile"].get("employeeNumber") or "", []).append(user)

    plan = []
    for row in hr_rows:
        matches = by_number.pop(row["employee_id"], [])
        if len(matches) > 1:
            plan.append(Action("review", row["employee_id"], row["email"], "two Okta accounts share this employee ID"))
            continue
        user = matches[0] if matches else None
        gone = row["status"] == "terminated" and date.fromisoformat(row["end_date"]) <= today
        action = _leaver(row, user, today, grace_days) if gone else _worker(row, user, today, lab_mailbox)
        if action:
            plan.append(action)

    # Whoever is left is in Okta but not in HR. That may be a leaver, or it may be
    # a broken HR export, so a person has to decide.
    for number, users in by_number.items():
        for user in users:
            if user["status"] != "DEPROVISIONED":
                plan.append(Action("review", number or "-", user["profile"]["login"], "in Okta but not in the HR file"))
    return plan


def _worker(row: dict, user: dict | None, today: date, lab_mailbox: str) -> Action | None:
    """Someone who works here: create them, or bring them up to date."""
    emp, login, group = row["employee_id"], row["email"], dept_group(row["department"])
    if user is None:
        if date.fromisoformat(row["start_date"]) > today:
            return None  # hired, but not started yet
        return Action("joiner", emp, login, f"create account, add to {BASE_GROUP} and {group}",
                      [("create", {"profile": okta_profile(row, lab_mailbox), "groups": [BASE_GROUP, group]})])
    if user["status"] in ("SUSPENDED", "DEPROVISIONED"):
        # Could be a rehire, or Security may have blocked them. Never undo that automatically.
        return Action("review", emp, login, f"active in HR but {user['status']} in Okta")
    if user["profile"]["login"].lower() != login.lower():
        return Action("review", emp, login, f"HR email changed; Okta login is still {user['profile']['login']}")

    old_groups = user["dept_groups"]
    # A cleared manager is sent as null, which empties the attribute in Okta.
    changes = {name: value for name, value in hr_profile(row).items()
               if value != (user["profile"].get(name) or None)}
    # Remove old access first: if a later step fails, the person has too little
    # access (they will tell you) instead of too much (nobody will).
    steps = [("remove_group", g) for g in sorted(old_groups - {group})]
    if group not in old_groups:
        steps.append(("add_group", group))
    details = [f"{op.replace('_', ' ')} {name}" for op, name in steps]
    if changes:
        steps.append(("update_profile", changes))
        details.append("update " + ", ".join(sorted(changes)))
    if not steps:
        return None
    return Action("mover" if len(details) > bool(changes) else "update", emp, login, "; ".join(details), steps)


def _leaver(row: dict, user: dict | None, today: date, grace_days: int) -> Action | None:
    """Someone who has left: block them now, deactivate after the grace period."""
    if user is None or user["status"] == "DEPROVISIONED":
        return None
    emp, login = row["employee_id"], row["email"]
    remove = [("remove_group", g) for g in sorted(user["dept_groups"])]
    deactivate_on = date.fromisoformat(row["end_date"]) + timedelta(days=grace_days)
    if user["status"] == "SUSPENDED":
        if today >= deactivate_on:
            return Action("deactivate", emp, login, f"grace period ended {deactivate_on}",
                          [*remove, ("deactivate", None)])
        # Normally nothing to do. This finishes the job if an earlier run stopped half way.
        return Action("leaver", emp, login, "finish removing groups", [("clear_sessions", None), *remove]) \
            if remove else None
    if user["status"] == "ACTIVE":
        return Action("leaver", emp, login,
                      f"suspend, clear sessions, remove {len(remove)} department group(s); deactivate on {deactivate_on}",
                      [("suspend", None), ("clear_sessions", None), *remove])
    # Okta can only suspend ACTIVE users. Locked out, password expired and so on
    # can become active again, so close those accounts straight away.
    return Action("deactivate", emp, login, f"status is {user['status']}, which can't be suspended",
                  [("clear_sessions", None), *remove, ("deactivate", None)])


def check_safety(plan: list[Action], okta_users: list[dict], max_removals: int, max_accounts: int) -> None:
    """Stop before a bad HR file turns into a bad day."""
    removals = [a for a in plan if a.kind in ("leaver", "deactivate")]
    if len(removals) > max_removals:
        raise SafetyStop(f"{len(removals)} people would lose access but MAX_REMOVALS is {max_removals}. "
                         "Check the HR file. If it is right, raise MAX_REMOVALS for this one run.")
    accounts = sum(u["status"] != "DEPROVISIONED" for u in okta_users) + sum(a.kind == "joiner" for a in plan)
    if accounts > max_accounts:
        raise SafetyStop(f"This would make {accounts} lab accounts but MAX_ACCOUNTS is {max_accounts}. "
                         "The free Okta plan allows 10 active users, including your own admin accounts.")


def apply_plan(client, plan: list[Action], groups: dict[str, str], okta_users: list[dict], log) -> int:
    """Carry out the plan. One person's failure doesn't stop the others. Returns the failure count."""
    ids = {u["profile"].get("employeeNumber"): u["id"] for u in okta_users}
    failures = 0
    for action in plan:
        if action.kind == "review":
            log(action, "needs_review")
            continue
        done = []
        try:
            for operation, argument in action.steps:
                _run_step(client, ids.get(action.employee_id), operation, argument, groups)
                done.append(operation)
        except Exception as exc:  # noqa: BLE001 - record any failure and carry on with the next person
            failures += 1
            log(action, "failed", error=str(exc), steps_done=done)
        else:
            log(action, "done", steps_done=done)
    return failures


def _run_step(client, user_id: str | None, operation: str, argument, groups: dict[str, str]) -> None:
    if operation == "create":
        existing = client.find_user(argument["profile"]["login"])
        if existing:
            raise RuntimeError(f"an Okta account with this login already exists (status {existing['status']}) "
                               f"but is not in {BASE_GROUP}. Check who owns it")
        # Random, never shown or stored. In production the person would get an
        # activation email or sign in without a password instead.
        password = secrets.token_urlsafe(24) + "aA1!"
        client.create_user(argument["profile"], password, [groups[g] for g in argument["groups"]])
    elif operation == "add_group":
        client.add_to_group(groups[argument], user_id)
    elif operation == "remove_group":
        client.remove_from_group(groups[argument], user_id)
    elif operation == "update_profile":
        client.update_profile(user_id, argument)
    elif operation == "suspend":
        client.suspend(user_id)
    elif operation == "clear_sessions":
        client.clear_sessions(user_id)
    elif operation == "deactivate":
        client.deactivate(user_id)
    else:
        raise ValueError(f"unknown step {operation}")
