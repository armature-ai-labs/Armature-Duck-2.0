# IMU Setup in Studio (before policy training)

The walking policy was trained with a level trunk at HOME and the IMU fixed rigidly to the trunk. If the real IMU reads even a few degrees off at HOME, the policy thinks it is falling and over-corrects. On 2026-10-12, an 8.5 degree mounting error made the policy fall within seconds. Training randomizes small random mounting errors (up to 6 degrees), but never a fixed bias. The target is therefore **under 1 degree of leftover error at HOME**.

Open Studio, go to **IMU**, and follow the four steps on the **IMU Setup** rail.

## Step 1: Where is the IMU board?

Studio splits the mount into three parts, the way flight-controller software does (PX4 board rotation plus fine offsets):

- **Chip on board:** fixed for each board revision, and Studio knows it.
  - **IMU_TO_DXL v1.0A:** the LSM6DSV16X sits rotated 180 degrees about the board normal compared with the first board. This is confirmed from both boards' STEP files (U2 placement). With the upstream default mount, a v1.0A board reads gravity as pointing up, so robotd sees the duck as upside down.
  - **First IMU_TO_DXL board:** same chip axes as the upstream reference.
  - **Other:** Studio cannot predict the axes; the tip check and the calibration decide.
- **Board in the duck:** pick it on the drawing using two choices:
  - **Chip side faces:** the direction the side with the parts looks toward.
  - **Connector edge points:** the direction from the board's middle toward the edge with the bus plugs.
  
  That gives 24 possible placements. The board may sit anywhere on the trunk, underneath included. Only its orientation matters, and it must be rigidly fixed to the trunk, not to a hip bracket or the head.
- **Small trim:** a few degrees, measured in Step 2.

**Photos:**
- Add up to 4 photos: the whole duck from the side with the board visible, and a close-up showing the chip side and the connector edge.
- Studio shrinks them in the browser and stores them **on the duck only**, in `/var/lib/microduck-studio/imu-photos/`.
- **Ask Claude to check** sends them to the AI connection set in Settings → AI (it needs a model that can read images; Claude can). Claude returns which way the chip side faces, which way the connector edge points, and whether the board looks fixed rigidly to the trunk.
- The verdict is advisory, and you confirm it.
- A Claude session with SSH access to the duck can read the same photo files.

**Tip check (the ground truth):**
1. Hold the duck upright for 2 seconds.
2. Tip the beak down 15 to 30 degrees and hold for a second.

Studio measures how the board really sits and tells you whether it matches your pick. **Detect by tipping** fills the picker from the same measurement.

While a placement is picked, the 3D view shows two ducks: robotd's current mount, and your pick. If the pick is right, the right-hand duck stands upright.

## Step 2: Calibrate

- **No verified mount yet** (commissioning): support the duck and use the Upright and Forward-Lean steps, then save in Step 3.
- **Duck can stand:** use **Standing Calibration** (still, then tilt forward, back, left and right).

Studio now computes the trunk's **real lean from the live joint angles**, assuming both soles are flat on the floor. It uses orientation-only kinematics generated from the training MJCF by `tools/gen_imu_home_kinematics.py`, which match MuJoCo to within 0.0001 degrees. Only the remainder is treated as IMU error. Before this change, any knee sag was baked into the IMU mount.

The bubble level shows the leftover error live; the inner circle is 1 degree. Results now also say whether the measured orientation matches the Step 1 placement. This replaces the old "heading changed by 180 degrees" warning, which looked like an error.

## Step 3: Save to robotd

- Ducks that support in-place verification save with **Verify & Save Mount** on the Step 2 result.
- Otherwise use **Write to robotd** here. It runs the same commit as Onboarding Step 3: robotd restarts in about 20 seconds and releases torque first, so support the duck.

## Step 4: Ready for policy

Stand the duck at HOME on a flat floor, hands off, for 30 seconds. The test passes when:

- leftover error is under 1 degree;
- the gyro is quiet (mean under 0.02 rad/s, p95 under 0.06 rad/s);
- the gravity reading never jumps more than 2 degrees between frames.

The header then shows **Policy: Ready**. Ready means three things together: robotd verified the mount, the test passed on that exact mount, and the drift watch has not flagged anything since.

**Drift watch:** every time the duck stands still at HOME, Studio quietly re-measures the leftover error and logs it to `imu-drift.jsonl`. Above 1.5 degrees it shows a banner, for example after a fall or a knock to the board. It never changes the calibration on its own.

Before training, record the mount quaternion, the leftover error and the date in the build log.

## Files on the duck

All files are in `/var/lib/microduck-studio/`:

| File | What |
|---|---|
| `imu-setup.json` | Board, placement, photo verdict, tip result |
| `imu-photos/` | Uploaded photos (JPEG or PNG) |
| `imu-acceptance.json` | Last acceptance test with its statistics |
| `imu-drift.jsonl` | Drift watch history (last 300 checks) |
