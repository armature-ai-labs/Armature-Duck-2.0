# Hardware Bring-Up, Leakage & 24MHz 8CH Logic Analyzer Verification Guide

This guide provides a step-by-step, component-by-component and full Hardware-in-the-Loop (HIL) verification workflow for the Microduck / T Duck electronics:
- **Power & Battery Pickup**: `POGO_PIN_1V0A` + 2S Li-ion Battery (7.4 V nominal, 8.4 V max) + Rocker Switch + 5A Fuse
- **Passive Bus Hub**: `wire_hub_1V0A`
- **Bus IMU**: `imu_to_dxl_1V0A` (Slave ID `200` / `0xC8`)
- **Actuator Chains**: Left Leg (`20–24`), Right Leg (`10–14`), Head/Neck (`30–34`)
- **Host Controller**: `RPI Robot HAT` + `Radxa Zero 3W` (plus optional `VL53L5CX` ToF on `I2C3`)

> [!CAUTION]
> **Voltage Safety — Protect Your 24MHz 8CH Logic Analyzer!**
> Standard 24MHz 8CH FX2LP logic analyzers are rated for **3.3 V / 5.0 V digital logic only (5.5 V absolute maximum)**.
> - **NEVER** connect `Battery` or `VDD_BUS` (6.0–8.4 V) to any Logic Analyzer channel (`CH0–CH7`).
> - Measure `Battery`, `VDD_BUS`, `5V_IN`, and `3.3V` rails **only with your multimeter**.
> - Always connect **Logic Analyzer `GND`** to the board **`GND`** *before* connecting any signal probe.

---

## 1. Software Setup on macOS

For generic 24MHz 8CH USB logic analyzers (`fx2lafw` / Cypress FX2LP), install **sigrok-cli** (for automated captures & CLI decoding) and **PulseView** (for GUI waveform inspection):

```bash
# Install sigrok-cli via Homebrew
brew install sigrok-cli

# Verify your 24MHz 8CH analyzer is detected when plugged into USB
sigrok-cli --scan
```

For GUI waveform viewing, download **PulseView** for macOS from [sigrok.org/wiki/Downloads](https://sigrok.org/wiki/Downloads) (or use Saleae Logic 2 if your hardware uses a Saleae-compatible VID/PID).

### Recommended Logic Analyzer Settings
- **Sample Rate**: `12 MHz` (or `24 MHz` when probing SWD + 1 Mbps UART simultaneously). `DXL_BUS` runs at `1 Mbps` (1 µs/bit); 12 MHz gives 12 samples per bit for reliable framing.
- **UART Decoder**: `1,000,000 baud`, `8N1`, idle high, LSB first.
- **I2C Decoder** (Stage 4/5): `400 kHz` Fast-Mode (`SCL` + `SDA`).

---

## 2. 8-Channel Logic Analyzer Probe Map

| LA Channel | Signal Name | Physical Probe Point | Logic Level | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **GND** | `GND` | `wire_hub_1V0A` J1.1 / J2.1 / J3.3 | 0 V | Common ground reference (connect first) |
| **CH0** | `DXL_BUS` | `wire_hub_1V0A` J1.3 / J2.3 / J3.1 | 3.3 V / 5 V TTL | 1 Mbps half-duplex bus (`sync_read`, ID 200, servos) |
| **CH1** | `IMU_UART_TX` | `imu_to_dxl_1V0A` J3 Pin 5 | 3.3 V TTL | STM32G031 internal UART TX debug |
| **CH2** | `IMU_UART_RX` | `imu_to_dxl_1V0A` J3 Pin 4 | 3.3 V TTL | STM32G031 internal UART RX debug |
| **CH3** | `SWDIO` | `imu_to_dxl_1V0A` J3 Pin 3 | 3.3 V TTL | ST-Link SWD data (if debugger attached) |
| **CH4** | `SWCLK` | `imu_to_dxl_1V0A` J3 Pin 2 | 3.3 V TTL | ST-Link SWD clock (if debugger attached) |
| **CH5** | `HAT_UART2_TX` | Radxa/HAT 40-pin Pin 8 | 3.3 V TTL | Host TX into 74LVC half-duplex transceiver |
| **CH6** | `HAT_UART2_RX` | Radxa/HAT 40-pin Pin 10 | 3.3 V TTL | Host RX from 74LVC half-duplex transceiver |
| **CH7** | `I2C3_SCL` | HAT Qwiic J5–J8 Pin 4 (Yellow) | 3.3 V | VL53L5CX ToF clock (or swap to `SDA` Pin 3) |

---

## 3. Pinout Quick-Reference (Preventing Reversed Cables)

> [!WARNING]
> **Connector Pinout Orientation on `wire_hub_1V0A` and `imu_to_dxl_1V0A`**
> `wire_hub_1V0A` uses **two different pin orders** depending on connector family:
> - **1.2 mm connectors (`wire_hub` J1, J2 and `imu_to_dxl_1V0A` J2)**: `1 = GND`, `2 = VDD_BUS`, `3 = DXL_BUS` (straight 1-to-1 cable).
> - **2.0 mm connectors (`wire_hub` J3–J6 and `imu_to_dxl_1V0A` J1)**: `1 = DXL_BUS`, `2 = VDD_BUS`, `3 = GND`.

---

## 4. Stage-by-Stage Verification Procedure

### Stage 0 — Power-Off Continuity, Shorts & Leakage Baseline (Multimeter)
Perform **all** checks below with **no battery and no USB connected**:

1. **`POGO_PIN_1V0A` + Main Harness (`CBL-01`..`CBL-05`)**:
   - Resistance between `Battery (+)` and `GND (-)`: **$> 100\ \text{k}\Omega$** (open circuit with switch off; no short).
   - Verify 5A blade fuse continuity and rocker switch open/close behavior.
2. **`wire_hub_1V0A` (Bare Hub, Nothing Plugged In)**:
   - `VDD_BUS` (`CN1+` / all Pin 2s) to `GND` (`CN1-` / J1.1, J2.1, J3–J6.3): **Open / $> 1\ \text{M}\Omega$**.
   - `DXL_BUS` to `GND`: **Open / $> 1\ \text{M}\Omega$**.
   - `DXL_BUS` to `VDD_BUS`: **Open / $> 1\ \text{M}\Omega$**.
   - Continuity across all `DXL_BUS` pins (`J1.3`, `J2.3`, `J3.1`, `J4.1`, `J5.1`, `J6.1`): **$< 0.5\ \Omega$**.
   - Continuity across all `VDD_BUS` pins and `CN1 (+)`: **$< 0.5\ \Omega$**.
   - Continuity across all `GND` pins and `CN1 (-)`: **$< 0.5\ \Omega$**.
3. **`imu_to_dxl_1V0A` (Unplugged)**:
   - `VDD_BUS` to `GND`: **$> 10\ \text{k}\Omega$** (not shorted; TVS `D1` `SMF12A` not shorted).
   - `3.3V` (J3 Pin 6) to `GND` (J3 Pin 1): **$> 1\ \text{k}\Omega$** (no short on `HT7533-1` output, `STM32G031`, or `LSM6DSV16XTR`).
   - `DXL_BUS` to `GND`: **$> 10\ \text{k}\Omega$** (Zener `D2` `BZT52C5V1` not shorted).
   - `DXL_BUS` to `VDD_BUS`: **$> 100\ \text{k}\Omega$** (no high-voltage leakage path onto data line).
   - Verify `R6` (`0 Ω` series resistor on `imu_to_dxl_1V0A`) continuity to `U3` (`SN74LVC2G241`).

---

### Stage 1 — `wire_hub_1V0A` + Battery / Power Feed Isolation
1. Connect `POGO_PIN_1V0A` / Battery (or 7.4 V current-limited bench PSU at 500 mA limit) to `wire_hub_1V0A` `CN1` (`+` and `-`).
2. **Multimeter Current Check**: Put multimeter in **mA / µA** series mode on `CN1 (+)`.
   - Expected quiescent leakage on bare `wire_hub_1V0A`: **$0\ \mu\text{A}$** (any measurable current $> 10\ \mu\text{A}$ indicates PCB flux contamination or a faulty trace/connector).
3. **Multimeter Voltage Check**:
   - `VDD_BUS` (Pin 2 on `J1–J6`) to `GND`: **$6.6\ \text{V} – 8.4\ \text{V}$** (matches battery).
   - `DXL_BUS` to `GND` (floating): **$< 0.5\ \text{V}$** (must NOT float up toward `VDD_BUS`—if it does, there is a resistive leakage bridge between `VDD_BUS` and `DXL_BUS`).

---

### Stage 2 — `wire_hub_1V0A` + `imu_to_dxl_1V0A` Standalone
1. Power off. Connect `imu_to_dxl_1V0A` (`J2` or `J1`) to `wire_hub_1V0A` (`J2` or `J3`).
2. Power on `wire_hub_1V0A` with multimeter in **mA** series mode on `CN1 (+)`:
   - Expected `imu_to_dxl_1V0A` idle current: **~15–35 mA** (STM32G031 + LSM6DSV16XTR + HT7533-1). Over 100 mA or rapid heating indicates a short or reversed connector.
   - Check `imu_to_dxl_1V0A` J3 Pin 6 (`3.3V`): **$3.25\ \text{V} – 3.35\ \text{V}$**.
   - Check `DXL_BUS` idle voltage (no bus master attached yet): **~3.3 V** (via pull-up) and **never $> 5.1\ \text{V}$**.
3. Connect **FE-URT-2** (USB-to-TTL, GND + `DATA` only, or `J1` with `VDD` disconnected if powered by hub) to `wire_hub_1V0A` `J3`/`J4`.
4. Connect **Logic Analyzer**: `GND` -> `wire_hub` GND, `CH0` -> `DXL_BUS` (and optionally `CH1–CH4` to `imu_to_dxl_1V0A` J3).
5. Run the automated capture & conformance check:
   ```bash
   python3 repo/tools/imu200/bench_la.py capture --port /dev/cu.usbserial-XXXX --duration 3
   ```
   Or run `imu200.py` directly while capturing in PulseView:
   ```bash
   python3 repo/tools/imu200/imu200.py check --port /dev/cu.usbserial-XXXX
   ```
   - **Pass Criteria**: ID `200` (`0xC8`) responds to `PING` and `sync_read` (addr `56`, len `15`) with valid checksums, turnaround $< 6.0\ \text{ms}$, and zero framing/collision errors on `CH0`.

---

### Stage 3 — Individual Servo Chain Isolation
Test each limb branch **one at a time** on `wire_hub_1V0A` (with `imu_to_dxl_1V0A` connected or disconnected):
1. **Left Leg (`J3`, IDs `20–24`)** -> **Right Leg (`J4`, IDs `10–14`)** -> **Head/Neck (`J5`, IDs `30–34`)**.
2. For each branch:
   - Check idle current draw (typical ~20–40 mA per idle servo, so ~100–200 mA per 5-servo branch).
   - Capture `DXL_BUS` (`CH0`) while scanning IDs with `FE-URT-2` (`repo/tools/servo-web/server.py` or `feetech.py`).
   - **Check for Pull-Up Contention / `V_OL` Rise**: Each servo has a bus pull-up. In `imu_to_dxl_1V0A`, `R6` was changed from `150 Ω` to `0 Ω` specifically so low-level `V_OL` stays below `0.4 V` even with 15 servos in parallel. If packets fail only when all servos are plugged in, verify `V_OL` during an active packet.

---

### Stage 4 — `RPI Robot HAT` + `Radxa Zero 3W` Standalone
1. With **no servos** and **no `wire_hub_1V0A`** attached, power the `RPI Robot HAT` via `CBL-05` (XT30U).
2. **Multimeter Checks**:
   - HAT 40-pin Pins 2 & 4 (`5V_IN`): **$4.95\ \text{V} – 5.10\ \text{V}$**.
   - HAT Qwiic (`J5–J8` Pin 2): **$3.25\ \text{V} – 3.35\ \text{V}$**.
3. **Logic Analyzer Checks**:
   - `CH5` (`HAT_UART2_TX`, Pin 8), `CH6` (`HAT_UART2_RX`, Pin 10), `CH7` (`I2C3_SCL`, Qwiic Pin 4).
   - Confirm clean 3.3 V UART TX pulses when the Radxa polls the bus and clean 400 kHz I2C3 traffic to the `VL53L5CX` ToF sensor (`0x29` / `0x52`).

---

### Stage 5 — Full Integrated Hardware-in-the-Loop (HIL)
1. Connect `RPI Robot HAT` (`J13/J14`) -> `wire_hub_1V0A` (`J1`) via `CBL-07`.
2. Connect `imu_to_dxl_1V0A` (`J2`) + Left Leg (`J3`) + Right Leg (`J4`) + Head (`J5`).
3. Attach Logic Analyzer:
   - `CH0`: `DXL_BUS` (`wire_hub_1V0A`)
   - `CH5`: `HAT_UART2_TX`
   - `CH6`: `HAT_UART2_RX`
   - `CH7`: `I2C3_SCL`
4. Capture a 3–5 second trace at `12 MHz` while the Radxa runs the 50 Hz control loop (`sync_read` addr `56`, len `15`, IDs `[200, 20..24, 30..34, 10..14]`) and decode with:
   ```bash
   python3 repo/tools/imu200/bench_la.py decode-uart --input capture_uart.txt --expect-full-bus
   ```
5. **Pass Criteria**:
   - Every 20 ms tick (50 Hz) shows 1 `sync_read` (`0x82`) followed by 16 sequential status responses (`200`, `20–24`, `30–34`, `10–14`).
   - Total `sync_read` transaction time **$< 6.0\ \text{ms}$**.
   - Zero checksum errors, zero missing IDs, and clean direction turnaround between `HAT_UART2_TX` and `DXL_BUS`.
