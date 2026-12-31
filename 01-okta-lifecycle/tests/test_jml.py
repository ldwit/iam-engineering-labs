"""End-to-end tests: the real code talking over HTTP to the pretend Okta."""

import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import generate_hr
import jml
import pytest
from conftest import PROJECT
from lifecycle import SafetyStop
from mock_okta import TOKEN
from okta_client import OktaClient, OktaError

DAY0, DAY1, BROKEN = (PROJECT / "sample" / f for f in ("day0.csv", "day1.csv", "broken-export.csv"))
DEC_1, DEC_7, DEC_8 = date(2026, 12, 1), date(2026, 12, 7), date(2026, 12, 8)


@pytest.fixture
def live(monkeypatch, client):
    """Groups exist and dry run is off."""
    monkeypatch.setenv("DRY_RUN", "false")
    jml.setup_groups(client)


def run(client, hr, today=DEC_1):
    lines = []
    failures = jml.sync(client, hr, today, lines.append, show=lambda text: None)
    return failures, [json.loads(line) for line in lines]


def kinds(log):
    return sorted((e["action"], e["employee_id"]) for e in log)


def person(okta, number):
    user = next(u for u in okta.users.values() if u["profile"].get("employeeNumber") == number)
    groups = {okta.groups[g]["profile"]["name"] for g, members in okta.membership.items() if user["id"] in members}
    return user, groups


def edit(tmp_path, source, **changes):
    """Copy an HR file with changes to some people: edit(tmp_path, DAY0, E1010={"title": "X"})"""
    rows = generate_hr.read_csv(source)
    for row in rows:
        row.update(changes.get(row["employee_id"], {}))
    generate_hr.write_csv(tmp_path / "hr.csv", rows)
    return tmp_path / "hr.csv"


def test_joiners_get_account_and_birthright_groups(okta, client, live):
    failures, log = run(client, DAY0)
    assert failures == 0 and len(log) == 6 and {e["action"] for e in log} == {"joiner"}
    user, groups = person(okta, "E1010")
    assert user["status"] == "ACTIVE" and user["profile"]["title"] == "Software Engineer"
    assert groups == {"iam-lab-managed", "dept-engineering"}


def test_accounts_without_a_display_name_get_one(okta, client, live):
    run(client, DAY0)
    user, _ = person(okta, "E1010")
    assert user["profile"].pop("displayName") == "Kai Chen"  # like accounts made before Project 2
    _, log = run(client, DAY0)
    assert kinds(log) == [("update", "E1010")] and user["profile"]["displayName"] == "Kai Chen"


def test_dry_run_changes_nothing(okta, client, live, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "true")
    okta.requests.clear()
    _, log = run(client, DAY0)
    assert {e["result"] for e in log} == {"planned"}
    assert all(r.startswith("GET ") for r in okta.requests)


@pytest.mark.parametrize("value", ["true", "False ", "no", "0", ""])
def test_only_false_turns_dry_run_off(monkeypatch, value):
    monkeypatch.setenv("DRY_RUN", value)
    assert jml.is_dry_run() is (value.strip().lower() != "false")


def test_day_one_joiner_mover_leaver(okta, client, live):
    run(client, DAY0)
    failures, log = run(client, DAY1)
    assert failures == 0
    assert kinds(log) == [("joiner", "E1075"), ("leaver", "E1010"), ("mover", "E1018")]
    user, groups = person(okta, "E1018")
    assert groups == {"iam-lab-managed", "dept-security"}, "the old department group must be gone"
    assert user["profile"]["managerId"] == "E1002"
    user, groups = person(okta, "E1010")
    assert user["status"] == "SUSPENDED" and groups == {"iam-lab-managed"}
    assert f"DELETE /api/v1/users/{user['id']}/sessions" in okta.requests


def test_second_run_does_nothing(client, live):
    run(client, DAY0)
    run(client, DAY1)
    assert run(client, DAY1) == (0, [])


def test_leaver_deactivated_only_after_grace_period(okta, client, live):
    run(client, DAY0)
    run(client, DAY1)
    assert run(client, DAY1, DEC_7) == (0, [])
    _, log = run(client, DAY1, DEC_8)
    assert kinds(log) == [("deactivate", "E1010")]
    assert person(okta, "E1010")[0]["status"] == "DEPROVISIONED"
    assert run(client, DAY1, DEC_8) == (0, [])


def test_locked_out_leaver_is_deactivated_at_once(okta, client, live):
    run(client, DAY0)
    person(okta, "E1010")[0]["status"] = "LOCKED_OUT"
    failures, _ = run(client, DAY1)
    assert failures == 0 and person(okta, "E1010")[0]["status"] == "DEPROVISIONED"


def test_future_start_and_end_dates_wait(okta, client, live, tmp_path):
    run(client, DAY0)
    hr = edit(tmp_path, DAY1, E1010={"end_date": "2026-12-20"}, E1075={"start_date": "2026-12-20"})
    _, log = run(client, hr)
    assert kinds(log) == [("mover", "E1018")]


def test_mass_termination_is_stopped(okta, client, live):
    run(client, DAY0)
    with pytest.raises(SafetyStop, match="6 people would lose access"):
        run(client, BROKEN)
    assert person(okta, "E1010")[0]["status"] == "ACTIVE"


def test_account_limit(client, live, monkeypatch):
    monkeypatch.setenv("MAX_ACCOUNTS", "5")
    with pytest.raises(SafetyStop, match="MAX_ACCOUNTS"):
        run(client, DAY0)


def test_invalid_hr_and_unknown_department_are_stopped(client, live, tmp_path):
    with pytest.raises(SafetyStop, match="does not exist"):
        run(client, edit(tmp_path, DAY0, E1010={"manager_id": "E9999"}))
    with pytest.raises(SafetyStop, match="'Skunkworks'"):
        run(client, edit(tmp_path, DAY0, E1010={"department": "Skunkworks"}))


def test_doubtful_cases_go_to_a_person(okta, client, live, tmp_path):
    run(client, DAY0)
    person(okta, "E1010")[0]["status"] = "SUSPENDED"  # by Security, not by us
    person(okta, "E1001")[0]["profile"]["employeeNumber"] = "E7777"  # not in HR
    hr = edit(tmp_path, DAY0, E1018={"email": "ximena.new@iamlab.example"}, E1001={"start_date": "2030-01-01"})
    _, log = run(client, hr)
    assert kinds(log) == [("review", "E1010"), ("review", "E1018"), ("review", "E7777")]
    assert person(okta, "E1010")[0]["status"] == "SUSPENDED"


def test_accounts_outside_the_base_group_are_never_touched(okta, client, live):
    okta.add_user({"login": "kai.chen@iamlab.example"})
    failures, log = run(client, DAY0)
    assert failures == 1  # reported, and the other five still go through
    assert [e["employee_id"] for e in log if e["result"] == "failed"] == ["E1010"]
    assert "already exists" in next(e["error"] for e in log if e["result"] == "failed")


def test_free_org_only_accepts_emails_at_its_own_domain(okta, client, live, monkeypatch):
    okta.email_domain = "company.com"
    assert run(client, DAY0)[0] == 6
    monkeypatch.setenv("OKTA_LAB_MAILBOX", "me@company.com")
    assert run(client, DAY0)[0] == 0  # the failed run left nothing behind
    profile = person(okta, "E1010")[0]["profile"]
    assert profile["login"] == "kai.chen@iamlab.example" and profile["email"] == "me+e1010@company.com"
    assert run(client, DAY0) == (0, [])
    monkeypatch.setenv("OKTA_LAB_MAILBOX", "company.com")
    with pytest.raises(ValueError, match="OKTA_LAB_MAILBOX"):
        run(client, DAY0)


def test_rate_limits_are_waited_out(okta, client, live):
    okta.rate_limit_every = 4
    assert run(client, DAY0)[0] == 0
    okta.rate_limit_every = 0
    assert run(client, DAY0) == (0, [])


def test_whole_company_with_random_changes(okta, client, live, monkeypatch, tmp_path):
    monkeypatch.setenv("MAX_ACCOUNTS", "200")
    rows = generate_hr.generate(75, 42, DEC_1)
    for seed in range(3):
        generate_hr.write_csv(tmp_path / "hr.csv", rows)
        assert run(client, tmp_path / "hr.csv")[0] == 0
        rows, _ = generate_hr.simulate(rows, 3, 2, 2, seed, DEC_1)
    generate_hr.write_csv(tmp_path / "hr.csv", rows)
    run(client, tmp_path / "hr.csv")
    assert run(client, tmp_path / "hr.csv") == (0, [])
    for row in rows:
        if row["status"] != "terminated":
            assert person(okta, row["employee_id"])[1] == {"iam-lab-managed", jml.dept_group(row["department"])}


def test_audit_log_names_the_org_and_has_no_secrets(okta, client, live):
    _, log = run(client, DAY0)
    assert {e["org"] for e in log} == {okta.url}
    text = json.dumps(log).lower()
    assert TOKEN not in text and "password" not in text


def test_client_refuses_unsafe_addresses(okta):
    for url in ("http://example.okta.com", "https://example-admin.okta.com", ""):
        with pytest.raises(ValueError):
            OktaClient(url, "x")
    with pytest.raises(OktaError, match="Invalid token"):
        OktaClient(okta.url, "wrong").me()


def test_cleanup_removes_the_lab_and_only_the_lab(okta, client, live):
    run(client, DAY0)
    jml.cleanup(client)
    assert [u["profile"]["login"] for u in okta.users.values()] == ["svc-iam-automation@iamlab.example"]
    assert okta.groups == {}


def test_cleanup_stops_at_a_real_person(okta, client, live):
    run(client, DAY0)
    me = okta.add_user({"login": "me@real-company.com"})
    okta.membership[client.groups()["iam-lab-managed"]].add(me["id"])
    with pytest.raises(SafetyStop):
        jml.cleanup(client)
    assert len(okta.users) == 8


def test_lambda_handler(okta, client, live, monkeypatch):
    ssm = SimpleNamespace(get_parameter=lambda Name, WithDecryption: {"Parameter": {"Value": TOKEN}})
    s3 = SimpleNamespace(download_file=lambda bucket, key, path: Path(path).write_bytes(DAY0.read_bytes()))
    monkeypatch.setitem(sys.modules, "boto3", SimpleNamespace(client={"ssm": ssm, "s3": s3}.get))
    for name, value in {"TOKEN_PARAMETER": "/t", "HR_BUCKET": "b", "OKTA_ORG_URL": okta.url}.items():
        monkeypatch.setenv(name, value)
    import lambda_function
    assert lambda_function.handler({}, None) == {"dry_run": False, "failures": 0}
    assert person(okta, "E1010")[0]["status"] == "ACTIVE"
