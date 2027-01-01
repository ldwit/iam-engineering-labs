# Project 2: Okta SSO and SCIM provisioning into AWS IAM Identity Center

**Status:** 🛠️ in progress. The guide is written from the current Okta and AWS docs, and the HR files and checker were tested on simulators. Steps 1 to 12 have been run on a real tenant and AWS account. The later steps haven't yet, so some screens may differ. Screenshots are added as it's run.
**Time:** ~6 hours
**Cost:** $0. IAM Identity Center has no charge.
**Primers needed:** [IAM core concepts, AWS basics](../docs/primers/README.md)

## Goal and IAM concept

In Project 1, HR decided who is in which Okta group. Now those groups decide who gets into AWS, and with what permissions. Nobody creates an AWS user by hand, and nobody has to remember to remove one.

| Standard | The question it answers | In this project |
|----------|-------------------------|-----------------|
| **SAML** | "Who is this person signing in?" | Okta vouches for the person each time they open AWS |
| **SCIM** | "Which accounts and groups should exist?" | Okta creates, updates and disables users in AWS ahead of time |
| **OIDC** | The same question as SAML, in a newer format | Not used here. Common in modern web and mobile apps |

You need both SAML and SCIM. SAML alone can't work here, because AWS only lets in people who already exist in its list. SCIM alone fills that list, but gives nobody a way to sign in.

Words worth knowing:

- **Permission set:** AWS's version of a role, such as "read only". You give it to a group, not to a person.
- **Group push:** Okta copies a group and its members into an app, and keeps the copy up to date.
- **Identity source:** where IAM Identity Center gets its people from. You'll change it from its own list to Okta.

## Architecture

```mermaid
flowchart LR
    HR[HR file] -->|jml.py<br>Project 1| D[Okta groups<br>dept-security<br>dept-engineering]
    D -->|group rules| A[Okta groups<br>aws-readonly<br>aws-poweruser]
    A -->|SCIM<br>group push| G[AWS groups<br>same names]
    G --> P[Permission sets<br>ReadOnlyAccess<br>LabPowerUser]
    P --> ACC[AWS account]
    U((Person)) -->|SAML sign-in<br>through Okta| ACC
    HR -.->|check_access.py<br>compares both ends| G
```

| Department | Okta group | AWS permission set |
|------------|------------|--------------------|
| Security | `aws-readonly` | `ReadOnlyAccess`: look, but change nothing |
| Engineering | `aws-poweruser` | `LabPowerUser`: build things, but not manage people or access |
| Everyone else | none | No AWS access |
| You | `aws-admin`, added by hand | `AdministratorAccess` |

**Why not give `dept-security` the AWS access directly?** `dept-security` says who someone **is**. `aws-readonly` says what they can **do**. Keeping them apart means you can change who gets AWS access without touching departments, and a reviewer can read one group to see everyone who has it.

| File | What it does |
|------|--------------|
| `check_access.py` | Compares AWS with the HR file. It only reads |
| `sample/day2.csv`, `sample/day3.csv` | The story continues: Grace moves, then leaves |
| `sample/access-map.json` | Which department should have which access |
| `policies/deny-identity-admin.json` | Stops power users giving themselves more access |
| `app-onboarding-intake.md` | A form to fill in with an app's owner before connecting any app |

## Prerequisites

- [Project 1](../01-okta-lifecycle/), Parts A and B. The Okta people and groups must still be there.
- IAM Identity Center turned on with AWS Organizations ([lab setup 1.3](../docs/00-lab-setup.md#13-create-an-admin-user-for-daily-work)) and the AWS CLI signed in (3.5).
- You can sign in to Okta as your own **Super Administrator** account, not only the automation account.

> **Use a lab AWS account only.** Step 5 changes how **everyone** signs in to AWS through IAM Identity Center. Never try it on a work account.

---

## Part A: Get ready

### Step 1: Check your starting point

On the VM:

```bash
cd ~/iam-engineering-labs
git pull
python3 01-okta-lifecycle/jml.py status
```

**Check it worked:** you see six `ACTIVE` people. Omar Ibrahim is in `dept-engineering`. Samir, Ximena and Grace are in `dept-security`. Kai is `DEPROVISIONED`.

Next, find your IAM Identity Center Region and your AWS profile name:

```bash
grep -E '^\[profile|sso_region|sso_start_url' ~/.aws/config
grep -E '^AWS_' .env
```

- `sso_region` is your Region. `AWS_REGION` in `.env` should be the same. If it isn't, fix it with `nano .env`.
- `AWS_PROFILE` in `.env` should be the name after `[profile`.
- `sso_start_url` is your **AWS access portal URL**. Write it down.

Load those settings and sign in:

```bash
set -a; . ./.env; set +a
export AWS_DEFAULT_REGION="$AWS_REGION"
aws sso login --profile "$AWS_PROFILE" --use-device-code
python3 02-okta-aws-sso-scim/check_access.py --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

**Check it worked:** the last command ends with `4 problem(s), 1 to review`. The four problems are the people who should have AWS access and don't yet. The account to review is your own AWS user, which HR has never heard of. This is your "before" picture.

![Terminal: check_access.py lists four people missing their AWS access and one AWS user that isn't in the HR file](images/check-access-before.png)

*From a real account. None of the lab people exist in AWS yet, so the four in Security and Engineering are missing their group and permission set. `iam--lab-test` is the admin user from the lab setup.*

### Step 2: Protect your way back in

After Step 5, AWS asks **Okta** who you are. Your current AWS user doesn't exist in Okta, so once its session ends, it can't sign in. If the Okta side isn't finished by then, you're locked out of everyday access.

Prepare for that now:

1. **Test the root user.** In a private browser window, sign in at [console.aws.amazon.com](https://console.aws.amazon.com/) with **Root user**, using MFA. The root user doesn't go through Identity Center, so it always works. If it has no MFA, add it now (lab setup 1.1). Then sign out.
2. **Stay signed in.** In your normal browser window, open the AWS access portal, then the console as `AdministratorAccess`. Leave that window alone until the end of Step 8.
3. **Compare two emails.** AWS doesn't allow two users with the same email. In **IAM Identity Center → Users**, open your current user and look at the email. In Okta, open **Directory → People →** your own account. If the emails are the same, change the one in **AWS** to another address now. You can't edit users there after Step 6.

**Check it worked:** you've just signed in as root successfully, and the two emails are different.

> **Why this matters:** An account that works when the identity provider doesn't is called a **break-glass account**. Real companies keep one, lock it away, test it, and raise an alarm whenever it's used.

**If you ever get locked out,** see [Go back](#go-back-if-something-goes-wrong). It takes about two minutes and nothing is lost.

### Step 3: Give everyone a display name

AWS refuses to create anyone without a first name, last name, username **and display name**. Project 1 didn't originally set a display name. It does now, so one sync adds it to people who are missing it:

```bash
python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-08
```

You should see `update` lines that include `displayName`. If you did Project 1's Part C, Ximena's title is reset too, which is fine. Then run it:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-08
```

HR doesn't manage **your** account, so check it by hand: **Directory → People →** your account **→ Profile → Edit**. Fill in **Display name** if it's empty, and save.

**Check it worked:** the run ends with `0 failed`, a second preview says `Nothing to do`, and your own profile has a display name.

![Terminal: live run adds displayName for six people, 6 done, 0 failed](images/display-name-sync.png)

*From a real tenant, with the tenant number replaced. Ximena's title changes too because of Project 1's Part C.*

---

## Part B: Connect Okta and AWS

**First, who is who.** "Account" means several different things in this part, so here's what each one is for:

| Name | What it is | What you use it for |
|------|------------|---------------------|
| **Your own Okta user** | You, as you sign in to the Okta Admin Console | Your everyday way into AWS from Step 8 on |
| **Your old AWS user** | The admin user from lab setup 1.3 | Nothing after Step 5, unless you switch back |
| **The root user** | The email that owns the AWS account | Emergencies only. It has its own sign-in page and never goes through Okta |
| **The AWS account** | The place you get into. It has a name and a 12-digit number | You can't sign in **as** it. You click on it after you've signed in |
| **The automation account** | `svc-iam-automation`, which runs the Project 1 script | Never for AWS |

**Second, two things share one name.** From here on, every step says which one it means:

| The guide says | What it is | How to get there |
|----------------|------------|------------------|
| **The AWS app in Okta** | Okta's side of the connection | Okta Admin Console → **Applications → Applications → AWS IAM Identity Center** |
| **IAM Identity Center in AWS** | The AWS service itself | AWS console → search for **IAM Identity Center**, in your Region |

You'll go back and forth between two browser tabs. Sign in to the Okta Admin Console as **yourself**, not the automation account.

### Step 4: Add the AWS app in Okta

#### 4.1 Add the app

1. In Okta: **Applications → Applications → Browse App Catalog**.
2. Search for **AWS IAM Identity Center**, choose it, then **Add Integration**. Keep the defaults and finish.

   ![The AWS IAM Identity Center page in Okta's app catalog, tagged SAML and SCIM, with an Add Integration button](images/okta-app-catalog.png)

   *Check for the **SAML** and **SCIM** tags. Okta has other AWS apps with similar names, and this project needs both.*

#### 4.2 Save the metadata file

AWS needs one file from Okta, called `metadata.xml`. There's no download button for it: you open a web page and save it.

1. In the Okta Admin Console, open **Applications → Applications → AWS IAM Identity Center**, then its **Sign On** tab.
2. In the **SAML 2.0** section, find **Metadata URL** and click the **Copy** next to it.
3. Paste the address into a new browser tab. A page of XML code opens.
4. Press **Ctrl+S** and save it as `metadata.xml` on your own computer, not on the VM. You'll upload it from your browser in Step 5.

> **Don't use the Download or Copy buttons next to Signing Certificate.** They give you only the certificate, and AWS needs the whole file.
>
> **No Metadata URL?** Scroll down to **SAML Signing Certificates**. On the **Active** row, choose **Actions → View IdP metadata**. It opens the same page, so carry on from 4.

**Check it worked:** open `metadata.xml` in a text editor. It contains `EntityDescriptor` near the top.

> **What is this file?** It holds Okta's address and public certificate. AWS uses the certificate to check that a sign-in message really came from Okta. It's not a password, but there's no reason to publish it either.

### Step 5: Make Okta the identity source in AWS

**Do Steps 5 to 8 in one sitting.** This is where the old way of signing in stops.

1. In AWS: **IAM Identity Center → Settings → Actions → Change identity source**. This isn't the same as **IAM → Identity providers**, which is a different service.
2. Choose **External identity provider**, then **Next**. If AWS asks for an **Identity provider name**, enter `Okta-IAM-Lab`. It's only a label.
3. Copy two values from **Service provider metadata** into a note. If you're offered IPv4-only and dual-stack addresses, use IPv4-only.
   - **IAM Identity Center Assertion Consumer Service (ACS) URL**
   - **IAM Identity Center issuer URL**
4. Under **Identity provider metadata**, find **IdP SAML metadata** and choose `metadata.xml`. Leave the certificate field and the other fields empty, because the file already contains the certificate and the addresses. Then choose **Next**.
5. Read the summary, type `ACCEPT`, and choose **Change identity source**. AWS opens the page of your new provider:

   ![AWS page for the provider Okta-IAM-Lab: identity source changed to an external identity provider, SAML 2.0, provisioning Manual](images/aws-identity-source-changed.png)

   *From a real account, with the IDs hidden. **Provisioning method** says Manual until SCIM is on (Step 6). Leave **Authentication scope** as it is for now.*

Now give Okta the two values:

6. In the Okta Admin Console, open **Applications → Applications → AWS IAM Identity Center**, then the **Sign On** tab, and choose **Edit**.
7. Under **Advanced Sign-on Settings**, paste the **ACS URL** and the **Issuer URL**.
8. Set **Application username format** to **Okta username**, and save.

**Check it worked:** in AWS, **Settings → Identity source** says **External identity provider**. Your open AWS window still works.

> **Why "Okta username"?** AWS matches people by username, and it must be exactly the same in the SAML message and in the SCIM record. A mismatch here is one of the most common reasons SSO fails.

### Step 6: Turn on SCIM

1. In AWS, on your provider's page (**IAM Identity Center → Settings → Identity source → Okta-IAM-Lab**), choose **Manage provisioning**. On older screens it's **Settings → Automatic provisioning → Enable**.
2. Copy the **SCIM endpoint**. Then choose **Generate token** and copy the **access token**. **AWS shows the token only once.**
3. In the Okta Admin Console, open **Applications → Applications → AWS IAM Identity Center**, then the **Provisioning** tab, then **Integration → Edit** (it may say **Configure API Integration**), and tick **Enable API integration**. Untick **Import Groups**: it copies groups from AWS into Okta, and here Okta is the one that decides. Okta warns that groups from this app will be deleted. That's safe on a new connection, because nothing has been imported and your own Okta groups aren't included. Choose **Continue**.
4. Paste the SCIM endpoint into **Base URL**. If it ends with `/`, delete that last character.
5. Paste the token into **API Token**, then choose **Test API Credentials**.
6. When it says it was verified successfully, save.
7. Still in **Provisioning**, open **To App → Edit**. Turn on **Create Users**, **Update User Attributes** and **Deactivate Users**, and save. Untick **Set password when creating new users**, and leave **Sync Password** off if you see it: people sign in through Okta, so AWS never needs a password.

**Check it worked:** **To App** shows all three as enabled.

> **Treat this token like a password.** Whoever has it can create users in your AWS. Don't put it in a screenshot, the repo or a chat. Clear it from your notes and clipboard now. It lasts one year, and when it expires, changes silently stop reaching AWS, **including removals**. Put the renewal in a calendar.

### Step 7: Create the AWS groups in Okta

In **Directory → Groups → Add group**, create three groups:

| Name | Description |
|------|-------------|
| `aws-admin` | AWS AdministratorAccess. Members added by hand |
| `aws-readonly` | AWS ReadOnlyAccess. Managed by a group rule |
| `aws-poweruser` | AWS LabPowerUser. Managed by a group rule |

Open `aws-admin` and assign **your own account** to it. Leave the other two empty.

**Check it worked:** `aws-admin` has one member, you. The other two have none.

> Admin access has no rule on purpose. Nobody should become an administrator because of a department name in an HR file.

### Step 8: Get your own admin access working first

You're giving **your own Okta user** administrator access **to** your AWS account. Nothing here is for the root user.

#### 8.1 In Okta: send yourself and the group to AWS

1. In the Okta Admin Console, open **Applications → Applications → AWS IAM Identity Center**, then **Assignments → Assign → Assign to People**. Choose your own Okta user, then **Save and Go Back**, then **Done**. This creates you as a user in AWS.
2. Open **Push Groups → Push Groups → Find groups by name**. Enter `aws-admin`, keep **Push group memberships immediately** ticked, and save. This creates the group in AWS, with you in it.

**Check it worked:** the group's status in Okta says **Active**.

#### 8.2 In AWS: give the group administrator access

Use the AWS window you kept open. If it has expired, sign in as the **root user** for this part only, and sign out of root afterwards.

1. Check that the Region at the top right is yours, then open **IAM Identity Center → AWS accounts**.
2. Tick the AWS account. It's listed by its name and 12-digit number. Then choose **Assign users or groups**.
3. On the **Groups** tab, choose `aws-admin`, then **Next**.
4. Tick `AdministratorAccess`, then **Next**, then **Submit**.

**Check it worked:** AWS says the account was reprovisioned, or updated, without an error.

#### 8.3 Test your new sign-in

Keep the old window open. In a **private** browser window:

1. Go to your AWS access portal URL. It sends you to Okta:

   ![Okta sign-in page with the heading Connecting to AWS](images/okta-sign-in-to-aws.png)

   *The AWS portal address now leads to Okta. That's the SAML connection working.*
2. Sign in with **your own Okta username**, not your old AWS user.
3. Click the AWS account, then **AdministratorAccess**.

**Check it worked:** the AWS console opens, and the top right corner shows `AdministratorAccess/` followed by your Okta username.

![Top right corner of the AWS console showing AdministratorAccess and the Okta username](images/aws-console-as-okta-user.png)

*From a real account, with the details replaced. The console may open in a different Region from your Identity Center, as it did here. Switch the Region before you open IAM Identity Center again.*

#### 8.4 Move the AWS CLI to your new sign-in

Run this on the VM. Approve the code **in the private window from 8.3**, so it uses your Okta sign-in and not the old one:

```bash
aws sso logout
aws sso login --profile "$AWS_PROFILE" --use-device-code
aws sts get-caller-identity
```

If `$AWS_PROFILE` is empty because this is a new terminal, load your settings again first (Step 1).

```
{
    "UserId": "AROAEXAMPLEID:you@your-domain.com",
    "Account": "111122223333",
    "Arn": "arn:aws:sts::111122223333:assumed-role/AWSReservedSSO_AdministratorAccess_0123456789abcdef/you@your-domain.com"
}
```

**Check it worked:** the `Arn` in the last command ends with your **Okta username**. Only now is it safe to close the old window.

> **If this doesn't work, stop here.** Use your old window to look at [Troubleshooting](#troubleshooting), or [go back](#go-back-if-something-goes-wrong).

Your old AWS user is still listed, with admin rights. It can't sign in while Okta is the identity source, but it could if someone switched back. `check_access.py` lists it for review every time, and Project 4 is about accounts like this one.

---

## Part C: Let the groups decide

### Step 9: Create the permission sets

In AWS: **IAM Identity Center → Permission sets → Create permission set**.

**The first one, for Security:**

1. Choose **Predefined permission set**, then **ReadOnlyAccess**, then **Next**.
2. Keep the name `ReadOnlyAccess` and a session duration of **1 hour**. Create it.

**The second one, for Engineering:**

1. Choose **Custom permission set**, then **Next**.
2. Under **AWS managed policies**, tick **PowerUserAccess**.
3. Under **Inline policy**, paste the contents of [`policies/deny-identity-admin.json`](policies/deny-identity-admin.json), then **Next**.
4. Name it `LabPowerUser`, keep **1 hour**, and create it.

**Check it worked:** the list shows `AdministratorAccess`, `ReadOnlyAccess` and `LabPowerUser`.

![AWS permission sets: ReadOnlyAccess and LabPowerUser not provisioned, AdministratorAccess provisioned](images/aws-permission-sets.png)

*From a real account, with the IDs hidden. **Not provisioned** is normal: nobody has the two new ones until Step 12.*

> **Why the extra policy?** `PowerUserAccess` sounds safe because it leaves out IAM. But [the policy](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/PowerUserAccess.html) allows everything except `iam`, `organizations` and `account`, and IAM Identity Center is none of those. In this account, a power user could try to add themselves to `aws-admin`. A **Deny** always beats an Allow, so this closes the gap. Always read a policy instead of trusting its name.

### Step 10: Let departments fill the AWS groups

In Okta: **Directory → Groups → Rules → Add Rule**. Create two:

| Rule name | IF | THEN assign to |
|-----------|----|----------------|
| `Security gets AWS read-only` | Group membership includes any of: `dept-security` | `aws-readonly` |
| `Engineering gets AWS power user` | Group membership includes any of: `dept-engineering` | `aws-poweruser` |

For each rule:

1. Enter the name.
2. Next to **IF**, keep **Use basic condition** and change the first dropdown from **User attribute** to **Group membership**. It now reads **includes any of the following**. Pick the department group.
3. Next to **THEN Assign to**, pick the AWS group. Leave **EXCEPT** empty.
4. **Test it before you save.** In the **Preview** box, enter someone who should match and someone who shouldn't:

   | Rule | Should match | Shouldn't match |
   |------|--------------|-----------------|
   | Security | `grace.kim@iamlab.example` | `omar.hughes@iamlab.example` |
   | Engineering | `omar.ibrahim@iamlab.example` | `grace.kim@iamlab.example` |
5. Save.

![Okta Add Rule form: group membership includes dept-security, assign to aws-readonly](images/okta-group-rule.png)

> **Don't leave the dropdown on User attribute.** `login equals dept-security` looks for a person with that login name. It matches nobody, and Okta doesn't warn you.

If the basic condition doesn't offer groups, choose **Use Okta Expression Language** and enter `isMemberOfGroupName("dept-security")` or `isMemberOfGroupName("dept-engineering")`.

New rules are inactive. For each one, choose **Actions → Activate**.

![Okta Rules tab with both rules Active](images/okta-rules-active.png)

**Check it worked:** after a minute, `aws-readonly` has Samir, Ximena and Grace, and `aws-poweruser` has Omar Ibrahim.

> **Never remove someone from these groups by hand.** Okta remembers it by adding them to the rule's exceptions, so the rule skips them from then on. Change the department instead.

### Step 11: Send the people and groups to AWS

You'll go to Okta, then AWS, then Okta, then AWS.

#### 11.1 In Okta: send the people

1. In the Okta Admin Console, open **Applications → Applications → AWS IAM Identity Center**.
2. On the **Assignments** tab, choose **Assign → Assign to Groups**.
3. Next to `iam-lab-managed`, choose **Assign**. Leave any extra fields empty, then choose **Save and Go Back**, then **Done**.

#### 11.2 In AWS: check that the people arrived

In the AWS console, open **IAM Identity Center → Users**. Wait until the six lab people appear, and refresh the page if you need to. Kai isn't one of them, because that account is deactivated.

**Check it worked:** you see Blake, both Omars, Samir, Ximena and Grace. Don't go on until you do, or the groups may arrive without their members.

#### 11.3 In Okta: send the groups

1. Go back to **Applications → Applications → AWS IAM Identity Center** in the Okta Admin Console, and open the **Push Groups** tab.
2. Choose **Push Groups → Find groups by name**, and enter `aws-readonly`:

   ![Okta Push groups by name: aws-readonly, No match found, Create Group](images/okta-push-group.png)

   ***No match found** isn't an error. AWS doesn't have this group yet, so Okta offers to create it. Keep **Create Group**.*
3. Choose **Save**.
4. Do the same for `aws-poweruser`.

**Check it worked:** the **Push Groups** tab shows `aws-admin`, `aws-readonly` and `aws-poweruser`, all **Active**.

![Push Groups tab of the AWS app in Okta, with aws-admin, aws-poweruser and aws-readonly all Active](images/okta-push-groups-active.png)

#### 11.4 In AWS: check that the groups arrived

In the AWS console, open **IAM Identity Center → Groups**.

**Check it worked:** `aws-readonly` has three members and `aws-poweruser` has one.

> **Why assign one group and push different ones?** Okta doesn't support using [the same group for both](https://help.okta.com/en-us/content/topics/users-groups-profiles/app-assignments-group-push.htm). Assigning creates the **person** in AWS. Pushing creates the **group** and its members.
>
> It also gets the order right when someone leaves. Okta says to remove people from the pushed group first and from the app later. Here a leaver loses `aws-poweruser` on day one, and stays assigned to the app until they're deactivated.
>
> The trade-off is that Blake and Omar Hughes exist in AWS with no access at all.

### Step 12: Connect groups to permission sets

In AWS: **IAM Identity Center → AWS accounts**. Tick your account and choose **Assign users or groups**. Do this twice, one group at a time. If you pick both groups and both permission sets together, each group gets both:

| Group | Permission set |
|-------|----------------|
| `aws-readonly` | `ReadOnlyAccess` |
| `aws-poweruser` | `LabPowerUser` |

![AWS Select users and groups page with aws-readonly ticked; groups created by SCIM](images/aws-assign-group.png)

*From a real account, with the account name replaced. **Created by SCIM** means the group came from Okta.*

You only need to tick the group once, in the top **Groups** list. The **Selected users and groups** box below it is a summary of what you've picked.

Now click your account's name to see everyone who can reach it:

![AWS account page listing the assigned users and groups with their permission sets](images/aws-assignments.png)

*From a real account, with the username replaced.*

**Look for your Okta user in this list with the type User.** In this run it was there, with `AdministratorAccess` given directly as well as through `aws-admin`. That's a leftover worth removing: taking you out of `aws-admin` in Okta wouldn't remove the direct access. First check that you're a member of `aws-admin` under **Groups**. Then select the user's row and choose **Remove access**. Leave your old AWS user alone, because you need it to go back.

Then compare AWS with HR:

```bash
python3 02-okta-aws-sso-scim/check_access.py --hr 01-okta-lifecycle/sample/day1.csv --as-of 2026-12-01
```

```
AWS access in us-east-1 compared with day1.csv on 2026-12-01
  ok       blake.rossi@iamlab.example     ENABLED     no access            Executive
  ok       omar.ibrahim@iamlab.example    ENABLED     LabPowerUser         Engineering
  ok       samir.johnson@iamlab.example   ENABLED     ReadOnlyAccess       Security
  ok       omar.hughes@iamlab.example     ENABLED     no access            Sales
  ok       kai.chen@iamlab.example        not in AWS  no access            has left
  ok       ximena.walsh@iamlab.example    ENABLED     ReadOnlyAccess       Security
  ok       grace.kim@iamlab.example       ENABLED     ReadOnlyAccess       Security
  review   old-admin                      ENABLED     AdministratorAccess  not in the HR file
  review   you@your-domain.com            ENABLED     AdministratorAccess  not in the HR file
0 problem(s), 2 to review
```

**Check it worked:** it ends with `0 problem(s), 2 to review`. The two to review are you and your old AWS user.

![Terminal output of check_access.py after the setup: 0 problems, 2 to review](images/check-access-after.png)

*From a real account, with the username replaced. Compare it with the 4 problems in Step 1.*

---

## Part D: Prove it with one person

You'll follow Grace through a whole career: Security, then Engineering, then gone.

### Step 13: Sign in as Grace

Grace's password is random and unknown, so set a temporary one. In the Okta Admin Console: **Directory → People → Grace Kim → Reset or Remove password → Create a temporary password → Reset password**. Copy it.

1. Open a **new** private browser window and go to your AWS access portal URL.
2. Sign in to Okta as `grace.kim@iamlab.example` with the temporary password, then choose a new one.
3. If Okta asks for a second factor, use an authenticator app on your phone. Messages to Grace's email arrive in your `OKTA_LAB_MAILBOX`.
4. In AWS, open the account, then **ReadOnlyAccess**.
5. Go to **Simple Notification Service → Topics → Create topic**. Choose **Standard**, name it `grace-test`, and create it.

**Check it worked:** you can look around, but creating the topic fails with a "not authorized" error. That's least privilege working. Keep this window open.

### Step 14: Grace moves to Engineering

Preview, then run:

```bash
python3 01-okta-lifecycle/jml.py sync --hr 02-okta-aws-sso-scim/sample/day2.csv --as-of 2026-12-15
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 02-okta-aws-sso-scim/sample/day2.csv --as-of 2026-12-15
```

You should see one `mover`, for Grace. You only changed an Okta department group. Wait a minute or two, then see how far it got:

```bash
python3 02-okta-aws-sso-scim/check_access.py --hr 02-okta-aws-sso-scim/sample/day2.csv --as-of 2026-12-15
```

If it reports a problem for Grace, wait and run it again. The problem text shows what hasn't arrived yet.

**Check it worked:** the checker says `0 problem(s)`, with `LabPowerUser` for Grace. In Grace's window, go back to the AWS access portal and refresh: `ReadOnlyAccess` is gone and `LabPowerUser` is there. Open it and create the `grace-test` topic again. This time it works. **Delete the topic**, then open **IAM Identity Center** and see that Grace is refused there.

### Step 15: Grace leaves

Leave Grace's AWS console open, and run:

```bash
python3 01-okta-lifecycle/jml.py sync --hr 02-okta-aws-sso-scim/sample/day3.csv --as-of 2026-12-29
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 02-okta-aws-sso-scim/sample/day3.csv --as-of 2026-12-29
```

Wait a minute or two, then check:

```bash
python3 02-okta-aws-sso-scim/check_access.py --hr 02-okta-aws-sso-scim/sample/day3.csv --as-of 2026-12-29
```

**Check it worked:**

- The checker says `0 problem(s)`, with `no access` and `has left` for Grace.
- In a new private window, Okta refuses Grace's sign-in.
- In Grace's old window, the access portal no longer offers `LabPowerUser`.

**Now look at the AWS console tab that was already open.** It may still work. Someone who is already inside AWS keeps that session until it runs out, which is why the permission sets last 1 hour and not 12:

| What Grace had | When it stops ([AWS docs](https://docs.aws.amazon.com/singlesignon/latest/userguide/authconcept.html)) |
|----------------|---------------|
| Okta sign-in | At once: the account is suspended and its sessions are cleared |
| Opening AWS again | As soon as Okta's change reaches AWS |
| An AWS console or CLI session already open | When it expires. Here, within 1 hour |

> **Why this matters:** "We disabled the account" and "the access is gone" are two different statements. Knowing the gap, and how long it lasts, is what an interviewer or an auditor is listening for.

### Step 16: The grace period ends

A week later, the account closes for good:

```bash
DRY_RUN=false python3 01-okta-lifecycle/jml.py sync --hr 02-okta-aws-sso-scim/sample/day3.csv --as-of 2027-01-05
python3 02-okta-aws-sso-scim/check_access.py --hr 02-okta-aws-sso-scim/sample/day3.csv --as-of 2027-01-05
```

**Check it worked:** the sync shows one `deactivate`, and the checker shows Grace as `DISABLED` with `0 problem(s)`. Deactivating Grace in Okta also disabled the user in AWS.

### Step 17: Write it up as an app onboarding

You've just onboarded an app. Doing it for 200 apps means asking the same questions each time. Read [app-onboarding-intake.md](app-onboarding-intake.md): it has a blank form, and one filled in for this project. Then fill in the blank form for an app you know from work, without any confidential details.

**Check it worked:** you can explain why each question is there.

---

## Verify

- [ ] You sign in to AWS through Okta, in the console and the CLI.
- [ ] The root user still works, with MFA.
- [ ] A Security person can look but not change anything.
- [ ] A mover gets the new access and loses the old.
- [ ] A leaver can't sign in, has no permission sets, and is disabled in AWS after the grace period.
- [ ] A power user can't open IAM Identity Center.
- [ ] `check_access.py` reports `0 problem(s)`, and you can explain every account it lists for review.

## Troubleshooting

### The five most common SSO and SCIM failures

Start with one question: **can the person not sign in, or can they sign in but see nothing?** The first is SAML. The second is SCIM, groups or permission sets.

| # | What you see | Likely cause | Fix |
|---|--------------|--------------|-----|
| 1 | AWS says an unexpected error occurred, after a good Okta sign-in | The username in the SAML message isn't exactly a username in AWS, or the ACS URL is wrong | Compare the person's Okta username with **IAM Identity Center → Users**. Check that the username format is **Okta username** and paste the ACS URL again (Step 5) |
| 2 | Okta says the person isn't assigned, or there's no AWS tile | They aren't assigned to the app | Check **Assignments** in the AWS app in Okta, and that the person is in `iam-lab-managed` |
| 3 | Sign-in works, but the portal shows no accounts | The group didn't arrive, or has no permission set | Run `check_access.py`. Missing the group: check **Push Groups**. Missing only the permission set: redo Step 12 |
| 4 | Okta's **Dashboard → Tasks** shows a failed AWS provisioning task | The display name is missing, or the username or email is already used in AWS | Fix the profile (Step 3) or the duplicate email (Step 2), then **Retry Selected** |
| 5 | Nothing reaches AWS any more, and **Test API Credentials** fails | The SCIM token expired or was deleted | Generate a new one in **IAM Identity Center → Settings → Automatic provisioning**, paste it into Okta, then delete the old one |

Where to look for more: Okta's **Reports → System Log** (search for the person), and AWS **CloudTrail → Event history** with the event name `ExternalIdPDirectoryLogin`.

### Other problems

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| `Base URL: Does not match required pattern` | The SCIM endpoint ends with `/` | Delete the last `/` |
| `Linked group is missing in AWS` | Someone deleted the group in AWS | In **Push Groups**, unlink it and push it again, then redo its row in Step 12. Always delete in Okta, never in AWS |
| A group is stuck, or its members are old | The push failed or is slow | On that group in **Push Groups**, choose **Push now** |
| A rule skips one person | They were once removed from the group by hand | Edit the rule and remove them from **Except the following users** |
| `There is no IAM Identity Center in this Region` | Wrong Region | Use the `sso_region` from Step 1, with `--region` or in `.env` |
| `Token has expired` | Your AWS sign-in ran out | `aws sso login --profile "$AWS_PROFILE" --use-device-code` |
| The CLI signs you in as the old user | The browser was still signed in as the old user | `aws sso logout`, then approve the new code in a private window |
| `jml.py` wants to `deactivate` Grace, not suspend | Grace's temporary password was never changed, and Okta can only suspend `ACTIVE` people | Finish Step 13 first |

### Go back if something goes wrong

1. Sign in as the **root user**, or use your old window if it's still open.
2. Choose your Identity Center Region, then **IAM Identity Center → Settings → Actions → Change identity source**.
3. Choose **Identity Center directory**, type `ACCEPT`, and confirm.

Your old AWS user can sign in again with its old password. AWS [keeps all users, groups and assignments](https://docs.aws.amazon.com/singlesignon/latest/userguide/manage-your-identity-source-considerations.html) when you switch.

## Cleanup

**Keep everything if you're going on to Project 3.** It reviews the access you've just built, and none of it costs money.

To remove it, in this order:

1. **AWS:** switch the identity source back, as described above. Sign in with your old user and check that it works **before** you go on.
2. **AWS:** in **AWS accounts**, remove the `aws-admin`, `aws-readonly` and `aws-poweruser` assignments. Then delete the `ReadOnlyAccess` and `LabPowerUser` permission sets.
3. **AWS:** in **Settings**, disable automatic provisioning and delete its access token.
4. **Okta:** deactivate and delete the two group rules, then the AWS app in Okta, then the three `aws-` groups.
5. **AWS:** delete the users and groups that came from Okta.
6. **Okta people:** see Project 1's [Cleanup](../01-okta-lifecycle/README.md#cleanup).

## What I'd do in production

- **Keep people out of the management account.** This lab has one AWS account. A company gives access to separate member accounts, and almost nobody gets into the one that controls the organization.
- **Make admin access temporary.** People ask for `aws-admin`, someone approves it, and it ends after a few hours.
- **Test on a few people first.** Changing the identity source affects everyone at once, so plan it, announce it and have a way back.
- **Keep two break-glass ways in,** with an alarm on every use and a regular test.
- **Write it as code.** Permission sets and assignments belong in Terraform or CloudFormation, so every change is reviewed.
- **Run the check on a schedule,** and send every problem to the IAM team as a ticket.
- **Watch the SCIM token.** An expired one stops removals without telling the person who left.
- **Have an urgent leaver procedure** that also ends open AWS sessions, not only the Okta account.

## Interview talking points

**What's the difference between SAML, OIDC and SCIM?**
SAML and OIDC are about signing in: the identity provider vouches for the person. SCIM is about accounts: it creates, updates and disables them ahead of time. You usually want one of the first two, plus SCIM. Without SCIM, a leaver can't sign in through SSO, but the account in the app lives on.

**A user can't reach an app through SSO. How do you troubleshoot it?**
I first ask whether sign-in fails or whether they get in and see nothing. If sign-in fails, I check the assignment and the policy in Okta's System Log, then whether the username matches the one in the app. If they get in and see nothing, I follow the access along the chain: department group, app group, group push, permission set.

**How do you onboard an app with its owner?**
With a short intake form: who owns it, what data it holds, which roles exist, who should get each one, and how accounts are created and removed. We test with a few people, including a leaver, before everyone moves over.

**What if the app has no SCIM?**
I put SSO in front of it, so a leaver can't sign in. Then I handle accounts another way: its API if it has one, or a ticket to the owner with a deadline. I also compare its user list with HR regularly, because manual steps get missed.

**How do you know deprovisioning reached the target?**
I don't trust the sending side. I read the access from the app itself and compare it with HR. In this project a script does that, and it also reports accounts HR has never heard of. And I know how long sessions that are already open can last.

Practise these in your own words, and have a real example from your own work ready for each.

## AI-assisted build notes

Claude Code wrote the guide, checker and tests from the project plan. What came up on the way:

| What happened | What changed |
|---------------|--------------|
| Changing the identity source would have locked out the lab's own AWS admin, because AWS then only accepts usernames that Okta sends | Added Step 2, and put your own admin access (Step 8) before everyone else's |
| Project 1 never set a display name, and AWS won't create a user without one | `jml.py` now sets it, with a test |
| The plan used AWS's `PowerUserAccess` as it is. The policy text shows it doesn't block IAM Identity Center | Added a Deny policy |
| The plan pushed the same groups it assigned. Okta doesn't support that | The app is assigned to `iam-lab-managed`, and the `aws-` groups are pushed |
| The first draft could have let you believe a leaver's access ends at once. The AWS docs say open sessions continue | Added the timing table in Step 15 and kept sessions at 1 hour |
| The AWS simulator ([moto](https://github.com/getmoto/moto)) can't imitate Okta's SCIM, SAML or group rules | Only the checker was rehearsed. Everything you do in a browser still needs a real run |

**Your turn:** read `compare()` in `check_access.py` and explain each rule out loud. Then add your own rows here.
