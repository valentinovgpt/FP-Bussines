# Release checklist

## Automated gate

- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] `python -m compileall -q app funpay-cardinal` passes.
- [ ] `node --check app.js` passes.
- [ ] CI runs the same checks on every pull request.
- [ ] No secrets, cookies, tokens, local `.env`, or generated customer data are
  tracked by Git.

## Functional staging gate

- [ ] Service starts with a clean `DATA_DIR` and fails clearly when required
  settings are absent.
- [ ] Admin-only Telegram commands work for the allow-list and are denied for
  other users.
- [ ] A paid FunPay order is delivered once, then recorded durably.
- [ ] Empty inventory produces a buyer-facing failure and an admin alert.
- [ ] A repeated FunPay event cannot consume or deliver the same item twice.
- [ ] Restarting the service preserves inventory and order state.
- [ ] The delivered artifact is not exposed in logs, URLs, or browser storage.
- [ ] The storefront does not display “paid” or “delivered” until the backend
  confirms that state.

## Packaging gate

- [ ] `.env.example` documents all required settings without real values.
- [ ] README contains clean-machine install, start, stop, backup, and recovery
  instructions.
- [ ] Docker/Windows launch instructions are tested on a clean machine.
- [ ] Release notes list known limitations, FunPay credential requirements, and
  rollback steps.
- [ ] The release commit and artifact checksums are recorded.
