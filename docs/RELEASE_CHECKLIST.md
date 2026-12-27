# Release checklist

## Automated gate

- [ ] \`python -m unittest discover -s tests -v\` passes.
- [ ] \`python -m compileall -q app scripts funpay-cardinal\` passes.
- [ ] \`node --check app.js\` passes.
- [ ] \`node --test tests/storefront-smoke.mjs\` passes.
- [ ] CI runs the same checks on every pull request.
- [ ] \`python scripts/check_single_runtime.py\` reports no duplicate runtime.
- [ ] No secrets, cookies, tokens, local \`.env\`, or generated customer data are
  tracked by Git.

## Runtime selection and 409 prevention

- [ ] Choose exactly one runtime for the FunPay account and Telegram bot:
  Cardinal with its bridge, or the root Commerce OS worker.
- [ ] Stop any existing copy before starting the selected runtime.
- [ ] Run \`python scripts/check_single_runtime.py\` before and after deployment.
- [ ] If Telegram returns HTTP 409 / \`Conflict: terminated by other getUpdates\`,
  stop the second poller, then restart one selected runtime only. Do not work
  around 409 by running more copies.
- [ ] The Cardinal bridge is installed in Cardinal's \`plugins/\` directory and
  its log contains \`Commerce OS Cardinal bridge enabled\`.
- [ ] The root worker's single-instance lock uses the same \`DATA_DIR\` as its
  inventory and ledger.

## Functional staging gate

- [ ] Service starts with a clean \`DATA_DIR\` and fails clearly when required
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
- [ ] Run one minimal-value staging order with non-production inventory.

## Packaging, backup, and recovery gate

- [ ] \`.env.example\` documents all required settings without real values.
- [ ] Docker/Windows launch instructions are tested on a clean machine.
- [ ] Before an update, back up the persistent inventory and order ledger.
- [ ] Verify the backup archive can be listed and restored to a temporary volume.
- [ ] Keep at least one known-good release commit for rollback.
- [ ] Inspect recent logs for errors without copying secrets into chat or Issues.
- [ ] Release notes list known limitations, FunPay credential requirements, and
  rollback steps.
