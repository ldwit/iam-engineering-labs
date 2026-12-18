# Project 3: Homegrown access review and certification tool

**Status:** 🚧 planned
**Time:** ~10 hours   **Cost:** $0
**Primers needed:** IAM core concepts, Python basics, REST APIs and tokens

## Goal and IAM concept

Build a small access review tool, the kind of homegrown IGA many companies run: collect who has what, have reviewers certify it, remediate what's revoked, and keep evidence for auditors.

**Concepts taught:** user access reviews for SOX and SOC 2, reviewer selection, rubber-stamping, remediation and evidence.

## Prerequisites

Projects [1](../01-okta-lifecycle/) and [2](../02-okta-aws-sso-scim/) working, so there is real access in Okta and AWS to review.

## What you'll build

- Export Okta group and app assignments plus AWS IAM Identity Center assignments into SQLite
- A campaign per app with context: last login, privileged flag, out-of-department access
- A minimal Flask or Streamlit page for keep/revoke decisions (a CSV workflow is the fallback)
- Automatic remediation of revokes through the Okta API
- An evidence report export

## Deliverables

- The app
- A sample completed campaign and evidence CSV
- A one-page access review procedure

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

- How would you run a quarterly access review for 200 apps with a small team?
- How do you reduce reviewer fatigue and rubber-stamping?
- How do you prove remediation to an auditor?

## AI-assisted build notes

_Prompts used, what the AI got wrong, and what was reviewed and changed will be recorded here._
