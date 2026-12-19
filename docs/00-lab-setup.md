# Project 0: Lab setup

**Time:** about 4 hours (longer if everything is new to you, and that's fine)
**Cost:** free, except AWS usage, which you will cap with a $5 budget alert
**Status:** 🚧 draft

By the end of this guide you will have:

- [ ] An AWS account protected by MFA, with a **$5 budget alert**
- [ ] A free Okta Integrator tenant with a dedicated automation admin and API token
- [ ] An Ubuntu Server VM in VirtualBox (4 vCPU, 8 GB RAM, 50 GB disk) with Docker, Python and Git
- [ ] This repo cloned on the VM, with a `.env` file that git ignores
- [ ] A fake HR file of 50 to 100 employees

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
2. **Security → Administrators → Add administrator:** give this user the **Group Administrator** role (or **Organization Administrator** if Group Administrator can't do what Project 1 needs; the Project 1 tutorial notes this). Avoid Super Administrator.
3. Sign in as `svc-iam-automation` in a private browser window and create an API token: **Security → API → Tokens → Create token**, name it `iam-lab`.
4. Copy the token **once** into your `.env` (Step 4). Okta won't show it again.

**Check it worked:** the token appears in the Tokens list, owned by `svc-iam-automation`.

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

   > **Prefer the manual installer?** Tick **Skip Unattended Installation** instead. Then, in step 7, the Ubuntu installer's *Profile setup* screen asks for the same details: your name, server name `iam-lab`, username `labadmin` and a password.
5. Hardware: **4 vCPU, 8192 MB RAM**. Disk: **50 GB**, dynamically allocated.
6. Network: **NAT** with a port-forwarding rule host `2222` → guest `22` (for SSH). Add more rules later for web UIs (for example host `8080` → guest `8080` for midPoint).
7. Start the VM and let Ubuntu Server install. On the manual installer, choose **Install OpenSSH server** when asked. After an unattended install, log in at the VM console as `labadmin` and run `sudo apt update && sudo apt -y install openssh-server`.

**Check it worked:** from your host, `ssh -p 2222 labadmin@127.0.0.1` logs you in.

### 3.2 Install the tools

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

### 3.3 Connect the AWS CLI with SSO (no static keys)

```bash
aws configure sso --profile iam-lab
# SSO start URL: your AWS access portal URL from Step 1.3
# SSO region: the Region you picked
aws sts get-caller-identity --profile iam-lab
```

**Check it worked:** the last command prints your account ID and an `AWSReservedSSO_...` role ARN.

### 3.4 Take a snapshot

In VirtualBox: **Machine → Take Snapshot**, name it `clean-setup`. If you break something later, restore it.

---

## Step 4: Clone the repo and create `.env`

```bash
git clone https://github.com/<your-username>/iam-engineering-labs.git
cd iam-engineering-labs
cp .env.example .env
nano .env          # fill in OKTA_ORG_URL, OKTA_API_TOKEN, AWS_PROFILE, AWS_REGION
git status         # .env must NOT appear here
```

**Check it worked:** `git check-ignore .env` prints `.env`.

On GitHub, open your repo's **Settings → Code security** and turn on **Secret scanning** and **Push protection**.

---

## Step 5: Generate fake HR data

*Coming soon: `data/generate_hr.py` creates 50 to 100 fake employees (employee ID, name, department, title, manager, status, start and end dates) as `data/sample/hr.csv`.* See [data/README.md](../data/README.md).

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| VM won't start: "VT-x is disabled" | Virtualization is off in BIOS/UEFI | Enable Intel VT-x or AMD-V in your firmware settings |
| Login fails with your new password after an unattended install | The wizard's defaults were kept | Try `vboxuser` / `changeme`, then set your own with `passwd` |
| `ssh: connect to host 127.0.0.1 port 2222: Connection refused` | No port-forward rule, or SSH not installed | Add the NAT rule; `sudo apt install openssh-server` on the VM |
| `permission denied ... docker.sock` | Your user isn't in the `docker` group yet | `sudo usermod -aG docker $USER`, then log out and in |
| `aws configure sso` can't open a browser | Server VM has no browser | Copy the URL and code it prints into a browser on your host |
| Okta API returns `403` | Token's admin role is too limited | Check the admin role of `svc-iam-automation` |

## Cleanup (when you finish the whole lab)

- Okta: revoke the `iam-lab` API token.
- AWS: delete Lambda functions, schedules, DynamoDB tables and secrets created by the projects; keep the budget.
- VirtualBox: delete the VM, or keep the `clean-setup` snapshot.
