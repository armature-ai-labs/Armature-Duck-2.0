# HD1910M servo test tool (feetech-HD1910M-tester)

Feetech HD1910M serial port servo (FT-SCS protocol) test tool based on Rust implementation,
Covers all readable and writable registers of the official memory table: ID/baud rate setting, position/speed/current three-loop PID,
Torque and force control, operating mode, protection parameters, angle limit and zero calibration (0x0B), EPROM latch, real-time monitoring, etc.

## Quick start

```bash
cargo build
./target/debug/hd1910-tester scan      # Scan servo (with progress bar)
./target/debug/hd1910-tester dump      # Read the entire memory table
./target/debug/hd1910-tester monitor   # Real-time monitoring feedback
./target/debug/hd1910-tester --help    # All commands
```

## Documentation

For the complete Chinese teaching manual (protocol explanation + Rust knowledge points + experimental tutorial), see **[TUTORIAL.md](TUTORIAL.md)**.

## Two accompanying Feetech specifications

| File | What is | Relationship with Duck |
|---|---|---|
| [`HD-1910-C001-serial-specification-20260907.pdf`](HD-1910-C001-serial-specification-20260907.pdf) | **Servo used in this project**. 4–8.4 V, reduction ratio 1:320, locked rotor 15 kg·cm @7.4 V. The overvoltage protection threshold is 10 V and the undervoltage is 4 V, so the 2S battery is fully charged at 8.4 V within the range. | ✅ 15 whole ducks are made of it |
| [`HL-2915-C002-serial-specification-20260227.pdf`](HL-2915-C002-serial-specification-20260227.pdf) | Another Feetech servo.**9–14 V (3S battery)**, 22.5 g, reduction ratio 1:320 | ⚠️ **Not used in this project, for reference only**. The voltage is not compatible with Duck's 2S battery. You can check it if you want to switch to the 3S solution. |

Both copies are original specifications issued by Feetech, and the specifications have not been changed a word.**The contact’s name and mobile phone number/WeChat have been erased**
(The original prints the contact information of the sales individual and is not suitable for hanging in a public repository); the HD-1910 copy uses the official version with the company's landline as the contact information.
To contact Feetechgo official website [www.feetech.cn](https://www.feetech.cn) or company phone number 0755-89335266.

Feetech’s protocol manual, memory table and other official website public information are in the repository [`docs/feetech-reference/`](../../docs/feetech-reference/).

## Test

```bash
cargo test    # Protocol layer/Memory surface unit testing (no hardware required)
```
