# verify (Post-Action Evidence Gate)

Never claim an operation succeeded from intent alone:
1. Re-read `get_pipeline_status` / `inspect_eval_map` / `dom_describe` after any mutation.
2. Quote exact observed metrics (`15/15 Online`, `unload=44`, `overall_status=ok`, `missed=0`, `calibrated=true`).
3. If an expected delta did not occur (e.g. `overload_torque` staying `255` on HD1910M v3.46, or `pos` delta `0` on nudge), report the exact hardware readback truthfully.
