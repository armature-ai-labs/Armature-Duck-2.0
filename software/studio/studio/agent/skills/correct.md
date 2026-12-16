# correct (Convert Recurring Issues Into Permanent Guards)

Whenever a manual workaround or incident recurs:
1. Classify the root cause deterministically in `studio/eval_map.py` (`ERROR_CATALOG`) or `studio/servo_safety.py` (`build_evidence_map`).
2. Surface the blocker + 1-click fix (`remediate_control_drift`, `harden_protection`) in `#/eval` and `pstack_engine` so future operators/agents catch it at Stage 1..4 automatically.
3. Log the guardrail in `decisions.tsv` (`skill=correct`).
