# LSM6DSV16X official driver

`lsm6dsv16x_reg.c`, `lsm6dsv16x_reg.h` and `LICENSE` Copied from STMicroelectronics official repository, fixed submission `2808e5cd6b85f91b66758e1dd0faab5f043aba07`. The original download record is saved in `source.json`; The path of this record is the source path when downloading, not a build dependency.

- Driver source:https://github.com/STMicroelectronics/lsm6dsv16x-pid/tree/2808e5cd6b85f91b66758e1dd0faab5f043aba07
- SFLP configuration reference:https://github.com/STMicroelectronics/STMems_Standard_C_drivers/blob/master/lsm6dsv16x_STdC/examples/lsm6dsv16x_sensor_fusion.c

Board level SPI in `Core/Src/board.c`, sampling, FIFO parsing and recovery state machine in `Core/Src/imu.c`. Driver copyright and BSD-3-Clause license remain unchanged.

This project uses acceleration ±4g, angular velocity ±500dps, and acceleration/gyro/FIFO/SFLP are all 120Hz. 120Hz is the standard rate supported by the device, which can provide a newer attitude for the 50Hz master; it is not a direct application of the 30Hz of the routine. The first real-board debugging retains the ST default filter chain and does not add additional software low-pass that has not been measured.

The FIFO's gyroscope and quaternion records are updated with separate timestamps, without assuming that the two records are always adjacent. A maximum of 16 entries are fetched in each round, polling once every 1ms. If each necessary record has not been updated for more than 100ms, the ready will be cancelled, and it will be automatically reconfigured after 1s; the first batch of data will wait up to 1.5s. Duplication of data values ​​is normal during quiescence, a freeze is only considered when there are no new FIFO records. SPI failures, FIFO overflows, incorrect device IDs, and software reset timeouts can all be diagnosed and retried.

The quaternion follows the x/y/z half-precision floating point of SFLP, w takes the non-negative square root according to the official routine and the main control agreement, and does not perform the second installation attitude rotation. Reject records with NaN/Inf and x²+y²+z² > 1.02. Slight out-of-bounds caused by half-precision rounding are allowed, and the master completes the normalization. If a valid unit attitude that has been read from the FIFO is exactly three positive zeros, x is encoded as IEEE-754 negative zeros `0x8000`(the value is still zero), to prevent the master from mistaking the legal unit posture as a six-byte "not ready" flag with all zeros. The output is still all zeros when the power is not ready, times out or fails.

This module currently passes the register/FIFO simulation test on the computer; it has not yet been connected to a real board to verify sensor configuration, noise, installation orientation, timing or temperature drift.

`imu_get_snapshot()` Each read will be read independently. `board_millis()` Check sample age. Data older than 100ms will be returned even if a busy bus suspends acquisition polling `ready=0`, `error=STALE` and all-zero gyro/quaternion; at this time `configured` It still means that the register has been configured, the diagnostic count and timestamp remain unchanged, and the recovery operation will be performed by the next `imu_poll()` Execute.
