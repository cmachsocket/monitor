# 电路 ngspice 仿真

## 1. EPD 升压电路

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

## 2. U6 AP7312-1833（VCC→1.8V）与 1V8 轨

`ap7312_ldo_1v8.cir`，按数据手册（DS35133）：Vout 1.8V ±2%，150mA，压差 200mV typ/300mV max @150mA，
Iq 60µA typ（80µA max），ILIMIT 200–300mA，tSTART 150µs；行为级 LDO 模型（gm=10A/V，限流 300mA，Iq 55k）。
板级连接：U6.4 EN1=VCC（常开）、U6.5 IN=VCC、U6.6 OUT1=1V8、U6.3 EN2=GND、U6.1 OUT2=GND（闲置通道，保持 EN2 接地）。

1V8 网络：C6 1µF（U6.6 旁）— C20 4.7µF（经 ~21mm 0.254/0.457mm 走线，约 0.02Ω）— R13 22Ω — C21 1µF — U3.1 TSL25853；
U3 负载 0→0.3mA 阶跃 + 5mA 压力脉冲。

| 量 | 结果 |
|---|---|
| 稳态 1V8 | 1.8000 V |
| 上电建立到 90% | ~70 µs（tSTART 150µs 规格内），充电峰值 300 mA（限流） |
| 0.3 mA 负载阶跃 | 1V8 掉 0.03 mV，R13 压降 6.6 mV（U3 VDD 1.7939 V） |
| 5 mA 压力脉冲 | 1V8 掉 0.45 mV；R13 压降 99 mV，U3 VDD 1.7003 V（若 TSL 实际电流为 ~0.3mA 则无此跌落） |

结论：C6/C20/C21 与 R13 滤波配合合理，U3 的 1.8V 供电在正常负载下充足；3.3V 通道已禁用（OUT2 接地，ILEAK ≤1µA）。

## 3. I²C 上拉 RC

`i2c_pullup_rc.cir`：R14/R15 = 3.3kΩ 接 VCC（3.3V），总线对地电容 Cbus（走线约 0.04 pF/mm：SDA 32.5mm ≈1.3pF、SCL 22.1mm ≈0.9pF，按 1.6mm FR4 顶层走线/底层地估算）+ 4 个器件引脚/ESD 电容约 10pF/个 → 取 42pF；
开漏由 U8 驱动（拉低）。

| Cbus | tR（30–70%，I²C 规范定义） |
|---|---|
| 22 pF | 62 ns |
| 42 pF（本板估计） | 117 ns |
| 62 pF | 173 ns |
| 100 pF | 280 ns |
| 200 pF | 559 ns |

结论：3.3kΩ 上拉 + 本板约 42pF 时 tR≈117ns，满足 400kHz Fast 模式（≤300ns）和 1MHz Fast-mode Plus（≤120ns，余量很小）；若外接长线/传感器使 Cbus >100pF，则只满足 Fast 模式（≤300ns），Fm+ 需换 1.5–2.2kΩ 或降低到 100–400kHz。

## 4. VCC 去耦与负载阶跃

`vcc_rails.cir`：VCC = U8 模块 3V3 输出（RS3236-3.3 行为级：3.3V + 50mΩ + 10µF 模块端去耦），
板上去耦 C16 10µF（L1 旁，经约 0.1Ω 走线）、C9 1µF、C4 1µF、C1/C2 100nF；
负载：EPD boost 100kHz 开关脉冲（D=0.40，峰 132mA，均值 53mA）+ 面板 source 脉冲（30mA，1ms/10ms）+ 2mA 静态。

| 量 | 结果 |
|---|---|
| VCC 平均 | 3.2965 V |
| VCC 纹波（开关脉冲，稳态） | 6.1 mV pk-pk |
| 30mA 面板脉冲时最低 / 突降 | 3.2922 V / 7.6 mV pk-pk |
| 最大跌落 | ~4.6 mV（相对 3.3V） |

结论：C16 10µF 就近吸收 boost 开关脉冲，VCC 纹波 ~6mV；叠加 30mA 面板脉冲时总跌落 <10mV，
对 U8 3V3 输出和板载负载（U6 LDO 输入 3.3−1.8=1.5V 余量、U2/U4）无影响。
（模型中 RS3236 环路带宽未建模，假设低频稳压、高频由电容承担；C16 是主要高频去耦。）
