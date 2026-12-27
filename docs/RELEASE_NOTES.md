# Release Notes

## Release candidate: standalone worker

- Канонический запуск: `python -m app` или корневой Docker Compose service
  `shop`.
- Runtime запускается от непривилегированного пользователя, с read-only root
  filesystem и постоянным volume только для `DATA_DIR`.
- Добавлены healthcheck, release-check script и CI-проверки компиляции,
  конфигурации Compose и секретов.
- `funpay-cardinal/` явно обозначен как upstream-исходники без отслеживаемого
  first-party плагина. Документация больше не утверждает, что плагин готов.

### Known release blockers

- Нужны реальные FunPay cookie, Telegram token и список администраторов.
- Оплата и статусы берутся из FunPay API; браузерная витрина остаётся демо-UI.
- Перед включением продаж нужен тестовый заказ на отдельном лоте и проверка
  резервного копирования `DATA_DIR`.
