# Tasks

| ID | Название | Приоритет | Исполнитель | Статус | Зависимости | Критерии приёмки |
|---|---|---|---|---|---|---|
| FCO-001 | Bootstrap документации | high | agent | DONE | — | Документы из ТЗ созданы и доступны обоим владельцам |
| FCO-002 | Определить стек и команды CI | high | agent | DONE | FCO-001 | CI запускает compile, lint, tests и runtime contract checks |
| FCO-003 | Настроить branch protection | high | owners | TODO | FCO-002 | `main` защищена, PR и CI обязательны |
| FCO-004 | Рабочий backend foundation | high | agent | REVIEW | FCO-002 | API, SQLite ledger, inventory reservation, retries, degraded startup и tests готовы |
| FCO-005 | Staging smoke FunPay/Telegram | high | owners | BLOCKED | FCO-004 | Проверены order, duplicate event, failed delivery/retry, restart persistence |
| FCO-006 | Production payment provider | high | owners | TODO | FCO-004 | Подтверждённый payment/FunPay event provider подключён к order creation |
| FCO-007 | Backup and recovery | high | agent | REVIEW | FCO-004 | ZIP backup с SQLite online snapshot, безопасный restore и recovery drill с логом |

Статусы: BACKLOG, TODO, IN_PROGRESS, REVIEW, BLOCKED, TESTING, DONE.

FCO-007 implementation:
`python scripts/backup_restore.py backup --data-dir data --output backups/fco.zip`
creates a validated archive. Restore with
`python scripts/backup_restore.py restore --archive backups/fco.zip --target-dir recovery/data`.
