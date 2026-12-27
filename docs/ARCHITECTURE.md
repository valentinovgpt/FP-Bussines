# Architecture

## Current state

FunPay Commerce OS находится на этапе bootstrap. В репозитории пока отсутствует продуктовый код, поэтому фактическая runtime-архитектура, сервисы, границы модулей и инфраструктурные зависимости ещё не определены.

## Governance architecture

- GitHub repository `valentinovgpt/FP-Bussines` — единый источник кода, документации и истории.
- `main` — стабильная ветка.
- Feature- и fix-изменения проходят через Pull Requests.
- `docs/` хранит контекст, требования, решения, координацию и onboarding.
- GitHub Issues фиксируют задачи и критерии приёмки.

## Pending decisions

После появления продуктового кода владельцы должны согласовать технологический стек, доменные модули, API boundaries, database boundaries, deployment model и CI commands. Эти решения фиксируются в `docs/DECISIONS.md`.

## Change rule

Изменение архитектуры требует обновления этого документа, `docs/DECISIONS.md`, `docs/CHANGELOG.md` и связанной задачи.
