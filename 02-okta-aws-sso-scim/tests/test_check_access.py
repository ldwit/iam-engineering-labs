"""The rules in check_access.py, tested against made-up AWS answers."""

import json
import sys
from datetime import date
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT)]

import check_access
import generate_hr

MAP = json.loads((PROJECT / "sample" / "access-map.json").read_text())
DAY1 = PROJECT.parent / "01-okta-lifecycle" / "sample" / "day1.csv"
DAY2, DAY3 = PROJECT / "sample" / "day2.csv", PROJECT / "sample" / "day3.csv"
GRACE = "grace.kim@iamlab.example"
READ = {"status": "ENABLED", "groups": {"aws-readonly"}, "access": {"ReadOnlyAccess"}}
POWER = {"status": "ENABLED", "groups": {"aws-poweruser"}, "access": {"LabPowerUser"}}
NONE = {"status": "ENABLED", "groups": set(), "access": set()}


def grace(hr, today, actual):
    """The result and the reason for Grace, given what AWS says about them."""
    rows = generate_hr.read_csv(hr)
    results = check_access.compare(rows, {GRACE: actual} if actual else {}, MAP, date.fromisoformat(today), 7)
    return next((result, why) for result, username, _, why in results if username == GRACE)


@pytest.mark.parametrize("path", [DAY2, DAY3])
def test_sample_files_are_valid_hr_files(path):
    assert generate_hr.validate(generate_hr.read_csv(path)) == []


@pytest.mark.parametrize("hr, today, actual, result, why", [
    (DAY1, "2026-12-01", READ, "ok", "Security"),
    (DAY1, "2026-12-01", None, "PROBLEM", "missing ReadOnlyAccess; missing aws-readonly"),
    (DAY1, "2026-11-30", None, "ok", "Security"),  # hired but not started
    (DAY1, "2026-12-01", READ | {"status": "DISABLED"}, "PROBLEM", "user is disabled"),
    # In the group, but nobody gave the group its permission set
    (DAY1, "2026-12-01", READ | {"access": set()}, "PROBLEM", "missing ReadOnlyAccess"),
    (DAY2, "2026-12-15", POWER, "ok", "Engineering"),
    # Access creep: moved, but kept the old access
    (DAY2, "2026-12-15", {"status": "ENABLED", "groups": READ["groups"] | POWER["groups"],
                          "access": READ["access"] | POWER["access"]}, "PROBLEM",
     "extra ReadOnlyAccess; extra aws-readonly"),
    (DAY3, "2026-12-29", NONE, "ok", "has left"),
    (DAY3, "2026-12-29", POWER, "PROBLEM", "extra LabPowerUser; extra aws-poweruser"),
    (DAY3, "2027-01-05", NONE, "PROBLEM", "user should be disabled since 2027-01-05"),
    (DAY3, "2027-01-05", NONE | {"status": "DISABLED"}, "ok", "has left"),
    (DAY3, "2027-01-05", None, "ok", "has left"),
])
def test_each_situation(hr, today, actual, result, why):
    assert grace(hr, today, actual) == (result, why)


def test_unknown_accounts_need_a_person():
    results = check_access.compare([], {"old-admin": NONE | {"access": {"AdministratorAccess"}}}, MAP, date(2026, 12, 1), 7)
    assert [(r[0], r[1], r[3]) for r in results] == [("review", "old-admin", "not in the HR file")]


def fake_aws(*command):
    answers = {
        "list-instances": {"Instances": [{"InstanceArn": "i", "IdentityStoreId": "d-1"}]},
        "get-caller-identity": {"Account": "111122223333"},
        "list-users": {"Users": [{"UserId": "u1", "UserName": "Grace.Kim@iamlab.example"},
                                 {"UserId": "u2", "UserName": "old-admin", "UserStatus": "DISABLED"}]},
        "list-groups": {"Groups": [{"GroupId": "g1", "DisplayName": "aws-readonly"}]},
        "list-group-memberships": {"GroupMemberships": [{"MemberId": {"UserId": "u1"}}]},
        "list-permission-sets-provisioned-to-account": {"PermissionSets": ["p1"]},
        "describe-permission-set": {"PermissionSet": {"Name": "ReadOnlyAccess"}},
        "list-account-assignments": {"AccountAssignments": [
            {"PrincipalType": "GROUP", "PrincipalId": "g1"}, {"PrincipalType": "USER", "PrincipalId": "u2"},
            {"PrincipalType": "GROUP", "PrincipalId": "deleted-group"}]},
    }
    return answers[command[1]]


def test_reads_access_through_groups_and_given_directly():
    assert check_access.read_aws(fake_aws) == {
        GRACE: READ,
        "old-admin": {"status": "DISABLED", "groups": set(), "access": {"ReadOnlyAccess"}},
    }


def test_wrong_region_is_not_reported_as_no_problems(monkeypatch, capsys):
    monkeypatch.setattr(check_access, "aws", lambda region, *command: {"Instances": []})
    assert check_access.main(["--hr", str(DAY1), "--as-of", "2026-12-01"]) == 2
    assert "no IAM Identity Center in this Region" in capsys.readouterr().err
