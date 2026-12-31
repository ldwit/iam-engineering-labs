# IAM Engineering Labs

Hands-on Identity and Access Management (IAM) labs you can build for free (or nearly free) at home. Each lab is a step-by-step tutorial that takes you from zero to a working piece of IAM automation, explains **why** it matters, and ends with talking points you can use in an interview.

The labs are written for someone with **no prior hands-on experience** with Okta, AWS, Python, Docker or identity governance tools. If you can follow instructions and copy-paste commands, you can complete them.

> **Status:** work in progress. Project 1 is complete, Project 2 is in progress, and Projects 3 and 4 are next. Each project folder shows its current status at the top of its README.

---

## What you will build

| # | Project | What you learn | Time | Priority |
|---|---------|----------------|------|----------|
| 0 | [Lab setup](docs/00-lab-setup.md) | Okta tenant, AWS account guardrails, Ubuntu VM, sample HR data | ~4 h | Start here |
| 1 | [Okta joiner/mover/leaver automation](01-okta-lifecycle/) | Identity lifecycle, birthright access, deprovisioning | ~10 h | ⭐ Core |
| 2 | [Okta SSO + SCIM into AWS IAM Identity Center](02-okta-aws-sso-scim/) | SAML, SCIM, group push, permission sets, app onboarding | ~6 h | ⭐ Core |
| 3 | [Homegrown access review tool](03-access-review/) | Access certifications, remediation, audit evidence | ~10 h | ⭐ Core |
| 4 | [Unmanaged identity discovery (AWS + Linux)](04-unmanaged-identities/) | Orphaned accounts, long-lived keys, shadow access | ~6 h | ⭐ Core |
| 5 | [midPoint IGA in Docker](05-midpoint-iga/) | IGA data model, roles, SoD policies, certification campaigns | ~10–12 h | Deep dive |
| 6 | [AI IAM helpdesk assistant](06-ai-iam-assistant/) | Runbooks, self-service, guardrails for AI in identity | ~8 h | Deep dive |

Build them in order. Each project reuses the lab, data and code from the one before.

## Architecture at a glance

```
                 ┌──────────────────────┐
                 │  Fake HR system (CSV)│   source of truth
                 │  data/generate_hr.py │
                 └──────────┬───────────┘
                            │ joiner / mover / leaver   (Project 1)
                            ▼
┌───────────────┐   ┌──────────────────────┐   SAML + SCIM    ┌───────────────────────────┐
│ Access review │◄──│   Okta (IdP)         │─────────────────►│ AWS IAM Identity Center   │
│ tool (Proj 3) │   │   users, groups, apps│   (Project 2)    │ permission sets, accounts │
└───────────────┘   └──────────────────────┘                  └───────────────────────────┘
        ▲                                                                   │
        │              ┌───────────────────────────────┐                    │
        └──────────────│ Reconciliation job (Proj 4)   │◄───────────────────┘
                       │ HR vs Okta vs AWS vs Linux VM │   IAM users, access keys
                       └───────────────────────────────┘

 Ubuntu VirtualBox VM: Docker (midPoint, OpenLDAP, mock legacy app), local Linux accounts, cron
 AI assistant (Proj 6): answers from runbooks, drafts requests, never changes access on its own
```

## Prerequisites

You need:

- A computer that can run a VirtualBox VM with **4 vCPU, 8 GB RAM and 50 GB disk** (the labs were written on an Ubuntu desktop host).
- A free **Okta Integrator Free Plan** tenant.
- An **AWS account** with a **$5 budget alert** (the setup guide walks you through it before anything else).
- A **GitHub account**.
- Optional: an AI coding tool such as **Claude Code** or Codex. Every project includes notes on how AI was used and how its output was reviewed.

New to any of these? Start with the [beginner primers](docs/primers/README.md).

## How to use this repo

1. Fork or clone this repo.
2. Work through the [beginner primers](docs/primers/README.md) you need.
3. Follow [docs/00-lab-setup.md](docs/00-lab-setup.md) **completely**, including the AWS budget alert.
4. Copy `.env.example` to `.env` and fill in your own values. `.env` is ignored by git.
5. Work through the projects in order. Each project README follows the [same template](docs/project-template.md).

## Cost and safety

- Everything is free except AWS, which should stay under **$5/month**. Set the budget alert first.
- Use a **dedicated lab AWS account** if you can, never a work account.
- **Never commit secrets.** Tokens and keys live in `.env` (git-ignored) or AWS Secrets Manager / SSM Parameter Store. Turn on GitHub secret scanning and push protection for your fork.
- All people in the sample data are **fake**. Do not load real personal data into these labs.
- Scripts default to `DRY_RUN=true`. Read what a script will change before you let it change anything.
- Each project ends with a **cleanup** section. Run it when you're done.

## Skills covered

| Skill | Projects |
|-------|----------|
| Identity lifecycle: provisioning, access changes, deprovisioning | 1, 2 |
| Okta administration for workforce identity | 1, 2 |
| Access reviews, certifications, remediation, audit evidence | 3, 5 |
| Integrations and automated workflows | 1, 3, 4 |
| Finding and remediating unmanaged identities and shadow access | 4 |
| Customizing an IGA platform / building a homegrown IAM tool | 3, 5 |
| Troubleshooting access issues and writing runbooks | 2, 6 |
| Using AI coding tools to build secure IAM automation | All, 6 |

## Repository layout

```
iam-engineering-labs/
├── README.md                    you are here
├── docs/
│   ├── 00-lab-setup.md          accounts, budget alert, VM, sample data
│   ├── project-template.md      the template every project README follows
│   ├── glossary.md              IAM terms in plain English
│   └── primers/                 beginner foundations
├── data/                        fake HR data generator and sample HR file (no real people)
├── 01-okta-lifecycle/
├── 02-okta-aws-sso-scim/
├── 03-access-review/
├── 04-unmanaged-identities/
├── 05-midpoint-iga/
├── 06-ai-iam-assistant/
├── .env.example                 copy to .env, never commit .env
└── LICENSE                      MIT
```

## Later additions

- **Microsoft Entra ID track (Project 7):** mirror Projects 1 and 2 on the Entra ID free tier.

## Contributing

Found a step that didn't work, or a screenshot that's out of date? Open an issue or a pull request. Okta and AWS consoles change often, so corrections are very welcome.

## License

[MIT](LICENSE)
