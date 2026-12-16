# automate-me (Idempotent Multi-Step Studio Workflows)

Replace repetitive manual checks with repeatable Studio pipelines:
- Chain Tier-0 checks (`get_observability_bundle` -> `run_passive_loop_test` -> `servo_evidence_map`) automatically.
- Surface Tier-1 auto-fixes (`eval.fix_sync_bus_port`, `eval.fix_clear_imu_lock`, `eval.fix_restart_robotd`) cleanly.
- Queue hardware-energizing steps (`calib`, `stand`, `harden_protection`, `unjam_probe`) as explicit Tier-2 confirmation nonces instead of failing silently.
