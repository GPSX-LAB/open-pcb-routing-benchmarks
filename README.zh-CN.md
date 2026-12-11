# <img src="./docs/assets/logo-spider.svg" width="44" height="44" align="absmiddle" alt="Open PCB Routing Benchmarks Logo" /> Open PCB Routing Benchmarks

[English](./README.md) · [这是什么](#这是什么) · [它能做什么](#它能做什么) · [实板效果展示](#实板效果与开发过程产物) · [14 块板基线成绩](#14-块开源板实测基线kicad-1006) · [快速开始](#快速开始)

![Open PCB Routing Benchmarks — 开源 PCB 自动布线公平基准测试](./docs/assets/benchmark-banner-zh.svg)

<p align="center">
  <a href="https://www.kicad.org/"><img alt="KiCad 10" src="https://img.shields.io/badge/KiCad-10.0.6%20裁判-374151?style=for-the-badge&logo=kicad&logoColor=white&labelColor=111827"></a>
  <a href="./manifest/corpus_manifest.yaml"><img alt="14 块真实开源板" src="https://img.shields.io/badge/测试语料-14%20块真实开源板-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="./results/oracle_baseline.json"><img alt="人类原板 14/14 通过" src="https://img.shields.io/badge/人类原板基线-14%2F14%20通过-15803d?style=for-the-badge&labelColor=111827"></a>
  <a href="./LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="https://gpsx.io"><img alt="GPSX LAB" src="https://img.shields.io/badge/GPSX%20LAB-gpsx.io-2563eb?style=for-the-badge&labelColor=111827"></a>
</p>

---

## 这是什么？

可以把 **Open PCB Routing Benchmarks** 看作一套**面向 PCB 自动布线工具的“标准化驾照考场”**。

市面上很多布线测试只跑虚拟网格小方块，看不出真实打样能不能过关。本仓库直接选取 **14 块真实可生产的开源 KiCad 电路板**（覆盖 2 层、4 层和 6 层），统一交给 **KiCad 10 官方质检工具（`kicad-cli pcb drc`）** 当中立裁判，让不同的自动布线器站在同一条起跑线上比成绩。

---

## 它能做什么？

| 你是谁 | 你能用它做什么 | 你能直接拿到什么结果 |
| :--- | :--- | :--- |
| **硬件工程师** | 把 [FreeRouting](https://github.com/freerouting/freerouting)、[TraceForge](https://github.com/GPSX-LAB/traceforge) 或其他布线工具拉到同一批真实板上，直接和人类工程师原板对比。 | 一眼看懂的通过/失败报告（零短路、零飞线未连、是否满足嘉立创工艺），以及**隐藏地铜的逐层清晰看图**。 |
| **自动布线 / EDA 开发者** | 跑两种贴近实战的考试模式：**`S1`（局部拥堵区挖空重布）** 和 **`S2`（元件摆位不变、整板清空重布）**。 | 可复现的 JSON 成绩单：总走线长度、过孔数量、绕行率、以及实际耗时。 |
| **AI / 算法研究者** | 按 [`runners/contract.md`](./runners/contract.md) 用一条命令接入自己的求解器，无需重写 KiCad 解析与质检代码。 | 内置防作弊保护：裁判在打分前会**强制恢复原厂 `.kicad_pro` / `.kicad_dru` 规则**，杜绝“偷偷放宽线距换取通过”。 |

---

## 目前做到了什么？

- **14/14 人类原板全量实测通过**：已在 KiCad `10.0.6`（`Darwin arm64`）上对全部 14 块原板完成端到端体检——`0` 致命布线违规、`0` 未连接飞线、`14/14` 满足嘉立创（JLCPCB）标准工艺门槛，且 `14/14` 通过 `99 mm` 规则编译金丝雀自检（[`results/oracle_baseline.json`](./results/oracle_baseline.json)）。
- **四类运行器开箱即用**：内置 **人类原板基线**（`oracle_runner.py`）、**FreeRouting**（`freerouting_runner.py`）、**TraceForge**（`traceforge_runner.py`）以及任意第三方命令行的 `--runner custom` 接入接口。
- **自动化测试全部通过（`5/5`）**：语料清单完整性、DRC 违规分类、`S1`/`S2` 剥铜不变量、运行器自检及 KiCad 10 金丝雀实测均已通过 [`tests/test_judge_unit.py`](./tests/test_judge_unit.py) 验证。

> **客观边界说明**：本仓库只公开中立的 KiCad 10 裁判套件、14 板锁版本清单与实测基线数据；第三方选手（如 `freerouting.jar` 或外部 TraceForge 安装包）需由使用者自备，本仓库不打包第三方布线器可执行文件或 Java 包。

---

## 实板效果与开发过程产物

以下图片均由裁判工具导出，为了看清每一根走线、过孔和潜在断点，已隐藏大面积地铜铺铜（`GROUND HIDDEN`）：

### 1. 四层 ESP32-S3 开发板布线演进（`l3_4l_mcu_qfn` · 顶层 `F.Cu`）

展示从开发过程中的“总线骨架阶段”，到整板自动重布（`S2`）完成，再到人类原板对照的直观对比：

| 过程产物：关键总线骨架 | 自动整板重布结果（`S2 After`） | 人类工程师原板（`Oracle`） |
| :---: | :---: | :---: |
| <img src="./docs/assets/showcase/l3_esp32s3_stage_bus_fcu.png" width="240" alt="ESP32-S3 关键总线骨架过程图" /> | <img src="./docs/assets/showcase/l3_esp32s3_auto_s2_fcu.png" width="240" alt="ESP32-S3 S2 自动重布结果" /> | <img src="./docs/assets/showcase/l3_esp32s3_oracle_fcu.png" width="240" alt="ESP32-S3 人类原板参考" /> |
| `340` 段走线 · `102` 过孔（先锁关键通道） | `464` 段走线 · `159` 过孔（整板 `S2` 收敛） | `491` 段走线 · `130` 过孔（`0` 违规 · `0` 未连） |

### 2. 紧凑型双层传感器板对照（`l1_2l_sensor` · 顶层 `F.Cu`）

25.5 × 25.5 mm 紧凑 2 层板（`SparkFun Qwiic IMU BMI330`）人类原板与自动重布 `S2` 对比：

| 人类工程师原板（`Oracle`） | 自动整板重布结果（`S2 After`） |
| :---: | :---: |
| <img src="./docs/assets/showcase/l1_2l_sensor_oracle_fcu.png" width="330" alt="BMI330 人类原板" /> | <img src="./docs/assets/showcase/l1_2l_sensor_auto_s2_fcu.png" width="330" alt="BMI330 自动重布结果" /> |
| 顶层 `101` 段走线（全板 `152` 段） · `30` 过孔 | 顶层 `61` 段走线 · `19` 过孔（过孔与表层走线更精简） |

### 3. 高难度六层板压力测试靶场（`queue: large` · 顶层 `F.Cu`）

用于检验高密度 BGA 逃逸与大板规模下的性能上限（避免只在 2 层简单小板上“刷高分”）：

| `l12_6l_lpddr4_testbed` — Antmicro LPDDR4 BGA 测试板（6 层） | `l13_6l_xrp_controller` — SparkFun XRP 机器人控制板（6 层） |
| :---: | :---: |
| <img src="./docs/assets/showcase/l12_6l_lpddr4_oracle_fcu.png" width="390" alt="Antmicro LPDDR4 6层板" /> | <img src="./docs/assets/showcase/l13_6l_xrp_oracle_fcu.png" width="360" alt="SparkFun XRP 6层控制板" /> |
| `68` 封装 · `262` 网络 · `1498` 走线 · `248` 过孔 | `387` 封装 · `160` 网络 · `1630` 走线 · `510` 过孔 |

---

## 评测怎么跑？

![Open PCB Routing Benchmarks 四步公平评测流程](./docs/assets/benchmark-workflow-zh.svg)

1. **只存清单不拷原板**：`scripts/fetch_corpus.py` 按精确 Git Commit SHA 把 14 块上游开源工程拉取到被忽略目录 `.oss_cache/`，绝不混入未授权文件。
2. **两种贴近真实开发的考题**：
   - **`S1`（局部救急）**：只挖空一块高密度热点区域（`8–12 mm`），要求布线器在不破坏周边走线的前提下重新接通。
   - **`S2`（整板重布）**：元件位置与铜区定义不变，清空全部非锁定走线与过孔后从头布通全板。
3. **规则锁定 + 金丝雀探针防假绿灯**：裁判打分前先恢复原板 `.kicad_pro` 与 `.kicad_dru`，并用临时副本注入 `99 mm` 规则验证 KiCad 确实编译了规则文件（`dru_compiled == true`），避免“规则没生效却报 0 错误”。

---

## 14 块开源板实测基线（KiCad `10.0.6`）

以下为本机（`Darwin arm64`，KiCad `10.0.6`）直接跑完 14 块未经修改的人类原板实测成绩（数据来源：[`results/oracle_baseline.json`](./results/oracle_baseline.json)）：

| 板卡 ID | 层数 | 队列 | 板卡名称 | 尺寸 (mm) | 元件 | 网络 | 走线数 | 过孔 | 总线长 (mm) | 致命 / 未连 | 嘉立创工艺 |
| :--- | :---: | :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `l1_2l_sensor` | 2L | compact | SparkFun Qwiic IMU BMI330 | 25.5×25.5 | 63 | 23 | 152 | 30 | 214.0 | `0 / 0` | 通过 |
| `l2_dcdc_power` | 2L | compact | Smart Battery Charger | 54.9×30.1 | 27 | 17 | 195 | 26 | 495.6 | `0 / 0` | 通过 |
| `l3_4l_mcu_qfn` | 4L | compact | SparkFun Thing Plus ESP32-S3 | 23.0×58.5 | 139 | 73 | 800 | 130 | 1442.7 | `0 / 0` | 通过 |
| `l4_dense_interface` | 2L | compact | SparkFun BMV080 Breakout | 24.2×12.8 | 55 | 17 | 177 | 60 | 179.1 | `0 / 0` | 通过 |
| `l5_4l_usbc_power` | 4L | compact | Antmicro USB-C Power Adapter | 21.9×52.5 | 124 | 71 | 600 | 229 | 437.7 | `0 / 0`* | 通过 |
| `l6_4l_audio_qfn` | 4L | compact | SparkFun Audio Player MY1690X | 25.5×25.5 | 74 | 40 | 254 | 66 | 351.3 | `0 / 0`* | 通过 |
| `l7_4l_touch_bga` | 4L | compact | SparkFun Red Vision Touch | 59.8×53.4 | 115 | 51 | 281 | 90 | 932.4 | `0 / 0` | 通过 |
| `l8_4l_cam_hm01b0` | 4L | compact | SparkFun Camera HM01B0 | 23.0×35.7 | 115 | 34 | 227 | 78 | 438.6 | `0 / 0` | 通过 |
| `l9_4l_imu_usbc` | 4L | compact | SparkFun IM19 IMU Breakout | 43.3×43.3 | 122 | 61 | 397 | 133 | 871.7 | `0 / 0` | 通过 |
| `l10_4l_gnss_m8q` | 4L | compact | SparkFun Qwiic GNSS SAM-M8Q | 25.5×25.5 | 73 | 46 | 334 | 71 | 456.4 | `0 / 0`* | 通过 |
| `l11_4l_stepper_qfn` | 4L | compact | SparkFun Stepper TC78H670FTG | 15.3×20.4 | 44 | 18 | 108 | 33 | 137.7 | `0 / 0`* | 通过 |
| `l12_6l_lpddr4_testbed` | 6L | large | Antmicro LPDDR4 Testbed | 69.8×30.2 | 68 | 262 | 1498 | 248 | 957.2 | `0 / 0`* | 通过 |
| `l13_6l_xrp_controller` | 6L | large | SparkFun XRP Controller | 63.6×54.1 | 387 | 160 | 1630 | 510 | 2980.0 | `0 / 0` | 通过 |
| `l14_4l_pico_ice` | 4L | large | tinyVision.ai pico-ice (Rev3) | 23.0×61.1 | 101 | 98 | 1689 | 189 | 2289.4 | `0 / 0` | 通过 |

*\* 说明：`l5`（11）、`l6`（1）、`l10`（8）带有上游封装库自带的连接器/安装孔固有 DRC（`exempt_footprint_intrinsic_drc: true`，不涉及任何走线或过孔）；`l11` 与 `l12` 原板自带多边形铜区重叠（`known_oracle_exemptions: [zones_intersect]`）。*

---

## 快速开始

### 运行条件

- **KiCad 10**（自带 `kicad-cli` 与含 `pcbnew`、`PyYAML` 的 Python；如需 `--render-dir` 导出看图 PNG，需安装 `Pillow`）
- **Git**

### 1. 下载 14 块开源板语料

```bash
python3 scripts/fetch_corpus.py --board all --queue all
```

### 2. 运行裁判自检测试

```bash
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"$PY" tests/test_judge_unit.py
```

### 3. 直接给任意一块已布好的板子打分

```bash
"$PY" judge/kicad_judge.py \
  --pcb .oss_cache/l1_2l_sensor/Hardware/SparkFun_Qwiic_IMU_BMI330.kicad_pcb \
  --board-id l1_2l_sensor
```

### 4. 接入 FreeRouting、TraceForge 或自定义布线器

```bash
# FreeRouting（需自备 Java 与 freerouting.jar）
export FREEROUTING_JAR=/path/to/freerouting.jar
"$PY" judge/evaluate.py --runner freerouting --mode s2 --board l1_2l_sensor --output /tmp/fr_l1_s2.json

# TraceForge（需指定外部 TRACEFORGE_ROOT 与 TRACEFORGE_BIN）
export TRACEFORGE_ROOT=/path/to/traceforge
export TRACEFORGE_BIN=/path/to/router-cli
"$PY" judge/evaluate.py --runner traceforge --mode s2 --board l1_2l_sensor --seeds 3 --output /tmp/tf_l1_s2.json

# 任意自定义命令行布线器（接口规范见 runners/contract.md）
"$PY" judge/evaluate.py \
  --runner custom \
  --runner-cmd "python3 /path/to/my_router.py --input-pcb {input_pcb} --output-pcb {output_pcb} --mode {mode} --board-id {board_id} --seed {seed}" \
  --mode s2 \
  --board l1_2l_sensor \
  --output /tmp/custom_l1_s2.json
```

---

## GPSX LAB 开源硬件工具链

| 项目 | 定位与分工 | 核心能力 | 开源协议 |
| :--- | :--- | :--- | :---: |
| **[OhMyHardware](https://github.com/GPSX-LAB/ohmyhardware)** | 硬件概念定义与外观对齐 | 单一 `ProductSpec` JSON 联动 3D 外壳、手绘草图、PCB 空间干涉校验、屏幕 UX 模拟与离线 HTML 规格书。 | `MIT` |
| **[TraceForge](https://github.com/GPSX-LAB/traceforge)** | KiCad 10 布线适配与差分 DRC | 确定性 `pcbnew` 桥接、`JSON IR v1.0` 契约、`/tmp` 三件套安全暂存、丝印求解器与 `router-cli` 安装器。 | `MIT` |
| **Open PCB Routing Benchmarks** *（本仓库）* | 中立 14 板布线公平基准 | 路由无关 KiCad 10 官方 DRC + `99 mm` 金丝雀裁判、`S1`/`S2` 考题、人类原板基线与通用选手接口。 | `MIT` |

---

## 仓库目录

```text
open-pcb-routing-benchmarks/
├── manifest/corpus_manifest.yaml   # 14 块开源板锁版本清单 + 嘉立创 DFM 门槛
├── scripts/fetch_corpus.py         # 按精确 Commit SHA 拉取原板 -> .oss_cache/（不入库）
├── judge/
│   ├── kicad_judge.py              # 独立 KiCad 10 裁判 + 99mm 探针 + 隐铜图导出
│   ├── strip_board.py              # 确定性 S1/S2 剥铜出题器
│   ├── staged_board.py             # /tmp 三件套安全暂存与重铺铜皮
│   └── evaluate.py                 # 多选手、多种子评测主控
├── runners/
│   ├── contract.md                 # 第三方布线器通用 CLI 接入契约
│   ├── oracle_runner.py            # 人类原板基线运行器
│   ├── freerouting_runner.py       # FreeRouting DSN/SES 桥接器
│   └── traceforge_runner.py        # 外部 TraceForge 适配器
├── results/
│   ├── schema.json                 # 评测输出 JSON Schema（v1.0）
│   └── oracle_baseline.json        # 14 块板 KiCad 10.0.6 实测原板基线
├── docs/assets/                    # 中英 Banner、流程图与实板过程产物 PNG
├── tests/test_judge_unit.py        # 单元测试与 KiCad 10 集成测试
└── LICENSE                         # MIT 开源协议（GPSX LAB LLC）
```

---

## 开源协议与参与贡献

- 本仓库基准脚本、评测裁判与基线数据采用 **[MIT License](./LICENSE)**（`Copyright (c) 2026 GPSX LAB LLC`）。
- 通过 `scripts/fetch_corpus.py` 拉取的上游开源电路板保留各自原仓库协议（`MIT`、`Apache-2.0`、`CC-BY-SA-4.0`），详见 [`manifest/corpus_manifest.yaml`](./manifest/corpus_manifest.yaml)。
- 欢迎补充新的开源板卡或提交第三方布线器实测成绩，请参考 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。
