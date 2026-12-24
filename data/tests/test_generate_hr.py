"""Tests for data/generate_hr.py. Run from the repo root: pytest"""

import csv
from datetime import date

import generate_hr as g

AS_OF = date(2026, 12, 1)


def test_generate_count_and_consistency():
    rows = g.generate(75, seed=1, as_of=AS_OF)
    assert len(rows) == 75
    assert g.validate(rows) == []
    assert sum(r["title"] == g.CEO_TITLE for r in rows) == 1
    assert all(r["email"].endswith("@" + g.EMAIL_DOMAIN) for r in rows)


def test_generate_is_reproducible():
    assert g.generate(60, seed=7, as_of=AS_OF) == g.generate(60, seed=7, as_of=AS_OF)


def test_generate_rejects_too_small():
    try:
        g.generate(3, seed=1, as_of=AS_OF)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_terminated_rows_have_valid_end_dates():
    rows = g.generate(100, seed=3, as_of=AS_OF)
    for r in rows:
        if r["status"] == "terminated":
            assert r["start_date"] < r["end_date"] <= AS_OF.isoformat()


def test_simulate_joiners_movers_leavers():
    rows = g.generate(75, seed=1, as_of=AS_OF)
    new_rows, changes = g.simulate(rows, joiners=3, movers=2, leavers=2, seed=5, as_of=AS_OF)
    kinds = [c["change"] for c in changes]
    assert kinds.count("joiner") == 3
    assert kinds.count("mover") == 2
    assert kinds.count("leaver") == 2
    assert len(new_rows) == 78
    assert g.validate(new_rows) == []

    before = {r["employee_id"]: r for r in rows}
    after = {r["employee_id"]: r for r in new_rows}
    for c in changes:
        if c["change"] == "leaver":
            assert after[c["employee_id"]]["status"] == "terminated"
            assert after[c["employee_id"]]["end_date"] == AS_OF.isoformat()
        if c["change"] == "mover":
            assert after[c["employee_id"]]["department"] != before[c["employee_id"]]["department"]
        if c["change"] == "joiner":
            assert c["employee_id"] not in before


def test_validate_catches_problems():
    rows = g.generate(20, seed=1, as_of=AS_OF)
    rows[-1]["status"] = "terminated"
    rows[-1]["end_date"] = ""
    rows[-2]["manager_id"] = "E9999"
    problems = g.validate(rows)
    assert any("without an end_date" in p for p in problems)
    assert any("does not exist" in p for p in problems)


def test_cli_round_trip(tmp_path):
    out = tmp_path / "hr.csv"
    assert g.main(["generate", "--count", "50", "--out", str(out), "--as-of", "2026-12-01"]) == 0
    assert g.main(["generate", "--out", str(out)]) == 1  # refuses to overwrite
    assert g.main(["simulate", "--in", str(out), "--seed", "1", "--as-of", "2026-12-02"]) == 0
    assert g.main(["validate", "--in", str(out)]) == 0
    with out.open() as f:
        assert len(list(csv.DictReader(f))) == 53
