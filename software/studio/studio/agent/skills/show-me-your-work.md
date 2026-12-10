# show-me-your-work (Append-Only Verification Ledger)

Maintain a strict, truthful audit trail in `decisions.tsv` (`ts | phase | skill | decision | evidence | status | supersedes`).

## Rules
1. Log every non-trivial decision fork, diagnostic finding, `dom_act`, hardware test, and verification result via `ledger_append`.
2. **Append-only**: Never delete or rewrite history. If an earlier decision is wrong or retried, emit a new row with `supersedes=<prior_row_id>`.
3. End every run with `ledger_audit` so the reviewer can inspect exact evidence pointers.
