#!/usr/bin/env python3
"""Does everyone's AWS access match what HR says it should be?

  python3 02-okta-aws-sso-scim/check_access.py --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01

HR is the source of truth, Okta carries the change, and AWS is where it has to
arrive. This script skips Okta and compares the two ends, so it notices when
something got stuck on the way. It only reads: it never changes anything.

Exit code: 0 = AWS matches HR, 1 = something is wrong, 2 = the check couldn't run.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "01-okta-lifecycle"), str(HERE.parent / "data")]

import generate_hr
from jml import load_env

ACCESS_MAP = HERE / "sample" / "access-map.json"


class CheckError(Exception):
    """The check couldn't run, so it says nothing about anyone's access."""


def aws(region: str, *args: str) -> dict:
    """Run one read-only AWS CLI command and return its answer."""
    command = ["aws", *args, "--region", region, "--output", "json"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise CheckError("The AWS CLI isn't installed (lab setup 3.4).") from None
    if result.returncode:
        raise CheckError(f"'aws {' '.join(args[:2])}' failed: {result.stderr.strip()}")
    return json.loads(result.stdout or "{}")


def read_aws(call) -> dict[str, dict]:
    """Everyone in IAM Identity Center, as {username: {status, groups, access}}.

    `access` holds the permission sets the person has in this AWS account,
    whether through a group or given to them directly.
    """
    instances = call("sso-admin", "list-instances")["Instances"]
    if not instances:
        raise CheckError("There is no IAM Identity Center in this Region. Find yours with "
                         "'grep sso_region ~/.aws/config' and add --region.")
    store = ("--identity-store-id", instances[0]["IdentityStoreId"])
    instance = ("--instance-arn", instances[0]["InstanceArn"])
    account = ("--account-id", call("sts", "get-caller-identity")["Account"])

    people = {u["UserId"]: {"username": u["UserName"].lower(), "status": u.get("UserStatus") or "ENABLED",
                            "groups": set(), "access": set()}
              for u in call("identitystore", "list-users", *store)["Users"]}
    members = {}
    for group in call("identitystore", "list-groups", *store)["Groups"]:
        found = call("identitystore", "list-group-memberships", *store, "--group-id", group["GroupId"])
        members[group["GroupId"]] = {m["MemberId"]["UserId"] for m in found["GroupMemberships"]} & people.keys()
        for user_id in members[group["GroupId"]]:
            people[user_id]["groups"].add(group["DisplayName"])

    for arn in call("sso-admin", "list-permission-sets-provisioned-to-account", *instance, *account).get("PermissionSets", []):
        which = ("--permission-set-arn", arn)
        name = call("sso-admin", "describe-permission-set", *instance, *which)["PermissionSet"]["Name"]
        for grant in call("sso-admin", "list-account-assignments", *instance, *account, *which)["AccountAssignments"]:
            who = grant["PrincipalId"]
            for user_id in members.get(who, set()) if grant["PrincipalType"] == "GROUP" else {who} & people.keys():
                people[user_id]["access"].add(name)
    return {p.pop("username"): p for p in people.values()}


def compare(hr_rows: list[dict], people: dict[str, dict], access_map: dict, today: date, grace_days: int) -> list[tuple]:
    """Return (result, username, what AWS says, why) for each person. Changes nothing."""
    people = dict(people)
    nobody = {"status": "not in AWS", "groups": set(), "access": set()}
    results = []
    for row in hr_rows:
        username = row["email"].lower()
        actual = people.pop(username, nobody)
        gone = row["status"] == "terminated" and date.fromisoformat(row["end_date"]) <= today
        started = date.fromisoformat(row["start_date"]) <= today
        group = access_map["department_to_group"].get(row["department"]) if started and not gone else None
        expected_groups = {group} if group else set()
        expected_access = {access_map["group_to_permission_set"][group]} if group else set()

        problems = [f"extra {name}" for name in sorted((actual["groups"] - expected_groups)
                                                       | (actual["access"] - expected_access))]
        problems += [f"missing {name}" for name in sorted((expected_groups - actual["groups"])
                                                          | (expected_access - actual["access"]))]
        closed_on = date.fromisoformat(row["end_date"]) + timedelta(days=grace_days) if gone else None
        if closed_on and today >= closed_on and actual["status"] == "ENABLED":
            problems.append(f"user should be disabled since {closed_on}")
        if group and actual["status"] == "DISABLED":
            problems.append("user is disabled")
        why = "; ".join(problems) or ("has left" if gone else row["department"])
        results.append(("PROBLEM" if problems else "ok", username, actual, why))

    # Accounts HR has never heard of. Yours is expected; anything else needs an owner.
    for username, actual in sorted(people.items()):
        results.append(("review", username, actual, "not in the HR file"))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare AWS access with the HR file. Read-only.")
    parser.add_argument("--hr", type=Path, required=True, help="HR file to compare with")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now().astimezone().date(),
                        help="pretend today is YYYY-MM-DD")
    parser.add_argument("--region", help="your IAM Identity Center Region (default: AWS_REGION)")
    args = parser.parse_args(argv)

    load_env(HERE.parent / ".env")
    region = args.region or os.environ.get("AWS_REGION") or "us-east-1"
    try:
        rows = generate_hr.read_csv(args.hr)
        bad = generate_hr.validate(rows)
        if not rows or bad:
            raise CheckError("The HR file has problems: " + "; ".join(bad or ["it is empty"]))
        people = read_aws(lambda *command: aws(region, *command))
        results = compare(rows, people, json.loads(ACCESS_MAP.read_text(encoding="utf-8")), args.as_of,
                          int(os.environ.get("GRACE_DAYS") or 7))
    except (CheckError, OSError, ValueError) as exc:
        print(f"Couldn't check: {exc}", file=sys.stderr)
        return 2

    print(f"AWS access in {region} compared with {args.hr.name} on {args.as_of}")
    for result, username, actual, why in results:
        access = ", ".join(sorted(actual["access"])) or "no access"
        print(f"  {result:<8} {username:<30} {actual['status']:<11} {access:<20} {why}")
    problems = sum(r[0] == "PROBLEM" for r in results)
    print(f"{problems} problem(s), {sum(r[0] == 'review' for r in results)} to review")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
