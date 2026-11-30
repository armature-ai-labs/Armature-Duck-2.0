# A7Z low temperature frequency limit repair

Applicable: Cubie A7Z, core `5.15.147-21-a733`.

Now use the board level device tree to change the first CPU trip to `active`, leaving only one
`passive` trip, resulting in `power_allocator` Power is always distributed even at low temperatures. Large core idle,
When the requested power is zero, zero power is allocated even if the budget is sufficient, thus limiting the maximum frequency to
416 MHz. Raw perf evidence in native `../control/evidence/thermal-perf-20261106.txt`.

This fix will only `cpul_thermal_zone` and `cpub_thermal_zone` The governor is changed to
comes with the kernel `step_wise`. Retain fan binding, 60°C active/passive trip, 2°C hysteresis,
110°C critical trip and temperature control enabled; do not write frequency, cooling state or simulated temperature.
Other thermal zones maintain their original policies.

The script is positioned by zone type and verifies model, core, trip and CPU cooling bindings.
The original policy is saved when applied for the first time; the previous policy is restored when writing or low-temperature release verification fails.
systemd oneshot is applied at boot, and the kernel continues to perform temperature control during operation.

Local test:

```sh
cd radxa-cubie-a7z/thermal
python3 -m unittest -v test_thermal_policy
sh -n install.sh
```

Place these three running files in the same directory on the board end and install them:

```sh
sudo sh install.sh
python3 /usr/local/lib/cubie-thermal-policy/thermal_policy.py --check
```

Fall back to the policy before first application:

```sh
sudo systemctl disable --now cubie-thermal-policy.service
sudo python3 /usr/local/lib/cubie-thermal-policy/thermal_policy.py --restore
```

Rolling back will restore the original version with low temperature frequency limitation problem. `power_allocator`. This fix does not require reboots or changes
robotd, Studio, serial port, servo or calibration configuration; boot persistence must be verified during subsequent actual restarts.

## 2026-11-06 Board side verification

- The local machine and the board end each execute the same set of 9 tests, and all pass; the deployment script SHA-256 is consistent with the local machine.
- Service `cubie-thermal-policy.service` Enabled, execution result success, both CPU zones are `step_wise`.
- A total of 150 passive sampling times in 30 seconds: CPU cooling is both 0, and the maximum allowable frequency of the two groups is always equal to the upper limit of their respective hardware; the instantaneous frequency still changes normally with the load.
- Confirmed `robotd --read-only` Under the condition of CPU6/7, a time-limited 15-second load test was performed; the large core reached 2002 MHz and the maximum temperature was 63.86°C.
- After exceeding 60°C, frequency limiting samples actually occurred 24 times, and the upper limit dropped to 1716–1950 MHz; after the load ended, it dropped to 40.796°C, the upper limit returned to 2002 MHz, cooling returned to 0, and all load processes exited.
- The temperature control enabled, 60°C trip and 110°C critical configuration readback of the two CPU zones maintains the original values. No actual temperature rise to 110°C was performed, and the device was not restarted for verification.

Local evidence:`../control/evidence/thermal-fix-idle-20261106.json`,
`thermal-fix-load-20261106.json` and `thermal-fix-20261106.summary.json`.
