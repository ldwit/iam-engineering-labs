# Sample data

All data in this lab is **fake**. Never put real personal data here. Every email uses the reserved `@iamlab.example` domain.

## `generate_hr.py`

Creates and changes a fake HR file that plays the part of the HR system (the source of truth). It only uses Python's standard library. The step-by-step walkthrough is in [Lab setup, Step 5](../docs/00-lab-setup.md#step-5-generate-fake-hr-data).

| Command | What it does |
|---------|--------------|
| `python3 data/generate_hr.py validate` | Checks the file for duplicate IDs/emails, bad statuses, missing end dates and broken manager links |
| `python3 data/generate_hr.py generate --count 75 --force` | Creates a new file (default seed 42, so the result is repeatable) |
| `python3 data/generate_hr.py simulate --joiners 3 --movers 2 --leavers 2` | Applies random joiner/mover/leaver changes and prints a change log |

Useful options: `--seed N` (repeatable results), `--as-of YYYY-MM-DD` (pretend today is another date), `--in`/`--out` (use other files). Run any command with `--help` for the full list.

### Columns in `sample/hr.csv`

`employee_id, first_name, last_name, email, department, title, manager_id, status, start_date, end_date`

- `status` is `active`, `leave_of_absence` or `terminated`. Only `terminated` rows have an `end_date`.
- `manager_id` points at another row's `employee_id`. The CEO has none.

`sample/hr.csv` is committed so everyone starts from the same data (generated with `--seed 42 --as-of 2026-12-01`). Reset it with `git checkout data/sample/hr.csv`.

### Tests

```bash
pip install pytest   # once, inside a virtual environment
pytest data/tests
```

## Planned

- `sample/saas_expenses.csv`: a mock list of SaaS subscriptions for Project 4's shadow-IT check.

Generated files that aren't meant to be committed go in `data/generated/` (git-ignored).
