# Project 0: Lab setup

**Time:** about 4 hours (longer if everything is new to you, and that's fine)
**Cost:** free, except AWS usage, which you will cap with a $5 budget alert
**Status:** ✅ complete. Project 1 was built and run on a lab set up with this guide

By the end of this guide you will have:

- [ ] An AWS account protected by MFA, with a **$5 budget alert**
- [ ] A free Okta Integrator tenant with a dedicated automation admin and API token
- [ ] An Ubuntu Server VM in VirtualBox (4 vCPU, 8 GB RAM, 50 GB disk) with Docker, Python and Git
- [ ] This repo cloned on the VM, with a `.env` file that git ignores
- [ ] A fake HR file of 50 to 100 employees, and a way to simulate HR changes

Do the steps **in order**. The AWS budget alert comes first on purpose.

> Consoles change. If a screen looks different from what's described here, look for the same words nearby, and please open an issue so the guide can be updated.

---

## Step 1: AWS account guardrails (do this first)

AWS is the only part of the lab that can cost money. These steps make surprise bills very unlikely.

### 1.1 Secure the root user

1. Sign in to the [AWS console](https://console.aws.amazon.com/) as the root user (the email you signed up with).
2. Open **IAM → Dashboard** and add **MFA** to the root user. An authenticator app is fine.
3. Do **not** create access keys for the root user.

**Check it worked:** the IAM dashboard shows no security warnings for the root user.

### 1.2 Create a $5 budget alert

1. Open **Billing and Cost Management → Budgets → Create budget**.
2. Choose **Use a template → Monthly cost budget**.
3. Name it `iam-lab-monthly`, set the amount to **$5.00**, and enter your email.
4. Create it. AWS emails you when actual spend passes 85% and 100%, and when forecast spend passes 100%.

**Check it worked:** the budget appears in the list with a status of OK. The first two budgets in an account are free.

### 1.3 Create an admin user for daily work

You'll stop using root after this step. The best option is IAM Identity Center, which you'll also use in Project 2.

1. Pick one Region and use it for everything (for example `us-east-1`). Note it down.
2. Open **IAM Identity Center → Enable**. If asked, enable it with **AWS Organizations** (an organization instance). This is free.
3. Create a user for yourself, create a permission set from the **AdministratorAccess** predefined policy, and assign both to your account.
4. Sign out of root, then sign in through your **AWS access portal URL** (shown on the Identity Center dashboard).

**Check it worked:** you can reach the console through the access portal without the root password.

> **Why this matters:** Using root for daily work, and long-lived access keys, are two of the exact problems Project 4 will hunt for. Start the lab the way you'd want a company to run.

---

## Step 2: Okta Integrator Free Plan tenant

1. Sign up at [developer.okta.com/signup](https://developer.okta.com/signup/) for the **Integrator Free Plan** (it replaced the old Developer Edition in 2025).
2. Activate your account from the email and set up MFA (Okta Verify is easiest).
3. Note your **org URL**, for example `https://integrator-1234567.okta.com`.

### 2.1 Create a dedicated automation admin

Scripts should never run as your personal super admin.

1. **Directory → People → Add person:** `svc-iam-automation` (use an email address you control).
2. **Security → Administrators → Add administrator:** give this user the **Organization Administrator** role. Project 1 needs it once, to create groups, and then lowers it to **Group Administrator**. Never use Super Administrator.
3. Sign in as `svc-iam-automation` in a private browser window and create an API token: **Security → API → Tokens → Create token**, name it `iam-lab`.
4. Copy the token **once** into your `.env` (Step 4). Okta won't show it again.

**Check it worked:** the token appears in the Tokens list, owned by `svc-iam-automation`.

> **Free plan limit:** the Integrator Free Plan allows [10 active users](https://developer.okta.com/docs/reference/org-defaults/). You and `svc-iam-automation` are two of them, so don't load all 75 sample employees into Okta. Project 1 uses a pilot group of 7 people for this reason.

> **Free plan email rule:** Okta only accepts users whose email is at the **same domain you signed up with**. It refuses the lab's fake `@iamlab.example` emails with `In a free org, the email ... domain must match the email domain of the org creator`. So sign up with a domain where you own a mailbox, and put that mailbox in `OKTA_LAB_MAILBOX` in Step 4. Project 1 uses it to make addresses Okta accepts.

> **Why this matters:** A token inherits the admin roles of the user who created it. Least privilege for automation is a common interview topic.

---

## Step 3: Ubuntu Server VM in VirtualBox

### 3.1 Create the VM

1. Install VirtualBox on your host: `sudo apt install virtualbox` (Ubuntu host) or download it from [virtualbox.org](https://www.virtualbox.org/wiki/Downloads).
2. Download the **Ubuntu Server 26.04.1 LTS** ISO from [ubuntu.com/download/server](https://ubuntu.com/download/server).
3. In VirtualBox, **New** → name `iam-lab`, type Linux, Ubuntu (64-bit), select the ISO.
4. **Set up the VM's username and password.** Because you picked an ISO, VirtualBox offers an *unattended install* and asks for an account. Fill it in:

   | Field | Value |
   |-------|-------|
   | Username | `labadmin` |
   | Password / Repeat password | A strong password you choose. Save it in your password manager. Don't reuse a real password, and never put it in the repo |
   | Hostname | `iam-lab` |
   | Domain name | leave the default (`myguest.virtualbox.org`) |
   | Guest Additions | leave unticked (not needed on a server VM) |

   If you leave the defaults, VirtualBox creates a user `vboxuser` with the password `changeme`. Change those, because a known default password is exactly the kind of weak, unmanaged account Project 4 looks for.

   > **Prefer the manual installer?** Tick **Skip Unattended Installation** instead. Then, when the VM boots, the Ubuntu installer's *Profile setup* screen asks for the same details: your name, server name `iam-lab`, username `labadmin` and a password.
5. Hardware: **4 vCPU, 8192 MB RAM**. Disk: **50 GB**, dynamically allocated. Click **Finish**. The install may start right away; let it run while you do 3.2.

**Check it worked:** the `iam-lab` VM appears in the VirtualBox Manager list.

### 3.2 Forward a port so you can SSH in

The VM uses VirtualBox's default **NAT** network, which hides it behind your computer. A *port-forwarding rule* lets you reach it: connecting to port `2222` on your computer reaches port `22` (SSH) on the VM. The New VM wizard doesn't show this, so you add it afterwards in Settings. You can do it while the VM is running.

1. In VirtualBox Manager, select `iam-lab` and click **Settings**.
2. If you see a **Basic / Expert** switch at the top of the window (VirtualBox 7.1 and later), choose **Expert**. Otherwise the Advanced options below are hidden.
3. Open **Network → Adapter 1**. Check **Enable Network Adapter** is ticked and **Attached to** is **NAT**.
4. Expand **Advanced** and click **Port Forwarding**.
5. Click the **+** icon on the right and fill in the new row:

   | Name | Protocol | Host IP | Host Port | Guest IP | Guest Port |
   |------|----------|---------|-----------|----------|------------|
   | `ssh` | TCP | `127.0.0.1` | `2222` | *(blank)* | `22` |

6. Click **OK**, then **OK** again to save.

> **Security: always set Host IP to `127.0.0.1`.** If Host IP is blank, VirtualBox listens on every network interface of your computer, so anyone on the same Wi-Fi or LAN could reach the VM's SSH login. `127.0.0.1` means only your own computer can connect. Use it for every rule you add later too, for example `midpoint`, TCP, `127.0.0.1`, host `8080` → guest `8080` in Project 5.

**Check it worked:** the rule is listed in the Port Forwarding window with Host IP `127.0.0.1`.

### 3.3 Install and start the SSH server

The unattended install doesn't install an SSH server, and it doesn't ask you about one, so add it yourself. (If you used the manual installer and ticked **Install OpenSSH server**, it's already there, but these commands are safe to run anyway.)

1. When the install finishes, log in at the VM's console window as `labadmin` with the password from step 3.1.4.
2. Run:

   ```bash
   sudo apt update
   sudo apt -y install openssh-server
   sudo systemctl enable --now ssh
   systemctl status ssh --no-pager    # look for "active (running)" or "active (listening)"
   ```

3. From a terminal on your **host** computer (not the VM), connect:

   ```bash
   ssh -p 2222 labadmin@127.0.0.1
   ```

   The first time, type `yes` to trust the VM's key, then enter your password.

**Check it worked:** your prompt changes to `labadmin@iam-lab:~$`. From now on you can work over SSH, which makes copy and paste easy.

#### Optional but recommended: use an SSH key and turn off password login

A key is stronger than a password and can't be guessed.

```bash
# On your HOST computer
ssh-keygen -t ed25519 -C "iam-lab"            # press Enter for the default path; set a passphrase
ssh-copy-id -p 2222 labadmin@127.0.0.1         # enter the VM password one last time
ssh -p 2222 labadmin@127.0.0.1                 # should log in without the VM password

# Then, ON THE VM, turn off password logins for SSH
echo "PasswordAuthentication no" | sudo tee /etc/ssh/sshd_config.d/99-iam-lab.conf
sudo systemctl restart ssh
```

Test with a **second** terminal before closing the first, so a mistake can't lock you out. If it does, log in at the VM console and delete `/etc/ssh/sshd_config.d/99-iam-lab.conf`. Never commit your private key (`~/.ssh/id_ed25519`) to any repo.

### 3.4 Install the tools

On the VM:

```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install git python3 python3-venv python3-pip unzip curl jq sqlite3

# Docker Engine from Docker's official repository
curl -fsSL https://get.docker.com -o get-docker.sh
less get-docker.sh          # read a script before you run it
sudo sh get-docker.sh
sudo usermod -aG docker $USER
newgrp docker

# AWS CLI v2
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip
unzip awscliv2.zip && sudo ./aws/install
```

**Check it worked:**

```bash
python3 --version     # Python 3.x (the version that ships with Ubuntu 26.04)
docker run --rm hello-world   # prints "Hello from Docker!"
aws --version         # aws-cli/2.x
```

### 3.5 Connect the AWS CLI with SSO (no static keys)

```bash
aws configure sso --profile iam-lab --use-device-code
# SSO start URL: your AWS access portal URL from Step 1.3
# SSO region: the Region you picked
aws sts get-caller-identity --profile iam-lab
```

**Check it worked:** the last command prints your account ID and an `AWSReservedSSO_...` role ARN.

### 3.6 Take a snapshot

In VirtualBox: **Machine → Take Snapshot**, name it `clean-setup`. If you break something later, restore it.

---

## Step 4: Clone the repo and create `.env`

```bash
git clone https://github.com/<your-username>/iam-engineering-labs.git
cd iam-engineering-labs
cp .env.example .env
nano .env          # fill in OKTA_ORG_URL, OKTA_API_TOKEN, OKTA_LAB_MAILBOX, AWS_PROFILE, AWS_REGION
git status         # .env must NOT appear here
```

**Check it worked:** `git check-ignore .env` prints `.env`.

On GitHub, open your repo's **Settings → Code security** and turn on **Secret scanning** and **Push protection**.

---

## Step 5: Generate fake HR data

Every IAM program starts from a **source of truth**: the HR system that says who works here, in which department, for which manager, and whether they still work here. Okta should follow HR, never the other way round. In this lab, a CSV file plays the part of the HR system (Workday or BambooHR at a real company).

The script `data/generate_hr.py` creates that file. It only uses Python's standard library, so there is nothing to install. All the people it creates are **fake**, and every email ends in `@iamlab.example`, a reserved domain that can't reach a real mailbox.

### 5.1 Look at the sample file

The repo already includes a sample of 75 employees, so everyone following the lab starts from the same data. On the VM, from the repo folder:

```bash
cd ~/iam-engineering-labs
head -5 data/sample/hr.csv
```

Expected output (the first lines):

```
employee_id,first_name,last_name,email,department,title,manager_id,status,start_date,end_date
E1000,Blake,Rossi,blake.rossi@iamlab.example,Executive,Chief Executive Officer,,active,2019-06-13,
E1001,Omar,Ibrahim,omar.ibrahim@iamlab.example,Engineering,VP of Engineering,E1000,active,2023-01-30,
E1002,Samir,Johnson,samir.johnson@iamlab.example,Security,Director of Security,E1000,active,2023-11-18,
E1003,Luis,Chen,luis.chen@iamlab.example,IT,Director of IT,E1000,active,2023-12-19,
```

What the columns mean:

| Column | Meaning | Why IAM cares |
|--------|---------|---------------|
| `employee_id` | Unique, never reused (E1000, E1001...) | The stable key that links HR, Okta and AWS. Emails change; IDs don't |
| `first_name`, `last_name`, `email` | The person's name and work email | Become the Okta profile and username |
| `department` | Engineering, Security, Finance... | Drives **birthright access** (Project 1 puts people in a department group) |
| `title` | Job title | Can drive finer-grained roles |
| `manager_id` | The manager's `employee_id` | Managers approve access and review it (Project 3) |
| `status` | `active`, `leave_of_absence` or `terminated` | `terminated` must trigger deprovisioning |
| `start_date`, `end_date` | When they joined and left | `end_date` is set only for `terminated` |

The company has a CEO, one head per department reporting to the CEO, and staff reporting to their department head. A few people are already terminated or on leave, so later projects have something to find.

### 5.2 Check the file is consistent

```bash
python3 data/generate_hr.py validate
```

Expected output:

```
75 employees (67 active, 1 leave_of_absence, 7 terminated): OK
```

`validate` checks for duplicate IDs or emails, unknown statuses, terminated people without an end date, and managers who don't exist or have left. Bad HR data is a real cause of access problems, and Project 1 relies on these checks.

### 5.3 (Optional) Make your own file

Want a different company size? Generate a new file. The same `--seed` always gives the same people, so you can recreate a file exactly.

```bash
python3 data/generate_hr.py generate --count 100 --seed 7 --force
```

Expected output (numbers vary with the seed):

```
Wrote 100 employees (90 active, 5 leave_of_absence, 5 terminated) to /home/labadmin/iam-engineering-labs/data/sample/hr.csv
```

`--force` is needed because the file already exists; the script won't overwrite it otherwise.

### 5.4 Simulate joiners, movers and leavers

Real HR data changes every day. `simulate` changes the file the way HR would: new hires (**joiners**), department changes (**movers**) and departures (**leavers**). You'll use this in Project 1 to give the automation something to do.

```bash
python3 data/generate_hr.py simulate --joiners 3 --movers 2 --leavers 2
```

Expected output (names and IDs will differ, because changes are random each run):

```
leaver  E1027  omar.ibrahim2@iamlab.example terminated
leaver  E1052  samir.reyes2@iamlab.example terminated
mover   E1050  Engineering / Data Engineer -> People / People Operations Specialist
mover   E1018  Sales / Sales Development Rep -> Legal / Paralegal
joiner  E1075  emeka.quintero@iamlab.example in Engineering
joiner  E1076  valentina.fischer@iamlab.example in Finance
joiner  E1077  emeka.zielinski@iamlab.example in Legal
Wrote 78 employees (68 active, 1 leave_of_absence, 9 terminated) to /home/labadmin/iam-engineering-labs/data/sample/hr.csv
```

See exactly what changed, line by line, with git:

```bash
git diff data/sample/hr.csv
```

To go back to the original sample at any time:

```bash
git checkout data/sample/hr.csv
```

**Check it worked:** `python3 data/generate_hr.py validate` still prints `OK`, and `git diff` shows the joiner, mover and leaver changes.

> **Why this matters:** Movers are the riskiest of the three. A leaver gets turned off and a joiner gets birthright access, but a mover often keeps their old access *and* gets new access. That's **access creep**, and Project 1 will remove the old access as well as adding the new.

Run `python3 data/generate_hr.py --help` (or `generate --help`, `simulate --help`) to see every option. More detail is in [data/README.md](../data/README.md).

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| VM won't start: "VT-x is disabled" | Virtualization is off in BIOS/UEFI | Enable Intel VT-x or AMD-V in your firmware settings |
| Login fails with your new password after an unattended install | The wizard's defaults were kept | Try `vboxuser` / `changeme`, then set your own with `passwd` |
| `ssh: connect to host 127.0.0.1 port 2222: Connection refused` | No port-forward rule, or SSH server not installed/running | Check the rule in step 3.2; run step 3.3 on the VM |
| `permission denied ... docker.sock` | Your user isn't in the `docker` group yet | `sudo usermod -aG docker $USER`, then log out and in |
| `aws configure sso` can't open a browser | Server VM has no browser | Add `--use-device-code`, then open the address it prints in the browser on your host and approve the code |
| `python3: can't open file '.../data/generate_hr.py'` | You're not in the repo folder | `cd ~/iam-engineering-labs` first |
| `already exists. Use --force` | `generate` won't overwrite your HR file | Add `--force`, or use `simulate` to change the file instead |
| Okta API returns `403` | Token's admin role is too limited | Check the admin role of `svc-iam-automation` |

## Cleanup (when you finish the whole lab)

- Okta: revoke the `iam-lab` API token.
- AWS: delete Lambda functions, schedules, DynamoDB tables and secrets created by the projects; keep the budget.
- VirtualBox: delete the VM, or keep the `clean-setup` snapshot.
