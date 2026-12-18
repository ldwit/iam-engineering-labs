# Project 4: Unmanaged identity and shadow access discovery

**Status:** 🚧 planned
**Time:** ~6 hours   **Cost:** $0
**Primers needed:** IAM core concepts, Python basics, AWS basics, Linux and VirtualBox

## Goal and IAM concept

A reconciliation job that finds identities and access living outside IAM controls: AWS IAM users and access keys that bypass SSO, Linux accounts on the lab VM, and apps not behind SSO.

**Concepts taught:** orphaned, dormant and unowned accounts; non-human identities; why direct IAM users and long-lived access keys bypass SSO.

## Prerequisites

Projects [1](../01-okta-lifecycle/) and [2](../02-okta-aws-sso-scim/) working; the lab VM from Project 0.

## What you'll build

- Compare HR vs Okta vs AWS
- With `boto3` and the IAM credential report, flag IAM users that aren't federated, access keys older than 90 days, users without MFA, and roles unused for 90 days
- On the Ubuntu VM, flag Linux local accounts, sudoers entries and legacy app users with no matching HR record
- Use a mock SaaS expense list to find apps not behind SSO
- Score each finding by risk and write a remediation plan

## Deliverables

- `reconcile.py` and a findings report with severity
- A deliberately seeded test setup (create 2 risky IAM users and a rogue Linux account, then clean them up) so you see real hits

## Steps

_Coming soon._

## Verify

_Coming soon._

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|--------------|-----|
| _Added as the lab is built_ | | |

## Cleanup

_Coming soon._

## What I'd do in production

_Coming soon._

## Interview talking points

- How would you find apps that aren't behind SSO?
- How do you handle service accounts and other non-human identities?
- How do you prioritize findings by risk?
- An app owner refuses to move their app to SSO. What do you do?

## AI-assisted build notes

_Prompts used, what the AI got wrong, and what was reviewed and changed will be recorded here._
