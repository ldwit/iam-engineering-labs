# Project 1: Okta joiner/mover/leaver automation

**Status:** 🚧 planned
**Time:** ~10 hours   **Cost:** $0 (Lambda stays in the free tier)
**Primers needed:** IAM core concepts, Python basics, REST APIs and tokens, AWS basics

## Goal and IAM concept

A Python job reads the fake HR file and makes Okta match it: new hires get accounts and birthright groups, people who change department lose old access and gain new access, and leavers are suspended and later deactivated. It runs locally first, then on a schedule in AWS Lambda.

**Concepts taught:** source of truth, birthright access, group rules vs scripted assignment, why movers cause access creep, suspend vs deactivate.

## Prerequisites

[Project 0 lab setup](../docs/00-lab-setup.md) complete, including the Okta API token and fake HR data.

## What you'll build

- **Joiners:** create and activate users, add them to department groups.
- **Movers:** remove old department groups as well as adding new ones.
- **Leavers:** suspend, clear sessions, then deactivate after a grace period.
- Dry-run mode, idempotent re-runs, Okta rate-limit handling, a JSON audit log.
- Deploy to AWS Lambda with EventBridge Scheduler, with the token in Secrets Manager (or SSM Parameter Store). Cron on the VM is the free fallback.

## Deliverables

- README walkthrough and a flow diagram
- `pytest` tests with a mocked Okta API
- A 2-minute demo GIF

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

- Walk me through what happens in Okta when someone changes departments.
- How would this connect to Workday or BambooHR in production?
- What happens when HR data is wrong?
- Why suspend before you delete?

## AI-assisted build notes

_Prompts used, what the AI got wrong, and what was reviewed and changed will be recorded here._
