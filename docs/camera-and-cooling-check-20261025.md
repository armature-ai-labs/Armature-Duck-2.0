# Camera and heat dissipation check

Date: 2026-10-25 (Tokyo time). Users want to continue making cameras, but at the same time they are worried about the heat of the motherboard. This read-only check does not start real camera collection, video viewing, stress testing or modify running services.

## Current actual measurement

Evidence: workspace artifacts/duck-camera-thermal-20261025/baseline.json, computer recording time 15:39, observation for about 8.24 seconds.

| Project | The result read this time |
| --- | --- |
| Current physical heat dissipation | The user then explicitly confirmed that no heat sink or fan has been installed; the ventilation of the shell, internal gaps and ambient temperature still need to be checked. |
| SoC temperature | Starting point 76.25°C, end point 73.333°C |
| GPU temperature | 72.777 → 72.222°C |
| Total busy ratio of all CPU cores | 6.97% |
| CPU frequency/maximum allowed frequency | 1.8 GHz both when reading, ondemand |
| Video configuration | media.source=test for /etc/robot/robotd.toml |
| mediad | active, automatic restart count 0, the window accounts for about 0.97% of a CPU core |
| ToF service | inactive |
| System passive thermal control trigger point | There are 75°C and 85°C in the configuration; the critical points are listed separately and cannot be used as daily operation targets. |

This is a short window and cannot be used to determine long-term temperature stability. Configuring it as a test source does not prove that the real camera is working. Current readings don't show the CPU being limited to the 408 MHz it was at the time of the past failure, but the temperature is closer to the thermal limit.

## The difference between historical issues and this time

[Trampling on pit records](../TROUBLESHOOTING.md)On 10-11/12, two independent phenomena were noted: the service started repeatedly when the camera/ToF was missing, and GStreamer scanning occupied the CPU; after stopping related services, the sealed body would still be so hot that it would slow down. The current window does not reproduce the previous high load. The user later confirmed that no heat sink or fan has been installed yet, so supplementing the heat dissipation is the prerequisite for the continuous testing of this camera; the shell ventilation and ambient temperature still need to be checked.

## Suggested order

1. **Verify the benefits of air circulation first.** Under the conditions of keeping the power supply, motherboard position and operating tasks as the same as possible, compare the original casing, opening the motherboard area casing, and external USB fan for air supply; disassembly and assembly are carried out after the power is turned off. Each group records the ambient temperature and the motherboard temperature/frequency for about 10 minutes, and does not draw conclusions based on the single lowest temperature.
2. **Formal heat dissipation is selected based on the structure.** Prioritize low-profile, lightweight heat sinks that fit the SoC and small fan solutions with clear air inlet/outlet paths. First check the HAT, CPU orientation, height inside the case, wiring harness and movement space, and then determine the size and fixing method. It is necessary to check the contacts and air ducts, and it cannot be directly determined to be valid by "installing a heat sink". The fan power supply and control method need to be checked according to the motherboard/HAT interface, and the motor cannot be driven directly by GPIO; the newly added mass and position are recorded in the duck file.
3. **Do another low-load verification of the real camera.** First confirm the sensor and actual frame, and then confirm the encoding path; starting from the lower frame rate gear supported by the existing service, gradually compare the CPU, temperature, frequency and control cycle of previewing off/on. The actual supported gears need to be checked with the currently installed version. You can switch directly to any resolution without first committing to it.
4. **Final decision on common patterns.** The video connection is established only when the page is opened/viewed, and the connection is released when exiting; whether the underlying collection is stopped and started on demand needs to be verified separately. Closing the browser connection does not mean that the media pipeline has stopped. Avoiding invalid collection, encoding or infinite retries when no one is watching and when hardware is lacking is a service policy to be implemented/verified.

The software gives priority to hardware H.264 encoding, and checks whether pixel format conversion, board end rotation, etc. are returned to the CPU. It has been recorded upstream that rotation/translation destroys zero-copy and significantly increases the load. This is only a follow-up check direction of the machine and cannot be used to conclude that the current installation version has this problem. Reference:[Microduck video recording](https://github.com/pollen-robotics/microduck/blob/main/docs/project/media-bringup.md), [Radxa ZERO 3W encoding capability](https://radxa.com/products/zeros/zero3w/).

## Completion criteria and delivery records

The goal is to continuously preview for about 10 minutes under the original control task, recording the real frame rate, temperature curve, thermal control status and handle/control cycle changes. You can start with an SoC lower than about 70°C as an engineering goal to leave a margin. This is not a manufacturer rated limit, nor is it a temperature that can be guaranteed before testing. After installing the fan, do another R3 recording/password comparison to check the actual impact of wind noise and installation vibration on the microphone, and then decide on the rotation speed and installation location.

No physical modifications to heat dissipation, real cameras, or on-demand media services have been completed this time. Subsequent software changes and mirroring/upgrades will be credited[Software General Ledger](software-features-and-upgrades.md)F09/F21; the hardware solution and test environment must also be recorded with the results.
