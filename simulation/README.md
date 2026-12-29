# EPD 升压电路 ngspice 仿真

Monitor 板上由 IST7513（屏内）经 GDR/RESE 驱动、Q1 开关的 EPD 正负压电源。
网表按板级网表（PCB PAD_NET）与官方参考原理图 `docs/1.54寸6色墨水屏底板原理图V0.1.pdf` 搭建：
MS05A40LWT 二极管 pin2=阳极、pin1=阴极。

拓扑：
- `VCC(3.3V) — C16 10µF — GND`
- `L1 47µH (DCR 2.46Ω): VCC → SW`
- `Q1 SI1304BDL: D=SW, G=GDR (R11 10k 下拉), S=RESE — R12 2.2Ω — GND`
- `D1: SW → VGH`（C19 1µF）
- `C17 1µF: SW → MID`，`D3: MID → GND`（钳位），`D2: VGL → MID`（负压泵），`C18 1µF: VGL`

| 文件 | 条件 | 结果 |
|---|---|---|
| `epd_boost_100k.cir` | 100 kHz，D=0.40，VGH/VGL 各 100k 负载 | VGH +19.9V，VGL −19.3V，I_L 峰 213mA，输入 53mA，纹波 ~2.2V，上升 ~3.5ms |
| `epd_boost_500k.cir` | 500 kHz，D=0.40 | VGH +11.8V，VGL −11.4V，I_L 峰 55mA |
| `epd_boost_openload.cir` | 100 kHz，D=0.40，空载（10MΩ） | 12ms 时达 +31V 并继续爬升，需 IST7513 内部反馈限压 |

运行：`ngspice -b epd_boost_100k.cir`

注意：IST7513 的实际开关频率、占空比/反馈律未在数据手册给出（本轮按 0–3.3V 方波开环假设）。
100 kHz 下电感峰值 213mA 已接近 L1（NRH3010T470MN）Isat 250mA，需核实实际频率或选用更大 Isat 的 47µH。
