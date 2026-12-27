# Tasks

| ID | Название | Приоритет | Исполнитель | Статус | Зависимости | Критерии приёмки |
|---|---|---|---|---|---|---|
| FCO-001 | Bootstrap документации | high | agent | IN_PROGRESS | — | Документы из ТЗ созданы и доступны обоим владельцам |
| FCO-002 | Определить стек и команды CI | high | agent | REVIEW | FCO-001 | Стек зафиксирован, CI workflow добавлен и проверяет Python и текущий MVP |
| FCO-003 | Настроить branch protection | high | owner-1 | BACKLOG | FCO-002 | Определить стек и команды CI | high | agent | REVIEW | FCO-001 | Стек зафиксирован, CI workflow добавлен и проверяет Python и текущий MVP |

Статусы: BACKLOG, TODO, IN_PROGRESS, REVIEW, BLOCKED, TESTING, DONE.
| FCO-004 | Создать backend scaffold | high | agent | TODO | FCO-002 | FastAPI app, health endpoint, config, tests и первая миграция |

