# Machinery purchase list (domestic/Taobao)

> **There are four lists and one printing instruction in the repository, each of which has its own business:**
>
> | Documentation | No matter what | No matter what |
> |---|---|---|
> | [BOM](../BOM.md) | **Summary list**: All materials, quantities (counted from MJCF's geom reference), cost magnitude, and unresolved gaps | Which one to buy and how to print? |
> | [Electronic control purchase list](electronics-shopping-list.md) | Electrical controls**Which one to buy?**: Main control / camera / ToF / power supply / two PCBs / wires, Taobao real chain + pit avoidance | Quantity basis, mechanical parts |
> | **Machinery Procurement List**(This is it) | Mechanical parts**Which one to buy?**: Bearings/fasteners/consumables, Taobao real chain | Electrical controls |
> | [Quick Hardware Specs Check](hardware-specifications.md) | **Parameters**: Values that must be aligned on the interface, voltage, protocol, and software sides | Prices and stores |
> | [print/README](../print/README.md) | **Print entry**: Select version, material and quantity in CAD repository | Procurement |
>
> The assembly part number corresponds to the screw in [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom).


> **Snapshot time: 2026-09-04.** The price and sales volume will change, and the link may be invalid. Please check the price before placing an order.
> Electronic and electrical components (main control / camera / ToF / power supply / PCB / wire) see [Electronic control purchase list](electronics-shopping-list.md).
>
> Quantity from MJCF `robot_walk.xml` mesh instance count and hole feature inversion,**This is a derived value, not an official drawing.**.

---

## 1. Bearings (14 in total, two specifications)

direct number of quantity `robot_walk.xml` For mesh references in , the six MJCF variant counts are exactly the same.
**The specifications are derived from the measured mesh geometry, not the file name.**:

| Specifications | Quantity | Actual measurement (outer diameter/inner hole/width) | Grid |
|---|---|---|---|
| **Ø22 × 16 × 4** | **11** | 22.0 / **16.0** / 4.0 mm | `seeed_bearing__configuration__22x16x4` |
| **Ø15 × 10 × 3** | **3** | 15.0 / **10.0** / 3.0 mm | `seeed_bearing__configuration_default` |

| Shop | Description | Price | Link |
|---|---|---|---|
| **NBZH Yongtian Bearing**(16 years old store) | Stainless steel ultra-thin wall `ET2216ZZ` / `MR16224` / `SET2216` / `DDA2216`, 16×22×4 | **¥2.2** | [taobao 539024647147](https://item.taobao.com/item.htm?id=539024647147) |
| **Xinyi Bearing**(7 years old store) | NSK miniature bearings,**The same link has both 10×15×3 and 16×22×4** | **¥5** | [taobao 670727787832](https://item.taobao.com/item.htm?id=670727787832) |

> 💡 Xinyi’s link allows you to buy both specifications together, which saves trouble.

**I actually bought Mechanical Walker Robo when I installed the Feetech version.**(2026-09-16, available): 10×15×3 in [Taobao 963037239628](https://item.taobao.com/item.htm?id=963037239628&skuId=6069280211062), 16×22×4 in [Tmall 978199812185](https://detail.tmall.com/item.htm?id=978199812185&skuId=6245616343131). Drawing repository [Assembly BOM](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom) There are also.

> ⚠️ **`bearing_roll` Not a bearing, nor a purchased part.** There is another grid that appears twice in MJCF called
> `bearing_roll`, the actual measurement is **23 × 3 × 40 mm flat plate with Ø≈18 center hole**(volume 625 mm³, filling rate 23%),
> AND `trunk_base` / `yaw2roll` / shell from**Same Onshape Part Studio**
> (elementId `d6fcdccc8b25aaa256e7e213`), and the two real bearings are in another standard parts library with configuration strings.
> It is the Ø22 bearing of the hip_roll shaft**Gland**, **Want to print, no need to buy**. see [Printout](#4-printouts).

---

## 2. Fasteners (M2 system, about 325 pieces)

M2 grade hole of the whole machine (Ø1.9–2.5 mm, wrap angle ≥300°)**Total 237 weighted by assembly usage**:
60 pcs on the servo body (15 × 4), 21 pcs on standard parts such as bearings/PCB/battery, and about 156 pcs on structural parts.
The following is given in 325 pieces, with 237 holes. **1.37×** margin.

| Specifications | Recommended quantity | Purpose |
|---|---|---|
| M2×4 hexagonal cylindrical head | 60 | Thin wall position |
| **M2×6 hexagonal cylindrical head** | **80**(main force) | |
| M2×8 inner hexagonal cylindrical head | 40 | Hole depth 3–5 mm |
| M2×12 hexagonal cylindrical head | 15 | A small number of deep holes |
| M2 nut | 50 | No tapping place |
| **M2 hot melt nut** | **60** | Printed parts recommended, much stronger than direct tapping |
| M2.5×6 | 20 | A small number of Ø2.7 holes |

See the derivation process [Fastener pushback](fastener-reconstruction.md).

### Screw set

| Shop | Description | Price | Sales volume | Link |
|---|---|---|---|---|
| **Guangzhou Xinbang Electronics**(10 years old store, free shipping) | **600 pcs** Boxed stainless steel sink/flat head hexagon **M2/M2.5/M3** combination,**Give a wrench** | **¥26.8** | 42 | [taobao 842110292995](https://item.taobao.com/item.htm?id=842110292995) |
| Hongshuntong Hardware Factory Store (8 years old store) | 600 pcs M2/M2.5/M3 countersunk hexagon socket + nut + free tools | ¥23 | 2 | [taobao 842400332284](https://item.taobao.com/item.htm?id=842400332284) |
| Guangzhou Xinbang Electronics (10 years old store, free shipping) | 304 Stainless Steel M2–M8 Pan Head Hex + Nut + Washer Set | ¥19.8 | 71 | [taobao 888186264852](https://item.taobao.com/item.htm?id=888186264852) |

**Mechanical Walker Robo actually bought it**(2026-09-16): M2×5 / M2×6 / M2.5×6 are all in [Tmall 637524754721](https://detail.tmall.com/item.htm?id=637524754721) Select SKU according to specifications.

> 💡 **Priority is given to packages containing M2.** Many "M2M3M4M5M6M8 Encyclopedia" have M2 in the title, but the actual minimum is only M3——
> Check the SKU before placing an order. This project **M2 is the absolute workhorse**, M3 is basically useless.

### Hot melt nut + pressure head

| Shop | Description | Price | Sales volume | Link |
|---|---|---|---|---|
| **Shenzhen Rongyu Microelectronics**(6 years old store) | **400 PCS M2 + M3** Hot melt copper nut, double channel knurled | **¥22** | 200+ | [taobao 1000673642588](https://item.taobao.com/item.htm?id=1000673642588) |
| Shenzhen Rongyu Microelectronics (6 years old store) | 80/220 PCS M2–M6 Hot Melt Copper Nuts | ¥18 | 1000+ | [taobao 922318148975](https://item.taobao.com/item.htm?id=922318148975) |
| Tianzhuo Hardware official flagship store (free shipping) | Tuba hot-melt nuts M1–M8, purchased in bulk according to specifications | Starting from ¥0.77 | 40,000+ | [tmall 809364062256](https://detail.tmall.com/item.htm?id=809364062256) |

> ⚠️ **Don’t forget the pressure head.** Hot melt nut is required**Special soldering iron indenter**Press in, the ordinary soldering iron head is not pressed correctly and will be crooked.

| Shop | Description | Price | Sales volume | Link |
|---|---|---|---|---|
| **Soldering Iron Tools**(7 years old store) | 3D Hot Melt Nut Indenter Kit M2–M8 for **936 / T12 / T65** | **¥13** | 800+ | [taobao 902798112263](https://item.taobao.com/item.htm?id=902798112263) |
| Waimao high-quality products (free shipping) | Similar M2–M8 indenter kit | ¥11.5 | 200+ | [taobao 966212633086](https://item.taobao.com/item.htm?id=966212633086) |

### Thread adhesive (to prevent metal-to-metal screws from loosening)

It is recommended to apply medium-strength thread glue to the joint between the servo output shaft and metal parts.

| Shop | Description | Price | Sales volume | Link |
|---|---|---|---|---|
| **LOCTITE flagship store** | Henkel Loctite **243** Medium Strength Removable Threadlocker | **¥19.11** | 10,000+ | [tmall 653848839737](https://detail.tmall.com/item.htm?id=653848839737) |
| LOCTITE Corporate Store | 243 / 263 thread locking agent | ¥18.4 | 700+ | [taobao 663963768247](https://item.taobao.com/item.htm?id=663963768247) |
| Industrial glue manufacturer direct sales (free shipping) | Loctite 243 / 242 / 263 | ¥16.8 | 600+ | [taobao 925965306702](https://item.taobao.com/item.htm?id=925965306702) |

> ⚠️ **Beware if it’s under ¥15.** There are "Loctite 243" priced at ¥8 and ¥10 in the search results. The genuine product will not reach this price.
> Find the official LOCTITE store or authorized dealer.

---

## 3. Consumables

| Material | Dosage | Where to use it |
|---|---|---|
| **PLA / PETG** | Approximately 300–500 g | Most structural parts |
| **TPU** | small amount | `jaw_soft_ Soft chin`, `soft_mouth_top_ Soft Mouth Top` ——Suggested soft materials based on naming and usage |

> The printing process and tolerance evaluation has not yet been done, see [PROGRESS.md](../PROGRESS.md) Risk list.
> **Simulation STL ≠ printable engineering parts** ——Only the shape and inertia are guaranteed, but there are no fitting tolerances, threaded holes, or hot-melt nut seats.

---

## 4. Printouts

**View the latest models, materials and printing quantities in one place [CAD Repository](https://github.com/fanhao375/microduck-replica-cad#%E8%A3%85%E9%85%8D-bom), do not place orders based on the number of upstream simulation references.** The matching parts of the two servos are different, see[Print entry](../print/README.md).

<details>
<summary>Historical upstream model count and naming errata (for analysis only, not the current printed list)</summary>


**30 types / 41 pieces.**

**The old model has 9 meshes referenced multiple times:**

| Parts | Number of old model references |
|---|---|
| `leg_ Legs` | **×4** |
| `hip_l_ Hip left` | ×2 |
| `neck_ Neck` | ×2 |
| `power_support_ Power Bracket` | ×2 |
| `sole_left_ Sole of left foot` | ×2 |
| `sole_right_ Right sole` | ×2 |
| `upper_leg_rigidity_plate_ Upper leg reinforcement plate` | ×2 |
| `yaw2roll_ Yaw to roll` | ×2 |
| **`bearing_roll_ Rolling bearing gland`** | **×2** ← See errata below |
| The remaining 21 species | ×1 each |

> ⚠️ **Errata (2026-09-04)**: `bearing_roll` Previously classified as "standard parts - no need to print" by this repository,**This is wrong**.
> Criteria: ① The actual measured 23×3×40 mm flat plate with a Ø≈18 center hole is not the shape of any standard bearing (the real bearing is a rotary body);
> ② and `trunk_base` / `yaw2roll` / Shell from the same Onshape Part Studio;
> ③ Assembly and `yaw2roll` In the same position as the body, it is a cover attached to its side.
> The Chinese translation of "bearing roller" is also wrong - it is neither a bearing nor a roller. It has been changed to "rolling bearing gland".
> The print count is therefore corrected from 29 types / 39 pieces to **30 types / 41 pieces**.

⚠️ **Don’t mix left and right**: `upper_leg_left` with `upper_leg_right` It is a mirror image
(center of mass **±0.006766 m ＝ ±6.77 mm**), both must be beaten;
`ankle_left`/`ankle_right`, `sole_left`/`sole_right`, `foot_left`/`foot_right` Same reason.

---

</details>

## 5. No need to buy (in the official model but belongs to other categories)

| Grid | What is | What to do |
|---|---|---|
| `xl330` ×15 | Servo | See [Actuator selection](actuator-selection.md) |
| `np_f970` | NP-F battery (**Actually F550**) | See [Electronic control purchase list](electronics-shopping-list.md#5-power-supply) |
| `elec_rpi_robot_hat_pcb` | HAT circuit board | Proofing, see you [Electronic control purchase list](electronics-shopping-list.md#six-or-two-pcbs) |
| `pcb__raspberry_pi_zero_2_w` | Main control board occupancy | Buy Radxa Zero 3W |
| `lens` / `m12_lens_holder` | Lens and lens mount | ⚠️ Both come from the same Onshape Part Studio,<br>This repository handles `lens` Return to standard parts,`m12_lens_holder` Return to printout,**This division is questionable**, pending physical review |
| `speaker` | Speaker | 5W, connected to HAT’s Wago terminal |

---

## Unverified item

- All prices, sales volumes, store information and link validity (2026-09-04 snapshot)
- The screw length is calculated based on the hole depth.**It is an interval, not an actual measured value.**;FDM printing shrinkage will also change the actual aperture
  (Ø2.2 is usually 0.1–0.3 mm smaller)
- The judgment of TPU parts comes from the naming and use, and the official material is not marked.
- `lens` / `m12_lens_holder` Purchasing/Print Attribution
