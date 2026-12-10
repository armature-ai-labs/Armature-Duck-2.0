# Electronic control purchase list (domestic/Taobao)

> **There are four lists and one printing instruction in the repository, each of which has its own business:**
>
> | Documentation | No matter what | No matter what |
> |---|---|---|
> | [BOM](../BOM.md) | **Summary list**: All materials, quantities (counted from MJCF's geom reference), cost magnitude, and unresolved gaps | Which one to buy and how to print? |
> | **Electronic control purchase list**(This is it) | Electrical controls**Which one to buy?**: Main control / camera / ToF / power supply / two PCBs / wires, Taobao real chain + pit avoidance | Quantity basis, mechanical parts |
> | [Machinery Procurement List](mechanical-shopping-list.md) | Mechanical parts**Which one to buy?**: Bearings/fasteners/consumables, Taobao real chain | Electrical controls |
> | [Quick Hardware Specs Check](hardware-specifications.md) | **Parameters**: Values that must be aligned on the interface, voltage, protocol, and software sides | Prices and stores |
> | [print/README](../print/README.md) | **Print entry**: Select version, material and quantity in CAD repository | Procurement |
>
> The assembly part number corresponds to the screw in [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom).


> **Snapshot time: 2026-09-04.** The price and sales volume will change, and the link may be invalid. Please check the price before placing an order.
> **Correction on 2026-10-12**: The conclusion of the main control configuration is changed to "1G or 2G without eMMC + microSD", and only official channels are recommended, see[Which configuration should I buy?](#which-configuration-should-i-buy).
> Mechanical parts (bearings/fasteners/consumables) see [Machinery Procurement List](mechanical-shopping-list.md).
>
> This list does not contain recommendation endorsements, it is just a record of search results. Store information (sales volume, years) is the displayed value at the time of crawling.

---

## First figure out: where are the boards installed?

This one directly affects the specifications of the cable you buy.**It’s easy to get it wrong**:

```
Head(MJCF Inside jaw_soft Rigid body)
 ├── Raspberry Pi Form main control board     ← The main control is in the head, not in the torso
 ├── RPI Robot HAT               ← Stacked on top of the main control 7.3 mm
 ├── IMX219 Camera + M12 Lens     ← Approximately from the center of the main control board 13 mm, The same rigid body with no joints in the middle
 └── Speaker

Torso(trunk_base)
 ├── Two hip_yaw XL330          ← The inner cavity is basically occupied by these two
 ├── trunk_base base plate
 └── NP-F Battery —— Plug-in at the rear and lower part of the fuselage, 71 mm Long-term appointment 40 mm Suspended outside the shell,
      Made of two pieces power_support Clamped from the outside

Passing through the three-degree-of-freedom neck is: the servo bus + From the battery +BATT Power supply line
```

**Evidence**: `robot_walk.xml:235` `mesh="elec_rpi_robot_hat_pcb"`, `:247` `mesh="pcb__raspberry_pi_zero_2_w"`
Both geoms are present `jaw_soft` Inside the body; two 65×30 boards fully aligned X/Y, 7.3 mm Z apart, standard Pi + HAT stackup.

> ⚠️ **So the MIPI cable is no bigger than the neck, just buy the shortest one.** The real risk of harness fatigue lies in**Servo bus and power cable cross the neck**on
> ——That is the current carrying line, and the risk deserves more attention than the signal wiring. And the official**No wiring information is disclosed**.

---

## 1. Main control · Radxa Zero 3W

### Which configuration should I buy?

> 📌 **Errata (2026-10-12)**: The original conclusion here is "2G / 16G eMMC",**This suggestion is wrong and cost everyone more money.**.
> Official information only says **1 GB RAM, 32 GB storage**, it did not say it was eMMC; our first one used
> **2 GB, no eMMC, microSD card inserted**With the bare board, the entire system running kissqy only uses 175 MB of memory and 3.3 GB of storage.
> I have already bought a 2G/16G one according to the old recommendation and it still works. I just spent more money and there is no need to replace it.

**Conclusion: 1G or 2G "eMMC-less" bare board with a 32 GB microSD card.**

| Configuration | Is it enough? | Description |
|---|---|---|
| **1G / No eMMC** + microSD | ✅ Enough | Same level as official (official: 1 GB RAM, 32 GB storage) |
| **2G / No eMMC** + microSD | ✅ More generous | This is our first one; it will be easier to turn on the camera and run the detection model in the future. |
| With eMMC (8G / 16G / 32G…) | It works, no need | A little more expensive, just one card is enough to store it |

**Actual measurement**(2026-10-12, first unit: 2G / no eMMC / 64 GB microSD, running kissqy complete set + 50 Hz control loop + Bluetooth controller):
Memory used **175 MB**(1.79 GB available), storage used **3.3 GB**. The camera was not connected at that time and the camera service was not turned on;
After opening it, GStreamer and the detection model will occupy more memory, and there is still 1 GB left.

**microSD card**: Buy a 32 GB card from a regular brand (SanDisk, Samsung, etc.), labeled A1 or A2. Don’t buy low-price cards from other brands:
When there is a problem with the system disk, the symptoms often look like other faults and are difficult to check.

The following is the process of separately estimating storage and memory. The conclusion has been replaced by the actual measurement above and is reserved for reference:

**Storage side**

| item | Volume | Basis |
|---|---|---|
| Armbian headless rootfs | ~2 GB | `deploy/README.md:144` Confirmed to be a headless image;**2 GB is an external experience value and has no basis in the repository.** |
| **ONNX Runtime** | **~20 MB** | `docs/design/robotd-design.md:420` Original text: "ONNX Runtime is a board prerequisite… **~20 MB** in every artifact would enlarge every update for nothing’——**Board-level pre-installed, not in the release package** |
| **GStreamer stack**(`mediad` Use) | **~100 MB** | `docs/design/updater-design.md:901`‘the GStreamer stack for `mediad`, which is **around 100 MB of apt**’ |
| RKNN runtime `.so` | Unknown | The repository has no basis and does not compile numbers. |
| daemon artifact + retained copy of the old version | Magnitude 10¹ MB | `Cargo.toml:79`‘**model artifacts will dwarf a few MB of binary**’; `keep_previous = 1` |
| **9 Movement Strategies ONNX** —— each **793,685 B ≈ 775 KiB** | **7 MB** | Actual measurement.`alpha_stand` / `alpha_walking` / `alpha_sitstand` / `alpha_ground_pick` / `ball_kick_left` / `ball_kick_right` / `roller` / `roller_crouch` / `roulade` |
| `duck_detect.onnx` | 10.0 MB | Actual measurement 10,477,940 B |
| `pet_detect.onnx` | 19 KB | Actual measurement 20,201 B |
| journald upper limit `SystemMaxUse=200M` | **No disk space occupied by default configuration** | `/var/log` is a zram device (`deploy/README.md:14/402/437`). But README:454 gives a way out: turn off `armbian-zram-config` The final log falls to eMMC |
| **Total** | **≈ 3 – 4 GB** | |

→ Originally estimated at 3–4 GB,**Measured 3.3 GB**. A 32 GB microSD is more than enough;**eMMC not required**.

> 💡 **The upgrade mechanism does not require a duplicate rootfs.** But**Don’t call it A/B** —— Upstream `docs/design/updater-design.md:46`
> Specifically clarified: "Update granularity | **Application-level (not A/B image)** | Only daemon + model
> change; OS is static. A/B (RAUC/Mender) would be over-engineering.’
> Actually**Version directory + `current` Symbolic link atomic switching (`rename(2)`) + Health Access Control + Rollback**,
> `keep_previous = 1` Only one copy of the old daemon remains. (`updater.toml` of `tag_prefix` The actual value is `daemon-v`.)

**Memory side**

| item | occupied |
|---|---|
| Armbian headless | ~250 MB (external experience value) |
| robotd + ONNX Runtime + RKNN | Small - policy model is only 775 KiB/each |
| Camera / GStreamer Buffer + `duck_detect` | ⚠️ **`duck_detect.onnx` Run CPU but not NPU**(`robotd.toml:324`‘a `.rknn` runs on the NPU, an `.onnx` on the CPU"; NPU version `.rknn` Not in the repository). And **The NPU and CPU of RK3566 share DDR and have no independent video memory.** |
| ⚠️ `/var/log` The zram device - **Eat RAM, not disk** | Reservation required |

→ I originally estimated that "1 GB can run but is tight",**The actual measurement of the entire set is only 175 MB**. 1 GB is enough, 2 GB is more generous, no need to go any larger.

> **Official configuration**：Pollen press package says "**1 GB RAM, 32 GB storage**", it is not written whether it is eMMC or SD card
> (Previously, this article was written as "1 GB / 32 GB eMMC", and eMMC was added, which has been corrected).`microduck/` The board SKU cannot be found in the source code.

### Channels - only go through official channels and check if there is any goods first.

Raisa official website[Dealer Page](https://radxa.com/distributors)Listed**Official channels in mainland China**:

| Channel | Entrance |
|---|---|
| ALLNET Taobao store | [allnetchina.taobao.com](https://allnetchina.taobao.com) |
| Radxa official Taobao store | Search "Raxa" on Taobao and find the official store |
| Radxa official JD store | Search "Raxa" on JD.com and find the official store |

Overseas official channels are available [ALLNET official website](https://shop.allnetchina.cn/products/copy-of-radxa-zero-3w), [Arace](https://arace.tech/) Wait.
**Go to these stores first to see if they have the goods, and choose the “eMMC-less” version.**; If it’s temporarily out of stock, wait for restocking. Don’t spend several times more money just to go to a store quickly.

ALLNET official website real price (2026-09-04 snapshot, USD, about ¥7.2/$):

| Configuration | Price | Agreement |
|---|---|---|
| **1G / No eMMC** | **$18** | **¥130** ⭐ |
| 1G / 8G eMMC | $22 | ¥158 |
| 2G / 16G eMMC | $32.90 | ¥237 |
| 4G / 32G eMMC | $50 | ¥360 |
| 8G / 32G eMMC | $70 | ¥504 |

(With pin header +$1. ALLNET does not provide 8G/64G specifications. There is no "2G / no eMMC" in this snapshot, but this configuration is available. It is our first one. The price is subject to the official store.)

The price at the unofficial store at that time (negative example):

| Shop | Configuration | Price | Link |
|---|---|---|---|
| findboard flagship store | 8G+64G "Package 6" (including camera/power supply/32G card/HDMI cable/heat dissipation) | **¥1469** | [tmall 752703346347](https://detail.tmall.com/item.htm?id=752703346347) |
| findboard flagship store | 8G+64G bare board | ¥1149 | Same as above |
| Heron Automation Industrial Control | Not specified (negotiation) | ¥690 | [taobao 1044607515575](https://item.taobao.com/item.htm?id=1044607515575) |

**The premium is 3–6 times, and they are all large configurations with eMMC.** Only use the official channels above.

### Don’t buy the set meal

| Accessories | Worth it or not |
|---|---|
| Camera (Resa's own IMX219, sold individually for ¥129.99) | ❌ Universal IMX219 ¥32.8 available |
| 32G microSD | ⚠️ If you want to use the eMMC version as a system disk, you must have it; but the card in the package may not be good, so you need to buy the brand A1/A2 card alone |
| Power adapter | ❌ The machine is battery powered and is only used for desktop debugging. |
| microHDMI cable | ❌ Microduck runs headless |
| Heat sink | ✅ Useful, but buy alone [¥19.99](https://item.taobao.com/item.htm?id=788387010174) |

---

## 2. Main control options · Lichuang Taishan School (evaluated,**Can’t fit in**)

Same as **RK3566**, domestic supply is stable, often asked.**But the conclusion is that it cannot be used.**

**Actual price**(The real price after clicking on the "2G+16G single motherboard" SKU; the list page ¥22 / ¥45 / ¥195 are all the lowest SKU inducements):

| Channel | Configuration | Actual price | Link |
|---|---|---|---|
| RK development board (9 years old store) | 2G+16G single motherboard | **¥428**(+¥10 shipping fee) | [taobao 1017038620459](https://item.taobao.com/item.htm?id=1017038620459) |
| Electronic components shop (12 years old store, 46 payments) | 2G+16G single board | **¥480.8**(Free shipping) | [taobao 800894187326](https://item.taobao.com/item.htm?id=800894187326) |
| Lichuang Mall Official | 2G+16G | **¥580**(original ¥228, DDR price increase) | [item.szlcsc.com/20558171](https://item.szlcsc.com/20558171.html) |
| **Comparison: Radxa Zero 3W** | 1G / without eMMC (microSD included) | **≈¥130** | Official channel |

**All four are unfavorable:**

| | Taishan School | Radxa Zero 3W |
|---|---|---|
| **Can you pretend?** | ❌ **Can’t fit** ——The main control is installed in**Head inside**, the entire head shell is only 58.8 × 91.8 × 122.7 mm,<br>The main control slot is only 30 mm in the X direction, and there is a HAT pressed on it. Taishan School **70 × 45** No location | ✅ 65 × 30, designed according to this slot |
| 2G+16G real price | ¥428–580 | **≈¥237** |
| **Armbian image** | ❌ Official deployment script complete set of Armbian images based on Radxa<br>(`overlay_prefix=rk35xx`, `armbian-zram-config`, netplan, upgrader), need to be rewritten | ✅Use directly |
| **Device tree overlay** | ❌ All need to be rewritten - 40-pin pin multiplexing is**Board level mapping**.<br>Microduck dependency `/dev/ttyS2`, `i2c3 @400kHz`, `i2s3_2ch`, MIPI CSI | ✅ Ready-made |
| **HAT mechanically compatible** | ❌ 70×45 vs Pi Zero 65×30, the pin layout does not match.**HAT needs to be redrawn** | ✅ Same as Pi Zero form |
| SoC / NPU / rknn | ✅ Both are RK3566, the core and NPU work can be reused | ✅ |
| WiFi | AP6212(WiFi4 / BT4.x) | WiFi6 / BT5.4 |

**But its open source information is worth keeping**(You can download it without buying a board): Complete schematic + PCB Yes**Jiali creates EDA format**,
The power tree, DDR wiring, and AP6212 connection of the same RK3566 can all be opened directly to see - drawing `imu_to_dxl`
A ready-made, high-quality reference when redrawing the HAT later.

- [Lichuang Open Source Hardware Platform · Taishan School Project](https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-tai-shan-pai-kai-fa-ban)
- [Data Download Center](https://openkits-wiki.easyeda.com/zh-hans/tspi-rk3566/download-center.html)

---

## 3. Camera · IMX219 (MIPI CSI)

Camera and main control**Same in the head, same rigid body**, `setup-board.sh:748` The overlay used is
`radxa-zero3-rpi-camera-v2`, `setup-rkaiq.sh:147` `SENSOR = imx219`.

> ⚠️ **It is a 90° rotation, not a 180° flip.** `mediad/src/main.rs:82`:
> ‘**90, because the head camera is mounted a quarter turn off**, and this is the one place
> that fact is written down.’`docs/project/media-bringup.md:472` 180° in is **alpha machine**Outdated data.

| Shop | Price | Sales volume | Link |
|---|---|---|---|
| DECXIN flagship store | ¥32.8 | 100+ | [tmall 775872575316](https://detail.tmall.com/item.htm?id=775872575316) |
| Dechuangxin camera | ¥32.8 | 27 | [taobao 771618094322](https://item.taobao.com/item.htm?id=771618094322) |
| Shengchengwei Technology (11 years old store) | ¥38 | 84 | [taobao 596521821696](https://item.taobao.com/item.htm?id=596521821696) |
| Yabo Intelligence (14 years old store, with technical documents) | ¥44 | 15 | [taobao 709927597121](https://item.taobao.com/item.htm?id=709927597121) |
| Raspberry Pi retailer (free shipping, shipped within 48 hours) | ¥68 | 100+ | [taobao 760446989892](https://item.taobao.com/item.htm?id=760446989892) |
| findboard flagship store (Risa official version) | ¥129.99 | 9 | [tmall 874789708454](https://detail.tmall.com/item.htm?id=874789708454) |

### Cable layout: 15-pin ⇄ 22-pin adapter (may be required,**Buy the shortest one**)

⚠️ **The official manual does not give interface specifications.** `Radxa ZERO 3W Product Brief` Rev 1.10 §6.3 Original text only:

> "The Radxa ZERO 3W is equipped with a **1x4-lane MIPI CSI** connector for camera integration.
> This interface is designed to be backward-compatible with standard industrial camera peripherals."

No pin count, no spacing. But the Zero 3W is the Raspberry Pi Zero form. The CSI socket is on the same side as the Micro HDMI, and the layout is the same as the Pi Zero.
consistent,**Most likely narrow mouth 22 pin 0.5 mm**, while the universal IMX219 module comes with**Standard 15 pin 1.0 mm**.

> 💡 **Buy 15 cm or even shorter is enough** ——The camera and main control are in the same rigid body, about 13 mm apart.
> Cable arrangement**Not through the neck**. Don’t buy the 30 cm.

| Shop | Description | Length | Price | Link |
|---|---|---|---|---|
| **Huibo Shijie Technology Factory Store** | 15 to 22Pin gold finger FPC,**4 cm short version** | 4cm | **¥1.88** | [taobao 654755002992](https://item.taobao.com/item.htm?id=654755002992) |
| Camera manufacturer (11 years old store) | Pi Zero Camera Cable | 16cm | ¥1.88 | [taobao 819560127110](https://item.taobao.com/item.htm?id=819560127110) |
| **Tytion (15 years old store)** | Write the title clearly **15P 1.0 to 22P 0.5** | 15cm | ¥2.5 | [taobao 678057486394](https://item.taobao.com/item.htm?id=678057486394) |
| Raspberry Pi boutique seller (13 years old store, free shipping) | Official line, 135/200/300/500 mm optional | Multiple gears | ¥5.8 | [taobao 784739658496](https://item.taobao.com/item.htm?id=784739658496) |

---

## 4. ToF ranging · VL53L5CX or VL53L8CX (8×8 multi-zone)

**The firmware only recognizes these two, not the third one.** `tof/src/sensor.rs` There is only one match, divided by revision ID:

```rust
match revision_id {
    0x0C => L8cx,
    0x02 => L5cx,       // Official note: ”Most of the ducks in use contain this one.’
    _    => Unknown,    // No driver, exit directly with an error
}
```

The original words of the daemon when it is not recognized are `… which is neither a VL53L5CX nor a VL53L8CX`, and then exit.
Only two ULD driver shims are programmed in the firmware (`Driver::L5` / `Driver::L8`), other chips don’t even have drivers, so you can’t fool them by changing the ID.

I²C address candidate **`0x29` or `0x52`**(`tof/src/main.rs:107`, 0x52 is the address moved by the official prototype to the IMU.
The moved sensor lost power and is still at 0x52), hanging on i2c3 @ 400 kHz. Walk on HAT **JST SH 1.0 mm 4P**(Qwiic/Stemma QT) interfaces J5–J8.

### The size of the board determines whether it can be inserted into the face shell.

The same chip is usable, but the module board type is more than twice the difference. face shell (`face_part`) ToF openings are made according to a specific plate type. If you change the plate type, you have to change the drawing:

| Module | Chip | Board size | Weight | Reference price | Conclusion |
|---|---|---|---|---|---|
| **VL53L5X V2 module** | VL53L5CX | **15.8 × 10 mm** | 1.15 g | ¥44.5 (with cover ¥49.5) | ✅ **First choice**: Firmware confirmed, the board is the smallest and cheapest |
| VL53L8CX module (common board type in China) | VL53L8CX | 33.4 × 10.2 mm | 1.7 g | ¥75 | ⚠️ **Not recommended**: There is no problem with the chip, but this board is 33.4 mm and the face case cannot fit in it (actual measurement on 2026-09-20). Unless you can find a shorter L8CX board, or are willing to modify the case |
| VL53L7CX module | VL53L7CX | 26 × 11.5 mm | 1.3 g | ¥75 | ❌ **Don’t buy it**: The firmware directly reports an error and exits. |

**The hole spacing of the printed part is 20 mm, and only the L5CX board can match it.**(Colleague 2026-09-20 Actual measurement: The hole position of the printed part is 20 mm,
The L8CX board I have is 28 mm and cannot be installed). The hole is at the center of the circle of the ears at both ends, about 2.3~2.4 mm from the end.
So `24.7 − 2×2.35 ≈ 20`, `33.4 − 2×2.7 ≈ 28`. The official face shell was originally designed according to L5CX.
This is also consistent with the comment in the firmware source code: "Most of the ducks in use are equipped with L5CX."

**Selection sequence: first check whether the chip firmware recognizes it (only L5CX/L8CX), and then check whether the hole spacing is correct (20 mm required).**
On the other hand, if you choose the size first, you will be like us, buying L7CX for the sake of shortcomings, returning it and starting over.

The "cover plate" is a black photomask (sold separately for ¥5) installed above the sensor. It is used to prevent crosstalk. Whether it is installed or not depends on the shell design.

| Shop | Model | Price | Sales volume | Link |
|---|---|---|---|---|
| Senkeyuan Electronics | VL53L8CX | ¥70 | 1 | [taobao 1025775539663](https://item.taobao.com/item.htm?id=1025775539663) |
| Shenzhen Weiwen Electronics | VL53L8CX | ¥74.98 | 0 | [taobao 977907234039](https://item.taobao.com/item.htm?id=977907234039) |
| Metropolis Mingwu Electronics (free shipping, 20,000 repeat customers) | VL53L7CX / **L8CX** | ¥75 | 100+ | [taobao 942554129061](https://item.taobao.com/item.htm?id=942554129061) |
| Shenzhen Uxin Electronics (technical documents, free shipping, public) | VL53L8CX | ¥78.5 | 31 | [taobao 967946231167](https://item.taobao.com/item.htm?id=967946231167) |
| Yongtaifa Electronics (11 years old store, free shipping) | VL53L8CX | ¥84.8 | 14 | [taobao 939165242465](https://item.taobao.com/item.htm?id=939165242465) |
| Guijixing flagship store | ST Official P-NUCLEO-53L8A1 Evaluation Kit | ¥98 | 1 | [tmall 725486284128](https://detail.tmall.com/item.htm?id=725486284128) |

> ⚠️ **Don’t buy it as a VL53L0X.** Most of the results found when searching for "VL53L5CX" are **VL53L0X - Single point ranging**, the firmware does not recognize it.
> `TOF050C / 200C / 400C` That category (starting at ¥2.79) is also a single-point L0X / L1X, which is cheap and has a small board, but the firmware is also unrecognizable.
>
> ⚠️ **The VL53L7CX is not a short version of the L8CX.** L7 is another chip with a 90° wide field of view, and the revision ID cannot match it.
> The firmware directly reports an error and exits. 2026-09-20 I bought L7CX just to avoid the 33.4 mm long board of L8CX, so I had no choice but to return it.
> Short and usable **L5CX**(15.8 × 10 mm). Some links mix L5 / L7 / L8 into one baby,**Select SKU to see clearly**.
>
> I have seen a ¥8 "VL53L5CX" title that also says "79GHz radar sensor" - a scam with keyword stuffing;
> I have also seen the ¥5 "VL53L5X V2", click on it**cover slip**, not a module.
>
> How to inspect the goods upon arrival: Connect the board and check `tof` The model number printed by the daemon, or read the revision ID directly,**only `0x02`(L5CX)
> and `0x0C`(L8CX) is right**.

---

## 5. Power supply

| pieces | Shop | Price | Sales volume | Link |
|---|---|---|---|---|
| **NP-F battery compartment (for power extraction)** | Tenghu flagship store | ¥17.8 | 99 | [tmall 658975825526](https://detail.tmall.com/item.htm?id=658975825526) |
| **NP-F power supply plate**(Type-C fast charge) | Topsai Flagship Store | ¥19 | 58 | [tmall 926961598924](https://detail.tmall.com/item.htm?id=926961598924) |
| NP-F550 battery body | Vitrox (national standard 3C, with power display) | ¥52.8 first order | 900+ | Search "Vitrox NP-F550" |

> 💡 **These two items just make up for the missing link in the upstream.** The official only gave a printed copy `power_support`(×2),
> **No contact model**, the power supply solution originally had to be solved by yourself - just buy a ready-made buckle board.
>
> ⚠️ **It's NP-F550, not F970.** The name of the upstream grid file is `np_f970` Is misleading: measured bounding box
> **38.6 × 20.6 × 70.8 mm** It is the size of F550 (Sony official specifications: F550 = 38.4×20.6×70.8,
> F970 = 38.4×**60.0**×70.8). There are only 2 hits in grep for the entire source code library.**All NP-F550**
> (`robotd-design.md:572`, `duck-control/src/model.rs:108`"NP-F550, 2S Li-ion"), F970 zero hits.
>
> Battery**Plug-in at the rear and lower part of the fuselage**, 71 mm long and about 40 mm suspended outside the lower edge of the trunk shell, composed of two pieces
> 83.5 mm long `power_support` Clamped from the outside.

### Buck module (supplies 5 V to the main control when not running HAT)

on HAT `U9 AP63205` It outputs 5 V to the main control.[No HAT](hatless-build.md) You have to buy a ready-made module on top.

| pieces | Specifications | Price | Search term | Link |
|---|---|---|---|---|
| **UBEC 5V/3A**(preferred) | Input **≥ Covers 6–8.4 V**, output 5 V 3 A, with shield and magnetic ring | ¥10–15 | ‘UBEC 5V 3A 2S’ | *To be replenished* |
| MP1584EN module (optional) | Input 4.5–28 V, Output 5 V fixed or adjustable, nominal 3 A (actual without heat sink ~2 A) | ¥3–5 | ‘MP1584EN 5V’ | *To be replenished* |

**Look at these three numbers before buying, not the brand:**

1. **Input voltage lower limit ≤ 6 V** ——The 2S battery can drop to 6.6 V when loaded, and even lower when the servo is started at the same time. Many UBECs are labeled "2-6S", but the actual lower limit is 7 V.**2S When it is almost out of power, it first drops out of the voltage regulator and restarts the main control.**. Look for the "Input Voltage" line on the product page. The lower limit must be ≤ 6 V
2. **Output current ≥ 2 A continuous** —— Radxa Zero 3W runs NPU + camera + WiFi with a peak value of just over 1 A. The official HAT uses the 2 A AP63205. A small module labeled 3 A has no heat dissipation and is actually 1.5–2 A, so UBEC takes priority.
3. **Synchronous voltage reduction** —— Efficiency 90%+.**Don’t buy LM2596**: 150 kHz non-synchronous, voltage difference must be above 1.5 V, 6 V input and 5 V output are already on the edge and still generating heat.

The input terminals are combined into one **470 µF / 16 V** Electrolysis, buffering the voltage drop when 15 servos are started at the same time - see [No HAT · Step 3](hatless-build.md#step-3--power-supply-measure-once-for-each-section).

---

## Six or two PCBs

### RPI Robot HAT – can’t be bought, can only be sampled; but you don’t necessarily need it

**Officially not sold alone.** Pollen only sells complete Microducks, HAT does not have a retail page. I couldn't find anyone copying it on oshwhub.

**① Faithful proofing** —— Officially provided complete production files (Gerber + BOM + patch coordinates, Apache-2.0).
Actual measurement verification:**4-layer board**(`F_Cu / In1_Cu / In2_Cu / B_Cu`), board and frame **65.0 × 30.9 mm**, rounded corners **R3.5**,
BOM **47 lines / 123 pieces**(5 rows of 9 DNPs), actual placement **113 positions**. The cost of adding SMT starts at a few hundred yuan and there is a minimum order quantity.

**② Use ready-made modules to top it off - within ¥50**

HAT actual function (check the schematic diagram one by one):

| Function | Do you still need it? | Ready replacement |
|---|---|---|
| **Servo bus half-duplex TTL** —— U5 `74LVC1G08` + U6 `SN74LVC1G125` + U7 `SN74LVC1G126`, <br>by `DynUART_Tx`/`DynUART_Rx`/`Dynamixel_dir` Control direction | ✅ Required | See table below |
| **Power Distribution** —— `+BATT` Directly supplied servo; U9 `AP63205` + L4 6.8µH → `+5V` Connect 40-pin to the main controller;<br>U3 `XC6206P182` → `+1V8` to codec | ✅ Required | Ready-made UBEC (above 5V/3A) |
| **Audio** —— U2 `TLV320AIC3104`(i2c3 0x18 + i2s3_2ch), U1 `PAM8406D` Power amplifier,<br>MK1 MEMS microphone, Wago terminal connected to 5W speaker and external microphone | ❓ Depends on demand | **If you don’t want to record the speaker, just omit it entirely.** |
| **Sensor extension** —— J5–J8 JST SH 1mm 4P (Qwiic/Stemma) to ToF | ✅Need | Directly hang i2c3, a few lines |
| Onboard U11 `BMI088` | ❌ **Posted but not used by the software**(`i2c3-pihat.dts:11`‘dormant’, `:31`‘unused but still connected’) | — |
| U4 `CAT24C32` EEPROM | ❌ **DNP not posted** —— So this board**Not self-identifying HAT** | — |

**Servo connector**: J13 / J14 = **JST EH 3P**(TTL, via TH1 100R thermal to `+BATT`);
J3 / J11 = **JST EH 4P**(RS-485 by U8 `SIT3088E` Drive, direct `+BATT`), side notes on schematic diagram **‘3A max’**.

**Half-duplex bus adapter board**(Take the Feetech route and go directly to the door):

| Shop | Description | Price | Link |
|---|---|---|---|
| Fashion neck (13 years old store, 90 payment) | Serial bus servo driver board,**Applicable to ST/SC series** | **¥22** | [taobao 1005305041207](https://item.taobao.com/item.htm?id=1005305041207) |
| Zhongling Technology Enterprise Store (200+ payment) | ZLink USB/TTL debugging board + bus servo adapter | ¥22.5 | [taobao 570100064201](https://item.taobao.com/item.htm?id=570100064201) |
| Xinbanfang (7 years old store) | Weixue serial bus servo driver board, suitable for ST/SC | ¥24 | [taobao 954634564409](https://item.taobao.com/item.htm?id=954634564409) |
| Lingying Intelligent Enterprise Store (200+ payment) | ST/SC Feetech bus servo TTL driver board `TTL_Adapter_(A)` | ¥26 | [taobao 983866781632](https://item.taobao.com/item.htm?id=983866781632) |

> 💡 **This is especially worth considering if you are taking the Feetech route.** `imu_to_dxl` It needs to be redrawn, the policy needs to be retrained, and the equipment tree needs to be modified——
> HAT should also be re-evaluated. The ¥22 adapter board + a UBEC eliminates the two necessary functions of "servo bus" and "power distribution".
> The trade-off is losing onboard audio.

### imu_to_dxl —— self-drawing

STM32G031F8P6 + LSM6DSV16X + half-duplex buffer, external ready-made bus slave (Dynamixel side ID 200).
The protocol and register layout have been completely restored, see [Hardware Solution Reverse](hardware-teardown.md).

- **Proofing cost**: 2-layer board, Jiali Chuang approx. ¥25–40 (excluding patches)
- **Dual Agreement**: If you want to support Feetech and Dynamixel at the same time,**Hardware unchanged, firmware branched** ——
  The physical layers of the two are exactly the same (half-duplex single-wire TTL / 1 Mbps / 3 wires), the only difference is the packet format
  (V2 Baotou `FF FF FD 00` + CRC-16; flyter `FF FF` + `~sum`)
- ✅ **The interface and sequence have been confirmed by the official specifications** —— Feetech "HL-2915-C002 String Type Specification" A/0 (2026-02-27)
  Page 4, Items 6-7: Connectors **`AMP-3`**, **`1=GND / 2=Vcc / 3=Signal/TTL`**, consistent with Dynamixel.
  `HD-1910-C001.stp` The connector part is named `AMP-3P`, and the assembly contains `HL-2915-C002_ASM`, both models share the same platform.
  <br>The same specification also confirms: half-duplex asynchronous, 8bit/1stop/no parity,**Factory default 1 Mbps**, ID 0–253 (default 1),
  signal high level **2–5 V**(The 74LVC output of this board is 3.3 V within the window; the input can withstand 5.5 V and can also withstand the 5 V of the servo)
  <br>⚠️ The specification is HL-2915-C002 (**12 V**), electrical parameters cannot be applied to HD-1910 (5–8.4 V)
  <br>⚠️ "Feetech = TTL single line" is only true for STS/SCS/HL - the official manual states **SMS series uses RS485, default 115200**
- **The connector shell still needs to be physically tested.** ——Feetech wire mark **5264 terminal**, used by official HAT **JST EH**,
  Both**Both are 2.5 mm pitch**But different series have different shapes of buckles and shells. After you get the servo and the cable, try plugging them in once.
  If it cannot be plugged in, remove J1/J2 from `B3B-EH-A`(`C160259`) replaced by 5264-3P.
  PR #12 That board is JST PH 2.0 mm,**The spacing is wrong and needs to be changed.**
- **C6 (LDO input capacitor) withstand voltage 10 V → 25 V** —— The bus is fully charged 8.4 V, 10 V is not enough margin (MLCC also has DC bias attenuation)
- **C5 uses 4.7 µF not 100 nF** —— ST DS12992 Rev 3 Fig.13 Right `VDD/VDDA` The requirement is
  `1 × 100 nF + 1 × 4.7 µF`, two identical 100 nF chips in parallel are not useful. Select Lichuang base library `C19666`
- **Leave active crystal oscillator pads on pins 2 and 3 of U1 (not attached)** —— TSSOP20 is not elicited `OSC_OUT`, the passive crystal oscillator cannot be connected;
  HSI16 worst accuracy −1.85%/+1.55% (Table 41), 1 Mbps is enough but not much margin
- **DATA line plus TVS** —— It is normal to plug and unplug the servo while the power is on
- **The protocol is automatically recognized by software, without adding DIP switches/jumpers.** —— Both Baotou areas are `FF FF`, Dynamixel V2 followed by `FD 00`, Feetech followed `ID`+`LENGTH`(LENGTH constant ≥ 2, so `FD 00` unambiguous). The first 3 packets received are voted to be locked, and then sent and received according to the locking protocol. DIP switches are vibration failure points in walking robots, and this board is only equipped once in a lifetime.
- **J3 uses 6P instead of 4P** ——The extra 4/5 feet are `USART1_TX/RX`(U1 pin 16/17 remapping), plug in a 5 yuan USB-TTL and you can read printf. G031 does not have USB peripherals. Adding a USB port requires an extra bridge chip, which is not worth it.

---

## 7. Wires and tools

| pieces | Shop | Description | Price | Link |
|---|---|---|---|---|
| **Servo bus connection cable** | Shenzhen Feetech Steering Gear Factory Store | Three needles and four needles **5264 interface** | **¥1.8** | [taobao 616460581906](https://item.taobao.com/item.htm?id=616460581906) |
| Servo wire | Hongyi Electronic Steering Gear Factory Store | Feetech serial bus, 3-pin/4-pin 5264 terminal | ¥2.5 | [taobao 769633088382](https://item.taobao.com/item.htm?id=769633088382) |
| Servo cable (multiple lengths) | Songjia Technology (300+ payment) | Mother to mother **5264-3P**, 10/15/20/30/50/70 cm | ¥2 | [taobao 587191439333](https://item.taobao.com/item.htm?id=587191439333) |
| **FE-URT-1 debug board** | Shenzhen Feetech Servo Factory Store (Official Store) | USB to 485/TTL | **¥45** | [taobao 603181554943](https://item.taobao.com/item.htm?id=603181554943) |
| URT-2 debug board | Shenzhen Feetech servo manufacturer | Similar | ¥45 | [taobao 575365901461](https://item.taobao.com/item.htm?id=575365901461) |
| URT debugging board (third party) | Yunxuzhe Technology Enterprise Store | Similar | ¥40 | [taobao 712781832610](https://item.taobao.com/item.htm?id=712781832610) |

> **Debug board is a must** ——The first thing to do when the servo arrives is to measure the bus timing.
>
> ⚠️ **This is not a problem unique to Feetech.** The official Dynamixel path is also**One reply delay per device** ——
> `duck-control/src/model.rs:84-86` It says XL330 leaves the factory `return_delay_time = 250`,
> that is **500 µs/device**, ‘Across **16 devices** that is **8 ms per tick — 40% of a 20 ms budget**’,
> The official solution is to write 0 to this register (in `EXPECTED_REGISTERS` inside).
> **Feetech side has been identified**：STS/SCS Yes `SYNC READ`(`0x82`), and the Return Delay Time is 0 before leaving the factory——
> See [Hardware Solution Reverse · Feetech STS/SCS Protocol Comparison](hardware-teardown.md). Therefore, it is more important to actually measure it, and you cannot assume that it must be slower.

---

## 8. Avoid pitfalls

1. **Don’t buy long camera cables** ——The main control and camera are on the same head and the same rigid body, and the MIPI line does not reach the neck. 4–15 cm is sufficient.
2. **The camera is rotated 90° not 180°** — See above.
3. **VL53L0X impersonating VL53L5CX** —— Most of the found ones are single-point L0X, which the firmware does not recognize; L7CX is not L8CX either.
4. **Don’t spend too much on Radxa bare boards** ——Official channel 1G / no eMMC about ¥130 (2026-09 snapshot), on sale in stores for ¥690–1469. Only go through official channels; there is no need to pay for eMMC, just insert a microSD.
5. **The Taishan pie cannot be installed.** —— Not only is it expensive, but there is no room for 70×45 on the head.
6. **¥8 Feetech STS3215 / ¥22 Taishan Pie** —— They are all SKU inductions. The lowest grade is accessories when you click on them.
7. **Loctite 243 If it’s less than ¥15, beware of fakes.**(See [Machinery Procurement List](mechanical-shopping-list.md)).

---

## Unverified item

- All prices, sales volumes, store information and link validity (2026-09-04 snapshot)
- Does Pollen sell HAT alone?
- Whether the CSI socket of Zero 3W is 15P or 22P (the official document is not given, this article is marked as "most likely 22P")
- Specifications, prices, and open source project content of Taishan School
