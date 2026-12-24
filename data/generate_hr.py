#!/usr/bin/env python3
"""Generate fake HR data for the IAM labs, and simulate HR changes.

Everything this script produces is FAKE. Names are combined at random from
short lists, and every email uses the reserved ``.example`` domain, which
can never belong to a real mailbox.

Two commands:

  generate   Create a new HR file of fake employees.
             python3 data/generate_hr.py generate --count 75

  simulate   Change an existing HR file the way real HR data changes:
             new hires (joiners), department changes (movers) and
             departures (leavers). Project 1 then makes Okta match it.
             python3 data/generate_hr.py simulate --joiners 3 --movers 2 --leavers 2

Only the Python standard library is used, so there is nothing to install.
Run ``python3 data/generate_hr.py --help`` for every option.
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

FIELDS = [
    "employee_id",
    "first_name",
    "last_name",
    "email",
    "department",
    "title",
    "manager_id",
    "status",
    "start_date",
    "end_date",
]

STATUSES = ("active", "leave_of_absence", "terminated")
EMAIL_DOMAIN = "iamlab.example"
DEFAULT_OUT = Path(__file__).resolve().parent / "sample" / "hr.csv"

# Department -> (title of the department head, titles of staff).
# The department name becomes an Okta group in Project 1 (e.g. dept-engineering).
DEPARTMENTS: dict[str, tuple[str, list[str]]] = {
    "Engineering": (
        "VP of Engineering",
        ["Software Engineer", "Senior Software Engineer", "Site Reliability Engineer", "Data Engineer"],
    ),
    "Security": (
        "Director of Security",
        ["Security Engineer", "IAM Analyst", "Security Analyst"],
    ),
    "IT": (
        "Director of IT",
        ["IT Support Specialist", "Systems Administrator", "IT Analyst"],
    ),
    "Finance": (
        "VP of Finance",
        ["Accountant", "Financial Analyst", "Payroll Specialist"],
    ),
    "Sales": (
        "VP of Sales",
        ["Account Executive", "Sales Development Rep", "Sales Engineer"],
    ),
    "Marketing": (
        "Director of Marketing",
        ["Marketing Manager", "Content Strategist", "Growth Analyst"],
    ),
    "People": (
        "Director of People",
        ["HR Generalist", "Recruiter", "People Operations Specialist"],
    ),
    "Customer Success": (
        "Director of Customer Success",
        ["Customer Success Manager", "Support Specialist"],
    ),
    "Legal": (
        "General Counsel",
        ["Paralegal", "Compliance Analyst"],
    ),
}
EXECUTIVE_DEPT = "Executive"
CEO_TITLE = "Chief Executive Officer"

FIRST_NAMES = [
    "Avery", "Blake", "Camila", "Dante", "Elena", "Farah", "Gabriel", "Hana",
    "Isaac", "Jada", "Kai", "Leila", "Mateo", "Nadia", "Omar", "Priya",
    "Quinn", "Rafael", "Sofia", "Tariq", "Uma", "Victor", "Wren", "Ximena",
    "Yusuf", "Zara", "Aiden", "Bianca", "Caleb", "Daria", "Emeka", "Fiona",
    "Grace", "Hector", "Imani", "Jonah", "Keiko", "Luis", "Maya", "Noah",
    "Olivia", "Pedro", "Rosa", "Samir", "Tessa", "Valentina", "Wei", "Yara",
]
LAST_NAMES = [
    "Adams", "Bose", "Castillo", "Dubois", "Eriksen", "Fofana", "Garcia",
    "Haddad", "Ibrahim", "Jensen", "Kim", "Lopez", "Mbeki", "Nguyen",
    "Okafor", "Patel", "Quintero", "Rossi", "Silva", "Tanaka", "Usman",
    "Vargas", "Walsh", "Xu", "Yamamoto", "Zielinski", "Brennan", "Chen",
    "Diaz", "Edwards", "Fischer", "Gupta", "Hughes", "Ivanova", "Johnson",
    "Khan", "Larsen", "Moreno", "Novak", "Ortiz", "Park", "Reyes",
]


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def employee_id(number: int) -> str:
    return f"E{number:04d}"


def next_id_number(rows: list[dict]) -> int:
    return max(int(r["employee_id"][1:]) for r in rows) + 1 if rows else 1000


def make_person(rng: random.Random, used_emails: set[str]) -> tuple[str, str, str]:
    """Return (first, last, email) with an email that isn't already used."""
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)
    base = f"{first}.{last}".lower()
    email = f"{base}@{EMAIL_DOMAIN}"
    n = 2
    while email in used_emails:
        email = f"{base}{n}@{EMAIL_DOMAIN}"
        n += 1
    used_emails.add(email)
    return first, last, email


def random_start(rng: random.Random, as_of: date, min_days: int, max_days: int) -> date:
    return as_of - timedelta(days=rng.randint(min_days, max_days))


def dept_head_id(rows: list[dict], department: str) -> str:
    for r in rows:
        if r["department"] == department and r["title"] == DEPARTMENTS[department][0]:
            return r["employee_id"]
    raise ValueError(f"No head found for department {department!r}")


def is_manager(rows: list[dict], emp_id: str) -> bool:
    return any(r["manager_id"] == emp_id and r["status"] != "terminated" for r in rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = set(FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(sorted(missing))}")
        return [dict(r) for r in reader]


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: r["employee_id"]))


# --------------------------------------------------------------------------
# generate
# --------------------------------------------------------------------------

def generate(count: int, seed: int, as_of: date) -> list[dict]:
    """Build `count` fake employees: a CEO, one head per department, then staff."""
    minimum = 1 + len(DEPARTMENTS)
    if count < minimum:
        raise ValueError(f"--count must be at least {minimum} (a CEO plus one head per department)")

    rng = random.Random(seed)
    used_emails: set[str] = set()
    rows: list[dict] = []
    number = 1000

    def add(department: str, title: str, manager_id: str, start: date) -> dict:
        nonlocal number
        first, last, email = make_person(rng, used_emails)
        row = {
            "employee_id": employee_id(number),
            "first_name": first,
            "last_name": last,
            "email": email,
            "department": department,
            "title": title,
            "manager_id": manager_id,
            "status": "active",
            "start_date": start.isoformat(),
            "end_date": "",
        }
        number += 1
        rows.append(row)
        return row

    ceo = add(EXECUTIVE_DEPT, CEO_TITLE, "", random_start(rng, as_of, 2500, 3600))
    heads = {
        dept: add(dept, head_title, ceo["employee_id"], random_start(rng, as_of, 900, 2400))
        for dept, (head_title, _) in DEPARTMENTS.items()
    }

    # Weight staff toward the bigger departments, like a real company.
    weights = {"Engineering": 5, "Sales": 3, "Customer Success": 2}
    depts = list(DEPARTMENTS)
    dept_weights = [weights.get(d, 1) for d in depts]
    while len(rows) < count:
        dept = rng.choices(depts, weights=dept_weights)[0]
        title = rng.choice(DEPARTMENTS[dept][1])
        add(dept, title, heads[dept]["employee_id"], random_start(rng, as_of, 30, 1800))

    # Some staff are on leave or already gone. Heads and the CEO stay active,
    # so every manager_id points at an active person.
    staff = rows[minimum:]
    for row in staff:
        roll = rng.random()
        if roll < 0.08:
            row["status"] = "terminated"
            start = date.fromisoformat(row["start_date"])
            days_employed = max((as_of - start).days - 1, 1)
            row["end_date"] = (start + timedelta(days=rng.randint(1, days_employed))).isoformat()
        elif roll < 0.12:
            row["status"] = "leave_of_absence"
    return rows


# --------------------------------------------------------------------------
# simulate
# --------------------------------------------------------------------------

def simulate(
    rows: list[dict], joiners: int, movers: int, leavers: int, seed: int, as_of: date
) -> tuple[list[dict], list[dict]]:
    """Apply joiner/mover/leaver changes. Returns (new_rows, change_log)."""
    rng = random.Random(seed)
    rows = [dict(r) for r in rows]
    used_emails = {r["email"] for r in rows}
    changes: list[dict] = []
    head_titles = {head for head, _ in DEPARTMENTS.values()} | {CEO_TITLE}

    def is_staff(r: dict) -> bool:
        return r["status"] == "active" and r["title"] not in head_titles and r["department"] in DEPARTMENTS

    # Leavers first, so a leaver can't also be picked as a mover.
    leaver_pool = [r for r in rows if is_staff(r) and not is_manager(rows, r["employee_id"])]
    if leavers > len(leaver_pool):
        raise ValueError(f"Asked for {leavers} leavers but only {len(leaver_pool)} active staff can leave")
    for r in rng.sample(leaver_pool, leavers):
        r["status"] = "terminated"
        r["end_date"] = as_of.isoformat()
        changes.append({"change": "leaver", "employee_id": r["employee_id"], "detail": f"{r['email']} terminated"})

    mover_pool = [r for r in rows if is_staff(r)]
    if movers > len(mover_pool):
        raise ValueError(f"Asked for {movers} movers but only {len(mover_pool)} active staff can move")
    for r in rng.sample(mover_pool, movers):
        old_dept, old_title = r["department"], r["title"]
        new_dept = rng.choice([d for d in DEPARTMENTS if d != old_dept])
        r["department"] = new_dept
        r["title"] = rng.choice(DEPARTMENTS[new_dept][1])
        r["manager_id"] = dept_head_id(rows, new_dept)
        changes.append({
            "change": "mover",
            "employee_id": r["employee_id"],
            "detail": f"{old_dept} / {old_title} -> {new_dept} / {r['title']}",
        })

    number = next_id_number(rows)
    for _ in range(joiners):
        dept = rng.choice(list(DEPARTMENTS))
        first, last, email = make_person(rng, used_emails)
        row = {
            "employee_id": employee_id(number),
            "first_name": first,
            "last_name": last,
            "email": email,
            "department": dept,
            "title": rng.choice(DEPARTMENTS[dept][1]),
            "manager_id": dept_head_id(rows, dept),
            "status": "active",
            "start_date": as_of.isoformat(),
            "end_date": "",
        }
        number += 1
        rows.append(row)
        changes.append({"change": "joiner", "employee_id": row["employee_id"], "detail": f"{email} in {dept}"})

    return rows, changes


# --------------------------------------------------------------------------
# validate
# --------------------------------------------------------------------------

def validate(rows: list[dict]) -> list[str]:
    """Return a list of problems (empty means the file is consistent)."""
    problems = []
    ids = [r["employee_id"] for r in rows]
    emails = [r["email"] for r in rows]
    if len(ids) != len(set(ids)):
        problems.append("duplicate employee_id values")
    if len(emails) != len(set(emails)):
        problems.append("duplicate email values")
    by_id = {r["employee_id"]: r for r in rows}
    for r in rows:
        if r["status"] not in STATUSES:
            problems.append(f"{r['employee_id']}: unknown status {r['status']!r}")
        if r["status"] == "terminated" and not r["end_date"]:
            problems.append(f"{r['employee_id']}: terminated without an end_date")
        if r["status"] != "terminated" and r["end_date"]:
            problems.append(f"{r['employee_id']}: has an end_date but is not terminated")
        if r["manager_id"]:
            mgr = by_id.get(r["manager_id"])
            if mgr is None:
                problems.append(f"{r['employee_id']}: manager {r['manager_id']} does not exist")
            elif mgr["status"] == "terminated" and r["status"] != "terminated":
                problems.append(f"{r['employee_id']}: manager {r['manager_id']} is terminated")
    return problems


def summarize(rows: list[dict]) -> str:
    counts = {s: sum(r["status"] == s for r in rows) for s in STATUSES}
    return f"{len(rows)} employees ({', '.join(f'{v} {k}' for k, v in counts.items())})"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate and change fake HR data for the IAM labs.")
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--seed", type=int, default=None,
                        help="random seed; the same seed gives the same output "
                             "(default: 42 for generate, random for simulate)")
    common.add_argument("--as-of", type=date.fromisoformat, default=datetime.now().astimezone().date(),
                        help="the 'today' date to use, YYYY-MM-DD (default: today)")

    gen = sub.add_parser("generate", parents=[common], help="create a new HR file")
    gen.add_argument("--count", type=int, default=75, help="number of employees, 50 to 100 suggested (default 75)")
    gen.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"output CSV (default {DEFAULT_OUT})")
    gen.add_argument("--force", action="store_true", help="overwrite the output file if it exists")

    sim = sub.add_parser("simulate", parents=[common], help="apply joiner/mover/leaver changes to an HR file")
    sim.add_argument("--in", dest="infile", type=Path, default=DEFAULT_OUT, help=f"input CSV (default {DEFAULT_OUT})")
    sim.add_argument("--out", type=Path, help="output CSV (default: overwrite the input file)")
    sim.add_argument("--joiners", type=int, default=3)
    sim.add_argument("--movers", type=int, default=2)
    sim.add_argument("--leavers", type=int, default=2)

    sub.add_parser("validate", help="check an HR file for problems").add_argument(
        "--in", dest="infile", type=Path, default=DEFAULT_OUT, help=f"input CSV (default {DEFAULT_OUT})")

    args = parser.parse_args(argv)
    if getattr(args, "seed", 0) is None:
        # generate: the same file every time. simulate: different changes each run.
        args.seed = 42 if args.command == "generate" else random.SystemRandom().randrange(1_000_000)
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        if args.command == "generate":
            if args.out.exists() and not args.force:
                print(f"{args.out} already exists. Use --force to overwrite it, "
                      "or 'simulate' to change it.", file=sys.stderr)
                return 1
            rows = generate(args.count, args.seed, args.as_of)
            write_csv(args.out, rows)
            print(f"Wrote {summarize(rows)} to {args.out}")

        elif args.command == "simulate":
            rows = read_csv(args.infile)
            rows, changes = simulate(rows, args.joiners, args.movers, args.leavers, args.seed, args.as_of)
            out = args.out or args.infile
            write_csv(out, rows)
            for c in changes:
                print(f"{c['change']:<7} {c['employee_id']}  {c['detail']}")
            print(f"Wrote {summarize(rows)} to {out}")

        elif args.command == "validate":
            rows = read_csv(args.infile)
            problems = validate(rows)
            for p in problems:
                print(f"PROBLEM: {p}")
            print(f"{summarize(rows)}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
            return 1 if problems else 0
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
