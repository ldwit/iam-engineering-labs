# Project 2: Okta SSO and SCIM provisioning into AWS IAM Identity Center

**Status:** 🚧 planned
**Time:** ~6 hours   **Cost:** $0 (IAM Identity Center has no charge)
**Primers needed:** IAM core concepts, AWS basics

## Goal and IAM concept

Connect Okta to AWS IAM Identity Center with SAML for sign-in and SCIM for provisioning, so the groups managed in Project 1 decide who gets which AWS access, automatically.

**Concepts taught:** SAML vs OIDC vs SCIM, group push, permission sets as roles, least privilege, app onboarding as a repeatable process.

## Prerequisites

[Project 1](../01-okta-lifecycle/) working, and IAM Identity Center enabled (Project 0, Step 1.3).

## What you'll build

- The AWS IAM Identity Center app in Okta with SAML SSO
- SCIM provisioning and group push
- `aws-readonly` and `aws-poweruser` groups mapped to ReadOnly and PowerUser permission sets
- An end-to-end test: a leaver in Project 1 loses AWS access

## Deliverables

- Step-by-step guide with screenshots
- An app onboarding intake template (owner, data sensitivity, roles, provisioning method)
- A troubleshooting guide for the 5 most common SSO and SCIM failures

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

- What's the difference between SAML, OIDC and SCIM, and when do you use each?
- A user can't reach an app through SSO. How do you troubleshoot it?
- How do you onboard an app with its owner? What if the app has no SCIM?
- How do you verify deprovisioning actually reached the target?

## AI-assisted build notes

_Prompts used, what the AI got wrong, and what was reviewed and changed will be recorded here._
