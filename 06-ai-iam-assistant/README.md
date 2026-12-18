# Project 6: Runbooks and an AI IAM helpdesk assistant

**Status:** 🚧 planned
**Time:** ~8 hours   **Cost:** A few cents of Claude API usage
**Primers needed:** Python basics, Using AI coding tools safely

## Goal and IAM concept

Turn the troubleshooting guides from earlier projects into runbooks, then build an assistant that answers IAM questions from those runbooks and drafts access requests for a human to approve. It never changes access on its own.

**Concepts taught:** knowledge management, self-service, and guardrails for AI in identity: read-only by default, human approval for changes, no secrets in prompts, logging.

## Prerequisites

Projects 1 to 4, for the runbook material; an Anthropic API key in `.env`.

## What you'll build

- 6 to 8 runbooks: MFA reset, locked account, SSO error, missing app tile, SCIM failure, access request
- An assistant using the Claude API that answers only from the runbooks and cites them
- An access request draft that becomes a ticket, never a direct change
- Optional: host it on Lambda behind API Gateway

## Deliverables

- The runbooks and the assistant
- A guardrails write-up
- A summary of how AI coding tools helped build Projects 1 to 5, what they got wrong, and how it was caught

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

- Where does AI help IAM operations, and where must it not act alone?
- How have you used AI coding tools, and how do you keep that automation secure?
- How do you review AI-written automation before it touches access?

## AI-assisted build notes

_Prompts used, what the AI got wrong, and what was reviewed and changed will be recorded here._
