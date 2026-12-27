# Project Context

FunPay Commerce OS is a shared commercial and technical project for two equal owners.

## Current state

The repository contains a browser storefront MVP, Python integration services, and a FunPay Cardinal integration component. The storefront supports catalog filters, demo order creation, operational metrics, and local browser persistence. The production FastAPI backend, PostgreSQL persistence, authentication, and marketplace adapter layer are planned in FCO-004.

## Repository

- Canonical repository: `valentinovgpt/FP-Bussines`
- Default branch: `main`
- Development flow: task branch, Pull Request, review, merge
- Runtime secrets: external environment or protected GitHub Secrets

## Current milestones

- FCO-001 bootstrap documentation is ready for review.
- FCO-002 defines the backend stack and validates current Python and frontend sources in CI.
- FCO-003 will protect `main` and require CI checks.
- FCO-004 will add the FastAPI backend scaffold.

The full product scope is defined in `docs/TECHNICAL_SPECIFICATION.md`. Shared coordination rules are in `docs/COLLABORATION.md` and `docs/AGENT_COORDINATION.md`.
