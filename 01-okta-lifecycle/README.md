# Project 1: Okta joiner/mover/leaver automation

**Status:** ✅ complete. Parts A, B and C have been run on a real Okta tenant and AWS account, and the screenshots come from those runs. Not yet seen: a sync started by the daily timer (it was tested by hand, then paused), and the optional cron step.
**Time:** ~10 hours if everything is new. The practice run (Part A) takes about 30 minutes.
**Cost:** $0. The optional AWS part stays within the free tier or costs a few cents.
**Primers needed:** [IAM core concepts, Python basics, REST APIs and tokens, AWS basics](../docs/primers/README.md)

![Demo: people join, move and leave, and a broken HR export is stopped](images/demo.gif)

## Goal and IAM concept

HR knows who works here. Okta controls who can sign in. This project keeps the two in step: a Python script reads a fake HR file, compares it with Okta, and fixes the differences.

| Event | What the script does | Risk it controls |
|-------|----------------------|------------------|
| **Joiner** | Creates the account and adds it to the department's group | New hires waiting for access, or getting too much of it by hand |
| **Mover** | Removes the old department group, adds the new one, updates the profile | **Access creep**: people keeping access from every job they've had |
| **Leaver** | Suspends the account, ends its sessions, removes its department group, then deactivates it after 7 days | Former staff who can still sign in |

Words worth knowing before you start:

- **Source of truth:** the system everyone else copies from. Here it's the HR file, so you never fix a department by hand in Okta.
- **Birthright access:** what everyone in a role gets on day one. Here it's one group per department, such as `dept-engineering`.
- **Suspend or deactivate:** a suspended user can't sign in but keeps their apps, so it's easy to undo. Deactivating removes all their apps and can't be fully undone. That's why the script suspends first.
- **Idempotent:** running it twice has the same result as running it once. The second run finds nothing to do.

## Architecture

```mermaid
flowchart TD
    HR[HR file<br>source of truth] --> V{File valid?}
    V -- no --> STOP[Safety stop<br>nothing changes]
    V -- yes --> CMP[Compare HR with Okta]
    OKTA[(Okta<br>users and groups)] --> CMP
    CMP --> LIM{Within the<br>safety limits?}
    LIM -- no --> STOP
    LIM -- yes --> DRY{DRY_RUN?}
    DRY -- true --> LOG[Audit log]
    DRY -- false --> J[Joiner: create, add groups]
    DRY -- false --> M[Mover: remove old group, add new]
    DRY -- false --> L[Leaver: suspend, clear sessions,<br>remove group, deactivate later]
    DRY -- false --> R[Doubtful case:<br>a person reviews it]
    J & M & L --> OKTA
    J & M & L & R --> LOG
```

| File | What it does |
|------|--------------|
| `jml.py` | The command you run |
| `lifecycle.py` | The joiner, mover and leaver rules, and the safety limits. **Start reading here** |
| `okta_client.py` | Talks to the Okta API: token, pages of results, rate limits |
| `mock_okta.py` | A pretend Okta for practice and tests |
| `sample/` | Three small HR files: `day0.csv`, `day1.csv` and `broken-export.csv` |
| `tests/` | Automated tests |
| `lambda_function.py`, `aws/` | Runs the same sync daily in AWS (Part C) |

**Why only 7 people?** The free Okta plan allows [10 active users](https://developer.okta.com/docs/reference/org-defaults/), and you and your automation account are two of them. So this project uses a **pilot group** taken from the 75-person sample file. Companies do the same: they try new automation on a few people first.

**How it stays away from your own account:** the script only looks at members of one group, `iam-lab-managed`. Your admin accounts aren't in it, so the script can't change them.

## Prerequisites

Do the [lab setup](../docs/00-lab-setup.md) first. You need different steps for each part:

| Part | What you do | Lab setup steps needed |
|------|-------------|------------------------|
| A | Practice on the simulator | 3 (VM) and 4 (clone the repo) |
| B | Run it on your real Okta tenant | 2 (Okta) as well |
| C | Run it every day in AWS (optional) | 1 (AWS) and 3.5 (AWS CLI) as well |

Check your starting point on the VM:

```bash
cd ~/iam-engineering-labs
git pull
python3 --version        # 3.12 or newer
git check-ignore .env    # prints .env
python3 data/generate_hr.py validate    # ends with OK
```

If `git check-ignore` prints nothing, or `.env` doesn't exist, redo lab setup Step 4. There is nothing to install: the script only uses what comes with Python.

**Run every command from the `iam-engineering-labs` folder.**

---

## Part A: Practice on the simulator

You'll run the whole lifecycle against a pretend Okta on your VM. Nothing here can affect a real account.

### Step 1: Start the pretend Okta

Open a terminal on the VM and leave this running:

```bash
cd ~/iam-engineering-labs
python3 01-okta-lifecycle/mock_okta.py
```

```
Pretend Okta is running at http://127.0.0.1:8765  (stop it with Ctrl+C)
```

Open a **second** terminal on the VM (from your computer: `ssh -p 2222 labadmin@127.0.0.1`). Tell this terminal to use the simulator:

```bash
cd ~/iam-engineering-labs
export OKTA_ORG_URL=http://127.0.0.1:8765 OKTA_API_TOKEN=mock-token
python3 01-okta-lifecycle/jml.py check
```

```
Connected to http://127.0.0.1:8765 as svc-iam-automation@iamlab.example
Dry run is ON: nothing will change
```

**Check it worked:** the address is `127.0.0.1`, not your real Okta tenant. `export` only lasts until you close this terminal, and it wins over `.env`.

### Step 2: Create the groups

See what would happen first:

```bash
python3 01-okta-lifecycle/jml.py setup-groups
```

It lists 11 lines that start with `would create`. Now do it for real by putting `DRY_RUN=false` in front of the command:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py setup-groups
```

**Check it worked:** you see 11 lines that start with `created`: `iam-lab-managed` and ten `dept-...` groups.

> **Why this matters:** `DRY_RUN=false` applies to that one command only. The next command is a dry run again. Always preview, read, then run.

### Step 3: Joiners

`day0.csv` has six active employees, and Okta has none of them. Preview:

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day0.csv --as-of 2026-12-01
```

```
DRY RUN, nothing will change | http://127.0.0.1:8765 | 2026-12-01 | day0.csv
  joiner     E1000  blake.rossi@iamlab.example         create account, add to iam-lab-managed and dept-executive
  joiner     E1001  omar.ibrahim@iamlab.example        create account, add to iam-lab-managed and dept-engineering
  joiner     E1002  samir.johnson@iamlab.example       create account, add to iam-lab-managed and dept-security
  joiner     E1005  omar.hughes@iamlab.example         create account, add to iam-lab-managed and dept-sales
  joiner     E1010  kai.chen@iamlab.example            create account, add to iam-lab-managed and dept-engineering
  joiner     E1018  ximena.walsh@iamlab.example        create account, add to iam-lab-managed and dept-sales
```

`--as-of` pretends today is that date, so your results match this guide. Now run it:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day0.csv --as-of 2026-12-01
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** the sync ends with `6 done, 0 failed, 0 need review`. `status` shows six `ACTIVE` people, each with one department group.

### Step 4: A joiner, a mover and a leaver

See what HR changed the next day:

```bash
diff 01-okta-lifecycle/sample/day0.csv 01-okta-lifecycle/sample/day1.csv
```

Lines with `<` are the old version and lines with `>` are the new one. Kai (E1010) has left. Ximena (E1018) moved from Sales to Security. Grace (E1075) is new.

Preview, then run:

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

```
LIVE RUN | http://127.0.0.1:8765 | 2026-12-01 | day1.csv
  leaver     E1010  kai.chen@iamlab.example            suspend, clear sessions, remove 1 department group(s); deactivate on 2026-12-08
  mover      E1018  ximena.walsh@iamlab.example        remove group dept-sales; add group dept-security; update department, managerId, title
  joiner     E1075  grace.kim@iamlab.example           create account, add to iam-lab-managed and dept-security
Run 2ae1a31f: 3 done, 0 failed, 0 need review
```

The run ID is random, so yours will differ. Now look at the result:

```bash
python3 01-okta-lifecycle/jml.py status
```

```
  E1000  blake.rossi@iamlab.example         ACTIVE         dept-executive
  E1001  omar.ibrahim@iamlab.example        ACTIVE         dept-engineering
  E1002  samir.johnson@iamlab.example       ACTIVE         dept-security
  E1005  omar.hughes@iamlab.example         ACTIVE         dept-sales
  E1010  kai.chen@iamlab.example            SUSPENDED      (no department group)
  E1018  ximena.walsh@iamlab.example        ACTIVE         dept-security
  E1075  grace.kim@iamlab.example           ACTIVE         dept-security
7 account(s) in iam-lab-managed
```

**Check it worked:** Kai is `SUSPENDED`, and Ximena has `dept-security` but **not** `dept-sales`.

> **Why this matters:** The script removes Ximena's old group before it adds the new one. If something fails halfway, Ximena has too little access and will ask for help. The other way round they'd have too much, and nobody would notice.

### Step 5: Run it again

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

**Check it worked:** it says `Nothing to do: Okta already matches HR.` That's idempotency, and it's what makes the script safe to run on a schedule.

### Step 6: Survive a broken HR export

One day the HR export goes wrong and marks everyone as terminated:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/broken-export.csv --as-of 2026-12-01
```

The plan is printed, and then:

```
SAFETY STOP, nothing was changed: 5 people would lose access but MAX_REMOVALS is 3. Check the HR file. If it is right, raise MAX_REMOVALS for this one run.
```

**Check it worked:** run `status` again. Everyone who was active still is.

Notice the `review` line for Grace too: the account is in Okta but missing from the file. The script never treats a missing row as a leaver, because it could just as easily be a bad export. It asks a person to look.

### Step 7: The grace period ends

A week later, Kai's account is closed for good:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-08
```

**Check it worked:** one `deactivate` line for Kai, and `status` shows the account as `DEPROVISIONED`, which is the API's word for deactivated.

### Step 8: Read the audit log

Every action, including dry runs, is written as one line of JSON. An auditor will ask "who lost access, when, and did it work?", and this file answers:

```bash
tail -1 01-okta-lifecycle/logs/audit.jsonl | jq .
jq -r 'select(.dry_run == false) | [.time, .action, .login, .result] | @tsv' 01-okta-lifecycle/logs/audit.jsonl
```

**Check it worked:** the first command shows Kai's deactivation with `"result": "done"`. Git ignores the `logs` folder, because real logs contain personal data.

### Step 9: Run the tests

```bash
python3 -m venv .venv
.venv/bin/pip install pytest
.venv/bin/pytest -q
```

**Check it worked:** the last line says `50 passed` (or more, as projects are added) and nothing failed. The tests in `tests/test_jml.py` read like a list of rules, so they're a good way to learn what the script promises.

Stop the simulator with Ctrl+C in the first terminal. **Close the second terminal** so its simulator settings are gone.

---

## Part B: Run it on your real Okta tenant

The commands are the same. This time the script reads the address and token from `.env`.

### Step 10: Check the connection

In a **new** terminal:

```bash
cd ~/iam-engineering-labs
grep OKTA_ORG_URL .env       # your own https://integrator-....okta.com, without "-admin"
grep DRY_RUN .env            # must say true
python3 01-okta-lifecycle/jml.py check
```

**Check it worked:** it says `Connected to https://integrator-... as` your `svc-iam-automation` account. If it names your personal admin, create the token again while signed in as `svc-iam-automation` (lab setup 2.1).

**Set your lab mailbox.** A free Okta tenant only accepts users whose email is at the **same domain you signed up with**, so it refuses `@iamlab.example`. Open `.env` (`nano .env`) and add one mailbox you own at that domain:

```
OKTA_LAB_MAILBOX=you@your-domain.com
```

Kai keeps the login `kai.chen@iamlab.example`, and Okta stores the email `you+e1010@your-domain.com`. If Okta ever sends a message to a fake employee, it goes to you and not to a stranger at your domain.

In the Admin Console, open **Directory → People** and count the active users. You need room for 7 more within the limit of 10.

### Step 11: Create the groups, then lower the role

Creating groups needs the **Organization Administrator** role. Daily runs only need **Group Administrator**, so raise the role once and then lower it.

1. In the Admin Console, open **Security → Administrators** and check your service account has **Organization Administrator**. You can also see its roles on its own page: **Directory → People →** the account **→ Admin roles**.

   ![Admin roles tab of the service account, listing Group Administrator and Organization Administrator](images/okta-svc-admin-roles.png)

   *The account here is named `svc-iam`; any name works. It already has both roles, which is fine at this point. While both are listed, the token has the rights of both.*
2. Create the groups:

   ```bash
   python3 01-okta-lifecycle/jml.py setup-groups
   DRY_RUN=false python3 01-okta-lifecycle/jml.py setup-groups
   ```

   Open **Directory → Groups** to see them:

   ![Okta Groups page listing the new dept groups with 0 people each](images/okta-groups-created.png)

   *The count is higher than 11 because Okta has built-in groups of its own, such as Everyone. The new groups are empty until Step 12.*
3. Back in **Security → Administrators**, edit the service account: remove Organization Administrator, and add **Group Administrator** if it isn't there. Limit Group Administrator to `iam-lab-managed` and the ten `dept-` groups.

   ![Admin roles tab after the change, listing only Group Administrator](images/okta-svc-role-lowered.png)

   *Organization Administrator is gone. This tab doesn't name the groups the role covers, so open **Edit individual assignments** to check that it lists only the 11 lab groups.*

You don't need a new token. A token always has the current rights of the person who created it.

**Check it worked:** the **Admin roles** tab lists only Group Administrator, **Directory → Groups** shows the 11 groups, and `python3 01-okta-lifecycle/jml.py status` says `0 account(s) in iam-lab-managed`.

> **Why this matters:** If this token leaked, a Group Administrator limited to 11 lab groups could do far less harm than an Organization Administrator. Okta lists [what each role can do](https://help.okta.com/en-us/content/topics/security/administrators-admin-comparison.htm).

### Step 12: Run the lifecycle

This is the same story as Part A, now on your real tenant. Each part has three commands: **preview**, **run**, and **look at the result**. Before every run, check that the first line of the preview says `DRY RUN` and shows **your** Okta address.

The accounts get a long random password that is never shown or saved, so nobody can sign in as them. No emails are sent to them.

#### 12.1 Joiners: six new hires

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day0.csv --as-of 2026-12-01
```

You should see six `joiner` lines. Then create them:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day0.csv --as-of 2026-12-01
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** the run ends with `6 done, 0 failed, 0 need review`, and `status` lists six `ACTIVE` people. In the Admin Console, **Directory → Groups → dept-engineering** shows Omar Ibrahim and Kai Chen.

![The dept-engineering group in Okta with Kai Chen and Omar Ibrahim, both Active](images/okta-dept-engineering-joiners.png)

*Nobody added these two by hand. HR says they work in Engineering, so the script put them here. That's birthright access.*

#### 12.2 A leaver, a mover and a joiner

Kai leaves, Ximena moves from Sales to Security, and Grace joins.

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

You should see one `leaver`, one `mover` and one `joiner`. Then run it:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** the run ends with `3 done, 0 failed, 0 need review`, and `status` looks like this:

![Terminal: status shows Kai suspended with no department group, and Ximena and Grace active in dept-security](images/okta-status-day1.png)

*From a real tenant. Kai (E1010) is suspended with no department group, Ximena (E1018) has only the new group, and Grace (E1075) has joined.*

In the Admin Console:

- **Directory → People → Kai Chen** is Suspended.
- **Directory → People → Ximena Walsh → Groups** shows `dept-security`, and no `dept-sales`.
- **Directory → People → Grace Kim → Groups** shows `dept-security`.

#### 12.3 Run it again

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

**Check it worked:** it says `Nothing to do: Okta already matches HR.`

#### 12.4 A broken HR export

This file marks everyone as terminated. Use the preview here: on a real tenant there's no reason to add `DRY_RUN=false` to a file you know is broken, and the safety stop works the same way in a dry run.

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/broken-export.csv --as-of 2026-12-01
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** the first command ends with `SAFETY STOP, nothing was changed`, and `status` is the same as after 12.2.

![Terminal: five leavers planned, then SAFETY STOP because MAX_REMOVALS is 3](images/okta-safety-stop.png)

*From a real tenant, with the tenant number replaced. Five people would have lost access, the limit is three, so the script stopped. Kai isn't listed because the account is already suspended, and Grace is sent for review because that account is missing from the bad file.*

#### 12.5 The grace period ends

`--as-of 2026-12-08` pretends a week has passed.

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-08
```

You should see one `deactivate` line, for Kai:

![Terminal: dry run on 2026-12-08 plans one deactivation, for Kai](images/okta-grace-period-preview.png)

*From a real tenant, with the tenant number replaced. Kai left on December 1, and the grace period is 7 days.*

Then run it:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-08
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** the run ends with `1 done, 0 failed, 0 need review`, and **Directory → People → Kai Chen** is Deactivated.

![Terminal: live run deactivates Kai, 1 done, 0 failed](images/okta-grace-period-run.png)

`status` now shows Kai as `DEPROVISIONED`, the API's word for deactivated:

![Terminal: status shows Kai as DEPROVISIONED with no department group, and six people ACTIVE](images/okta-status-final.png)

*Deactivating isn't deleting. Kai's record stays in Okta, and in `iam-lab-managed`, so there's still proof of who had the account.*

#### 12.6 Compare the two audit logs

Show what the script recorded for Kai:

```bash
jq -r 'select(.dry_run == false and .login == "kai.chen@iamlab.example") | [.time, .org, .action, .result] | @tsv' 01-okta-lifecycle/logs/audit.jsonl
```

If you did Part A, its practice runs are in this file too, with `http://127.0.0.1:8765` in the second column. Your real runs show your Okta address: `joiner`, `leaver` and `deactivate`, all `done`.

![Terminal: Kai's audit history, with practice runs on December 25 and real runs on December 26](images/audit-log-kai.png)

*A real history, taken before the script recorded the Okta address, so the second column is the run ID. The December 25 lines are practice runs on the simulator. On December 26, two joiner attempts failed (first the free plan's email rule, then a network timeout) and the third worked. Failures belong in an audit log too.*

Now open **Reports → System Log** in the Admin Console and search for `kai.chen@iamlab.example`.

**Check it worked:** Okta's own log shows Kai's account being created, suspended and deactivated by your service account, at the same times. (The script's log is in UTC, so allow for your time zone.) Two independent records that agree is strong audit evidence.

![Okta System Log for Kai Chen: created and activated, suspended, removed from dept-engineering, deactivated](images/okta-system-log-kai.png)

*From a real tenant, with the IP address replaced. Newest events are at the top. This log shows Chicago time, 6 hours behind UTC:*

| Script's audit log (UTC) | Okta System Log | What Okta recorded |
|--------------------------|-----------------|--------------------|
| 13:22:48 `joiner` | 07:22:47 to 07:22:48 | Create user, add to group, activate |
| 13:28:13 `leaver` | 07:28:12 to 07:28:13 | Suspend, clear sessions, remove from `dept-engineering` |
| 13:38:19 `deactivate` | 07:38:19 | Deactivate, clear sessions |

Take screenshots as you go for your own copy of this guide.

---

## Part C: Run it every day in AWS (optional)

Lambda runs the same code without a server. If you'd rather not use AWS, use cron (Step 17).

```mermaid
flowchart LR
    S[EventBridge Scheduler<br>daily, 06:00 UTC] --> F[Lambda<br>iam-lab-jml]
    B[(S3<br>hr.csv)] --> F
    P[SSM Parameter Store<br>Okta token, encrypted] --> F
    F --> O[Okta]
    F --> C[CloudWatch Logs<br>audit log, 30 days]
```

### Step 13: Store the token

The token goes in SSM Parameter Store, encrypted. It's free, while Secrets Manager charges per secret but can rotate secrets for you.

```bash
cd ~/iam-engineering-labs
set -a; . ./.env; set +a                  # load .env into this terminal
export AWS_DEFAULT_REGION="$AWS_REGION"
aws sso login --profile "$AWS_PROFILE" --use-device-code
```

The VM has no browser, so `--use-device-code` prints a web address and a short code instead. Open the address in the browser on your own computer, check that it shows the same code, sign in, and choose **Allow**. Only approve a code you just asked for yourself.

When the terminal says you're logged in, store the token:

```bash
aws ssm put-parameter --name /iam-lab/okta-api-token --type SecureString --value "$OKTA_API_TOKEN" --overwrite
```

**Check it worked:** `aws ssm get-parameter --name /iam-lab/okta-api-token --query Parameter.Type` prints `"SecureString"`.

### Step 14: Deploy and upload the HR file

#### 14.1 Deploy

```bash
bash 01-okta-lifecycle/aws/deploy.sh
```

This packages the code and creates everything in `aws/template.yaml`.

![Terminal: the deploy script ends with Successfully created/updated stack and the bucket name](images/aws-deploy.png)

*From a real account, with the IDs replaced. The last line is the name of your HR bucket.*

**Check it worked:** the script says `Successfully created/updated stack - iam-lab-jml`. The schedule is off and dry run is on until you change them.

#### 14.2 Upload the HR file

Lambda can't see the files on your VM, so it reads the HR file from the S3 bucket you just created. The first command looks up the bucket's name, and the second uploads the file as `hr.csv`:

```bash
BUCKET=$(aws cloudformation describe-stacks --stack-name iam-lab-jml --query "Stacks[0].Outputs[0].OutputValue" --output text)
aws s3 cp 01-okta-lifecycle/sample/day1.csv "s3://$BUCKET/hr.csv"
```

**Check it worked:** `aws s3 ls "s3://$BUCKET/"` lists `hr.csv`.

![Terminal: aws s3 ls shows hr.csv, 780 bytes](images/aws-hr-upload.png)

### Step 15: Test it by hand

```bash
aws lambda invoke --function-name iam-lab-jml /dev/stdout
aws logs tail /aws/lambda/iam-lab-jml --since 10m --format short
```

**Check it worked:** the first command prints `{"dry_run": true, "failures": 0}`. If you finished Part B, the log says `Nothing to do: Okta already matches HR.`

![Terminal: lambda invoke prints dry_run true, failures 0 and StatusCode 200](images/aws-lambda-invoke.png)

*The function's answer and the AWS CLI's own answer land on top of each other here, so a `{` is missing. That's harmless. If you see `FunctionError`, the run failed: read the log.*

![CloudWatch log: dry run against Okta, Nothing to do, finished in about 6 seconds](images/aws-lambda-log.png)

*From a real account, with the tenant number replaced. Lambda read the HR file, got the token and reached Okta. There was nothing to do because the VM had already made these changes.*

To see it act, give Ximena a new job title and run it again:

```bash
sed 's/Security Analyst/Senior Security Analyst/' 01-okta-lifecycle/sample/day1.csv | aws s3 cp - "s3://$BUCKET/hr.csv"
aws lambda invoke --function-name iam-lab-jml /dev/stdout
aws logs tail /aws/lambda/iam-lab-jml --since 2m --format short
```

**Check it worked:** the log shows one `update` for E1018, with `"result": "planned"`.

![CloudWatch log: dry run plans one title update for Ximena, result planned](images/aws-lambda-planned-update.png)

*Only the title differs, so only the title is updated. The JSON line is the audit record.*

### Step 16: Turn it on

From here on, Lambda makes real changes in Okta. Check that you're happy with the plan from Step 15 first.

```bash
bash 01-okta-lifecycle/aws/deploy.sh DryRun=false ScheduleState=ENABLED
```

It now runs every day at 06:00 UTC, using the real date. You don't have to wait for that. Run it once now:

```bash
aws lambda invoke --function-name iam-lab-jml /dev/stdout
aws logs tail /aws/lambda/iam-lab-jml --since 2m --format short
```

The first command should now say `"dry_run": false`:

![Terminal: lambda invoke prints dry_run false, failures 0 and StatusCode 200](images/aws-lambda-invoke-live.png)

**Check it worked:** the log shows `LIVE RUN` and `"result": "done"` for E1018. In Okta, **Directory → People → Ximena Walsh → Profile** shows the title Senior Security Analyst. The day after, `aws logs tail /aws/lambda/iam-lab-jml --since 24h --format short` shows the scheduled run too.

![CloudWatch log: live run updates Ximena's title, result done, 1 done, 0 failed](images/aws-lambda-live.png)

*From a real account, with the tenant number replaced. The same change that Step 15 planned is now `done`.*

**To pause the daily run:**

```bash
bash 01-okta-lifecycle/aws/deploy.sh ScheduleState=DISABLED
aws scheduler list-schedules --query "Schedules[].[Name,State]" --output table
```

The table should show `DISABLED`:

![Terminal: the daily schedule is listed as DISABLED](images/aws-schedule-paused.png)

This only stops the timer: `DryRun` keeps its last value, so running the function by hand still makes real changes. To go back to previews as well, add `DryRun=true` to the deploy command.

> **One source of truth:** Lambda now follows `hr.csv` in the bucket. If you also run `sync` on the VM with a different file, the two will keep undoing each other's changes. To change HR data from now on, upload a new `hr.csv`.

### Step 17: Or use cron on the VM

**Skip this step if you did Steps 13 to 16.** Cron is the free alternative to AWS, not an addition to it. Running both means two schedules changing the same Okta accounts.

Run `crontab -e` on the VM and add this line. It's a dry run; once you trust it, put `DRY_RUN=false` before `python3`.

```
0 6 * * * cd $HOME/iam-engineering-labs && python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv >> 01-okta-lifecycle/logs/cron.log 2>&1
```

**Check it worked:** `crontab -l` shows the line, and `logs/cron.log` has a new entry the next day. Cron only runs while the VM is on.

---

## Verify

You've finished when you can show each of these:

- [ ] A joiner has an account and exactly one department group.
- [ ] A mover has the new department group and **not** the old one.
- [ ] A leaver is suspended on their last day and deactivated 7 days later.
- [ ] A second run changes nothing.
- [ ] A broken HR file changes nothing.
- [ ] The audit log and Okta's System Log tell the same story.

## Settings

Set these in `.env`, or in front of a single command.

| Setting | Default | Meaning |
|---------|---------|---------|
| `DRY_RUN` | `true` | Only the word `false` allows changes |
| `OKTA_LAB_MAILBOX` | empty | A mailbox you own. Fake people get `+` aliases of it as their Okta email |
| `GRACE_DAYS` | `7` | Days between suspending and deactivating a leaver |
| `MAX_REMOVALS` | `3` | Stop if more people than this would lose access in one run |
| `MAX_ACCOUNTS` | `8` | Stop if the lab would have more accounts than this |

Want the full 75-person company? Use the simulator (it has no user limit), the main sample file and `MAX_ACCOUNTS=200`. Then change it with `generate_hr.py simulate` ([lab setup 5.4](../docs/00-lab-setup.md#54-simulate-joiners-movers-and-leavers)) and sync again.

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| `OKTA_API_TOKEN is not set` | `.env` is missing or not filled in | Redo lab setup Step 4 |
| `Could not reach http://127.0.0.1:8765` | The simulator isn't running | Start it (Step 1). If you meant your real tenant, open a new terminal |
| `Address already in use` | A simulator is already running | Use that one, or stop it with Ctrl+C |
| `Could not reach https://...` or `handshake operation timed out` | A brief network problem | Run the same sync again. It only does what's still missing |
| `HTTP 401: Invalid token provided` | The token is wrong, revoked, or [unused for 30 days](https://help.okta.com/en-us/content/topics/security/api.htm) | Create a new one (lab setup 2.1) |
| `HTTP 403` on `setup-groups` or `cleanup` | Group Administrator can't create or delete groups | Raise the role to Organization Administrator for that step |
| `HTTP 403` on `sync` | The Group Administrator role doesn't include one of the 11 groups | Add the missing group to the role (Step 11) |
| `HTTP 403` in Lambda only | The token only accepts calls from certain networks | Create the token with **Any IP** allowed; Lambda has no fixed address |
| `Okta is missing the groups ...` | `setup-groups` hasn't run, or a group was renamed | Run Step 2 or Step 11 |
| `In a free org, the email ... domain must match` | `OKTA_LAB_MAILBOX` is missing, or at a different domain from your Okta sign-up | Set it (Step 10) and run the sync again. Nothing was created |
| An error about the active user limit | The free plan is full | Deactivate test users you no longer need |
| `an Okta account with this login already exists` | Someone made the account outside this script | Find out who owns it before you add it to `iam-lab-managed` |
| `active in HR but SUSPENDED in Okta` | A rehire, or Security blocked the account | Find out why, then unsuspend by hand if that's right |
| Ximena is a `mover` again in Part B | You ran `day0.csv` after `day1.csv` | Expected: HR says Sales again. Run `day1.csv` |
| AWS: `Parameter 'OktaOrgUrl' must match pattern` | `OKTA_ORG_URL` in `.env` isn't a plain `https://...okta.com` address | Remove anything after `okta.com`, then deploy again |
| Lambda log: `HeadObject operation: Forbidden` | `hr.csv` isn't in the bucket. AWS says Forbidden, not Not Found, because the function isn't allowed to list the bucket | Upload it (Step 14.2) |
| AWS: `Token has expired` | Your AWS sign-in ran out | `aws sso login --profile iam-lab --use-device-code` |
| AWS sign-in opens a `127.0.0.1` page that never loads | The sign-in page is trying to reach the VM from your computer's browser | Press Ctrl+C and sign in again with `--use-device-code` |

## Cleanup

**Keep the Okta users and groups if you're going on to Project 2.** It uses them to grant AWS access.

Okta (raise `svc-iam-automation` to Organization Administrator first):

```bash
python3 01-okta-lifecycle/jml.py cleanup                   # preview
DRY_RUN=false python3 01-okta-lifecycle/jml.py cleanup
```

It deletes the lab's fake people and its 11 groups. It stops if it finds anyone in `iam-lab-managed` whose email isn't `@iamlab.example`.

AWS (load `.env` as in Step 13 first). You can do this and still keep the Okta users for Project 2. Left alone and paused, the AWS part costs practically nothing, but it holds a copy of your Okta token:

```bash
BUCKET=$(aws cloudformation describe-stacks --stack-name iam-lab-jml --query "Stacks[0].Outputs[0].OutputValue" --output text)
aws s3 rm "s3://$BUCKET/hr.csv"          # a bucket must be empty before it can be deleted
aws cloudformation delete-stack --stack-name iam-lab-jml
aws cloudformation wait stack-delete-complete --stack-name iam-lab-jml   # returns when it's gone
aws ssm delete-parameter --name /iam-lab/okta-api-token
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
aws s3 rb "s3://iam-lab-code-$ACCOUNT-$AWS_REGION" --force
```

**Check it worked:** the last line says `remove_bucket`, and none of the commands printed an error.

If you added a cron line, remove it with `crontab -e`.

## What I'd do in production

- **Use the HR system's own connector.** Okta can import from Workday or BambooHR and drive joiners, movers and leavers itself. Custom code is for the gaps.
- **Use group rules for simple cases.** "Department is Sales, so add to `dept-sales`" is one Okta group rule. Scripts earn their place when you need a grace period, a safety limit or your own log.
- **Replace the API token** with an OAuth 2.0 service app that has narrow scopes and short-lived tokens.
- **Don't wait for a daily run.** An urgent termination needs a way to block someone in minutes.
- **Alert on trouble.** Send failed runs, safety stops and review items to the IAM team as tickets.
- **Hand over what a leaver owned:** files, mailboxes, API keys and service accounts.
- **Agree the rules with HR and Legal:** the grace period, people on leave (this lab leaves their access alone), rehires and contractors.
- **Keep the audit log somewhere it can't be edited,** for as long as your auditors need.

## Interview talking points

**Walk me through what happens in Okta when someone changes departments.**
HR changes the record. The sync sees that the person's group doesn't match their department, removes the old group, adds the new one and updates their profile. Apps assigned through those groups follow. The important part is the removal, because that's what prevents access creep.

**How would this connect to Workday or BambooHR?**
Through Okta's HR integration, which imports people and keeps the HR system as the source of truth. I'd keep custom automation for what it can't do.

**What happens when HR data is wrong?**
Three layers. An invalid file stops the run. A plan that removes more than a set number of people stops the run. Unclear cases, such as someone missing from the file, go to a person. I tested this with an export that marked everyone as terminated.

**Why suspend before you deactivate?**
Suspending blocks access at once and is easy to undo if HR made a mistake. Deactivating removes the person's apps and can lose data, so it waits out a grace period.

**How do you know it's safe to run?**
Dry run is the default, it only touches one group, its token has a narrow admin role, a second run changes nothing, and it's tested against a simulator that behaves like Okta.

Practise these in your own words, and have a real example from your own work ready for each.

## AI-assisted build notes

Claude Code wrote the code, tests and guide from the project plan. What came up on the way:

| What happened | What changed |
|---------------|--------------|
| The plan assumed 50 to 100 employees in Okta. The Okta docs show the free plan allows 10 active users | Added a 7-person pilot, an account limit, and a simulator for the full 75 |
| Okta can only suspend `ACTIVE` users, so a locked-out leaver would have caused an error and kept their account | Those leavers are deactivated straight away, and a test covers it |
| The first deploy script failed in rehearsal because the AWS CLI reads `AWS_DEFAULT_REGION`, not `AWS_REGION` | The script now sets both |
| The simulator accepted any email. The first run on a real free tenant refused all six joiners, because emails must be at the sign-up domain | Added `OKTA_LAB_MAILBOX`, taught the simulator the same rule, and added a test |
| The audit log mixed practice runs and real runs with no way to tell them apart. The first real log made that obvious | Every line now records which Okta it changed (`org`) |
| The rehearsal used [moto](https://github.com/getmoto/moto), an AWS simulator that skips the schedule | The schedule still needs checking on a real AWS account |

**Your turn:** before you call this project yours, read `lifecycle.py` line by line and explain each rule out loud. Then add your own rows here: what you questioned, what you changed, and what broke on your tenant.
