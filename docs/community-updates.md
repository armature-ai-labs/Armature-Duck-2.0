# Community updates and intelligence

**Recording time**: 2026-08-31
**Data source**:X (read public posts through logged-in session), GitHub API, public media reports

> ⚠️ This document distinguishes**Verifiable facts**with**Unconfirmed rumors**. Everything marked 🔴 is second-hand information.
> Do not make decisions based on this.

---

## 1. Timeline

| Date | Event |
|---|---|
| 2026-08-27 | Pollen Robotics × Hugging Face releases Microduck, $399 available for pre-order |
| 2026-08-27 | Software stack (Rust runtime + RL training) open sourced with Apache-2.0 |
| 2026-08-30 | The community began to request STEP files, 3D printing source files, and power board schematics on GitHub |
| 2026-08-31 | Thomas Wolf: *"Microduck reached the Shopify UI limit"* |
| **2026 Before Christmas** | **First batch of shipments (North America/Europe/UK)** |

> 📌 **Key premise: As of 2026-08-31, there are no physical objects on the market.**
> So currently all public "teardowns" are**Software and specification-based reasoning**, not physical disassembly.

---

## 2. Popularity data (verifiable)

### Official release push

| Account number | Like | Browse |
|---|---|---|
| [@ClementDelangue](https://x.com/ClementDelangue/status/2092931447644442635)(HF CEO) | 11,974 | 4.49 million |
| [@Thom_Wolf](https://x.com/Thom_Wolf/status/2092923071829049592)(HF Co-Founder) | 7,833 | 2.56 million |
| [@pollenrobotics](https://x.com/pollenrobotics/status/2092915032052879425) | 4,761 | 1.56 million |

### GitHub repository growth

| Repository | 2026-08-28 | 2026-08-31 |
|---|---|---|
| `pollen-robotics/microduck` | 938 ★ / 87 fork | **3,508 ★ / 418 fork** |
| `pollen-robotics/microduck_rl` | 280 ★ / 33 fork | **876 ★ / 152 fork** |

About 3.7 times in three days.

### Sales

- 🔴 "Sales exceeded 1 million US dollars in 7 hours" - from [@DataChaz](https://x.com/DataChaz/status/2094028777634533518)(826 likes),
  **Unofficial data, not confirmed by Pollen**
- ✅ Thomas Wolf himself posted on 8/31: *"Microduck reached the Shopify UI limit"* ——The sales volume is confirmed from the side.
- 🔴 There is a Chinese account saying "2.6 million US dollars in 24 hours, an average of 4 seconds per unit",**This account is also promoting meme coins and has low credibility.**

---

## 3. ⭐ External verification: Others independently come to the same master conclusion

2026-08-31, [@tspy](https://x.com/tspy/status/2094249218735300630) Posted "Microduck Physical Architecture Teardown" (169 likes):

> Actuator 15 × Dynamixel XL330 · Master **Radxa ZERO 3W / Rockchip RK3566** ·
> 1 GB RAM + 32 GB · Dual 6-axis IMU · 8×8 multi-area ToF LiDAR · Forward-facing wide-angle camera ·
> 2× NFC antenna · Battery NP-F550 · Control frequency 50 Hz

**With this repository [Hardware Solution Reverse](hardware-teardown.md) The conclusion is completely consistent**, including the most critical
**Radxa Zero 3W** This one. Two independent paths lead to the same answer.

In the same discussion, @tspy also agreed with the conclusion of this repository when answering the cost question:
> **"The cost seems to be higher than purchasing directly"**

### The depth of this repository is different from that of the community analysis

| level | Community public analysis | This repository |
|---|---|---|
| Specification List | ✅ | ✅ |
| Main control model | ✅ | ✅ |
| **Bus electrical layer and protocols** | ❌ | ✅ TTL Half Duplex 1 Mbps, Protocol V2 |
| **Chip I2C address** | ❌ | ✅ codec 0x18 / ToF 0x29 / BMI088 0x19 |
| **IMU data block layout** | ❌ | ✅ Register 124, 12 bytes, byte by byte |
| **Assembly Geometry** | ❌ | ✅ Exploded View + CAD Assembly |
| **Fasteners** | ❌ | ✅ M2 system, hole scanning and reverse thrust |

---

## 4. What the community has made (within 4 days of release)

All verifiable public items:

| Author | Content | Reaction |
|---|---|---|
| [@onusoz](https://x.com/onusoz/status/2093763495846441348) | Train a small LLM with 1.3 million parameters to output emotion labels, and then use **Rust Synthesizer**Programmatically generate R2D2 style sound effects and run them in the browser | 543 ♥ |
| [@Thom_Wolf](https://x.com/Thom_Wolf/status/2092959363992326236) | vibe-code integrates image detection to allow robots to**Tracking Laser Pointer** | 3,065 ♥ |
| [@cdngdev](https://x.com/cdngdev/status/2093721082582933639) | Train it to play the game "Find a needle among 5 million hays" | 852 ♥ |
| Anonymous | Training**Somersault**(forwarded by Clem) | 3,714 ♥ |
| [@__Rhodium__](https://x.com/__Rhodium__/status/2093404140454265205) | Training**Breakdancing** | 610 ♥ |

> It shows that the playability of this platform and the threshold for secondary development are indeed low - they were all built within a few days after getting the software stack.

---

## 5. What the community on GitHub is asking for

| Issue | Appeal | Official reply |
|---|---|---|
| [#175](https://github.com/pollen-robotics/microduck/issues/175) | **STEP file** —— STL has no line information, the surface is rendered into polygon blocks | ❌ None |
| [#173](https://github.com/pollen-robotics/microduck/issues/173) | **3D printing source file** | ❌ None |
| [#174](https://github.com/pollen-robotics/microduck/issues/174) | Can the battery be charged in situ + **Is the power board schematic included in the open source plan?** | ❌ None |

Checked nearly 10 issues,**None of the Pollen members replied.**, but the repository is still being updated daily (the dev version is still being released on 8/30).

**Official position**(Original report by CNX Software):
> *"Pollen Robotics told the press not to refer to the robot as
> 'open-source hardware' **(for now)**."*

What the official rejects is "open source hardware"**Label**, does not mean that not a single board has been released——
**The HAT board is actually completely open source**([`elec_RPI_Robot_HAT`](https://github.com/pollen-robotics/elec_RPI_Robot_HAT),
Apache-2.0). What has not been made public is `imu_to_dxl` Board, editable mechanical CAD and complete machine BOM.
"(for now)" leaves a hole, no timetable.

> Errata 2026-09-03: The previous summary here was incorrect and has been corrected.

---

## 6. ⚠️ Noise and Risk

### meme coin popularity

`$microduck`, `$MACRODUCK`, `$Microdino` Wait for the tokens to ride on this wave of popularity.
A considerable proportion of the search results are token promotions.**Has nothing to do with the project itself**.

### 🔴 "Microdino"—— Not recommended to contact

X on [@davidfeldt](https://x.com/davidfeldt/status/2093491570867884322) claimed to have done
"Same specification" Microdino (550 likes). View its reply area:

- Accused by multiple people of being a scam:*"Carefull this guys is scamer"*, *"Scam"*
- Someone asked:*"Why did you scrap the first token and mint another one?"*
- Asked *"does it have the full CAD design?"* When, the answer is vague:*"You can generate the CAD after"*
- Asked if there is a sim2real model:*"Not yet but soon!"*
- Someone posted the $Microdino contract address directly in the reply area.

**Conclusion: It is not a credible open source hardware project, and this repository does not quote any of its contents.**

### 🔴 Unconfirmed rumors

- "Nvidia acquires Hugging Face for US$12.9 billion" - Posted by a meme currency promotion account,**No reliable source**
- "It takes about 10 months to purchase on behalf of Japan" - a single netizen's statement, unconfirmed

---

## 7. Significance to this project

1. **The reverse conclusion is independently verified by external parties** —— Radxa Zero 3W This most critical judgment was independently confirmed by others
2. **There is no physical product on the market, and the analysis in this repository is at the forefront of public information.** - one level deeper than the community spec list
3. **What the community is asking for (STEP, print source files, schematics) is exactly what this repository is doing.** ——
   The target audience clearly exists
4. **You need to be wary of fake open source projects that are gaining popularity** —— This repository insists on marking the source of evidence for each conclusion.
   Distinguish from
