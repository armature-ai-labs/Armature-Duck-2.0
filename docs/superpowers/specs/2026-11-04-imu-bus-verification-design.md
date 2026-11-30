# Independent verification of ID200 mounting direction

The user requested that the fix be advanced based on the results of the comparison with KISSQY. This round only handles confirmed "ID200 is marked as verified but does not have independent upright/forward verification" and calibration correction instructions, and does not adjust the model, zero, range, ODR, filtering or MCU.

The original source is `0d0e3e0dc833a59549e936b07b6b654bbcace60a`, retain the complete quaternion collection of the current pairing. Studio source is `835551a`. Both are modified in independent working trees.

## Native Contract

- API43; After installation, the original client version difference is only recorded and does not deny service due to the version number.
- `calibration-status` increase `imu_verification_contract: "upright_nose_down_v1"`.
- Both bus and I²C use the latest accepted coordinate system of the sensor. `SensorReading`. Check the upright residual ≤5° for the candidate mount, and then obtain 5 valid readings within 20 seconds with at least 12° forward tilt and a forward error ≤20°; incorrect directions or timeouts will not be saved, and unloading/call cancellation will be terminated according to the existing logic.
- It is forbidden to save_verified directly after ID200 confirmation. The bus protocol binding is only written after successful verification. Failure must not change any calibration fields. Successful response retained `imu_check`, including upright/nose_down/residual_tilt_deg;`upright.imu_source` Must be an actual source.
- The latest raw readings passed to the verification are updated every complete acquisition cycle; no old readings are passed to the verification on any acquisition failure. When the bus has a sequence number, the same sequence number cannot be accumulated repeatedly in the forward verification; the general non-sequence number protocol still counts actual transactions that have passed the freshness threshold.
- IMU data processing and model input for run mode remain unchanged. The firmware, configuration, saved mount and servo calibration will remain intact until subsequent verification by the user.

## Studio Contract

- Keep HOME in place to stay still/lean forward. The coarse calibration results show pitch, roll, and total changes from the old orientation, and indicate that the reference attitude deviation is also folded into the mounting orientation; the solution math is not modified.
- Before saving, the latest calibration-status is required to clearly support the above contract; the old main program prompts that the API43 supporting main program needs to be installed. Do not use the old one and only confirm the save path.
- If verify is successful, you still need to check the response. `imu_check`: The source is consistent, the upright residual is within the threshold, the forward tilt angle reaches the threshold, and the direction error is within the threshold, then execute the existing readback/finish. Lack of proof does not allow independent verification to pass.
- Does not automatically initiate actions such as standing, leaning forward, and walking. To prepare for backup and rollback before installation, you need to close the model, confirm unloading, and retain all user calibrations and parameters.

## Boundary

Orientation verification cannot prove that the gait or falling to the ground and getting up have been repaired, nor can it independently identify the mechanical reference attitude error. After completing the software verification, the user only needs to perform a posture verification according to the page prompts, and then compare the sports performance separately. The SFLP initialization and chip-epoch protocols will not be changed for the time being.
