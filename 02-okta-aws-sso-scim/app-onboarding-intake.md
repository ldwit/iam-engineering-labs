# App onboarding intake

Fill this in **with the app's owner** before you connect an app to Okta. It takes about 30 minutes and prevents most surprises. Copy the blank form for each app.

## Blank form

| Question | Answer | Why we ask |
|----------|--------|------------|
| **App name and purpose** | | |
| **Business owner** | | Decides who should have access, and reviews it later |
| **Technical owner** | | Can change the app's settings and fix problems |
| **Data it holds** (public, internal, confidential, regulated) | | Sets how strict sign-in and reviews must be |
| **Who uses it, and how many people** | | Sizes the rollout and the licences |
| **Sign-in method** (SAML, OIDC, none) | | OIDC or SAML means SSO is possible |
| **Can password sign-in be turned off?** | | If not, people can go around SSO |
| **How accounts are created and removed** (SCIM, API, by hand) | | By hand means a leaver process and regular checks |
| **What identifies a person** (email, employee ID) | | A mismatch is the most common SSO failure |
| **Roles in the app, and what each can do** | | Each role becomes one group |
| **Who gets each role automatically** | | Birthright access |
| **Who approves the other roles** | | Everything that isn't automatic needs an approver |
| **Accounts that already exist** | | Match them to people first. Unmatched ones need an owner |
| **Service accounts and API keys** | | They don't go through SSO, so list them now |
| **How long sessions last** | | How long a leaver who is already signed in keeps access |
| **Emergency way in** | | What happens when Okta is down |
| **How often access is reviewed** | | Depends on the data |
| **Test people, go-live date, way back** | | Never move everyone at once |

**Ready to go live when:** a joiner gets the right role, a mover loses the old one, a leaver loses access, and the owner has seen all three.

## Example: AWS, as connected in this project

| Question | Answer |
|----------|--------|
| **App name and purpose** | AWS IAM Identity Center: access to the lab's AWS account |
| **Business owner** | You (at a company: the head of cloud or platform engineering) |
| **Technical owner** | You |
| **Data it holds** | Lab data only. At a company, treat it as confidential: it can reach everything in the account |
| **Who uses it, and how many people** | Security and Engineering, 4 people, plus 1 admin |
| **Sign-in method** | SAML |
| **Can password sign-in be turned off?** | Yes. With an external identity source, AWS only accepts sign-ins from Okta. The root user is separate |
| **How accounts are created and removed** | SCIM, with group push |
| **What identifies a person** | Okta username, which must equal the AWS username |
| **Roles in the app, and what each can do** | `ReadOnlyAccess` looks only. `LabPowerUser` builds, but can't manage people or access. `AdministratorAccess` can do everything |
| **Who gets each role automatically** | Security gets read-only. Engineering gets power user |
| **Who approves the other roles** | Admin is added by hand by you. At a company: the owner, for a limited time |
| **Accounts that already exist** | One, the admin user from the lab setup. It isn't linked to Okta |
| **Service accounts and API keys** | None. Project 4 checks this |
| **How long sessions last** | 1 hour for each permission set |
| **Emergency way in** | The root user, with MFA |
| **How often access is reviewed** | Every quarter (Project 3) |
| **Test people, go-live date, way back** | Your own admin first, then Grace. Way back: switch the identity source to Identity Center directory |
