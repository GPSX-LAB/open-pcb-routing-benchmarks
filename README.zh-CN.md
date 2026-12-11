# <img src="./docs/assets/logo-spider.svg" width="44" height="44" align="absmiddle" alt="Open PCB Routing Benchmarks Logo" /> Open PCB Routing Benchmarks

[English](./README.md) · [项目是什么](#项目是什么) · [有什么用](#有什么用) · [能实现什么](#能实现什么) · [目前实现了什么](#目前实现了什么) · [实板效果与过程产物](#实板效果与开发过程产物) · [14 块板实测基线](#14-块开源板实测基线kicad-1006) · [快速开始](#快速开始)

![Open PCB Routing Benchmarks 开源 PCB 自动布线公平基准测试](./docs/assets/benchmark-banner-zh.svg)

<p align="center">
  <a href="https://www.kicad.org/"><img alt="KiCad 10" src="https://img.shields.io/badge/KiCad-10.0.6%20裁判-374151?style=for-the-badge&logo=kicad&logoColor=white&labelColor=111827"></a>
  <a href="./manifest/corpus_manifest.yaml"><img alt="14 块真实开源板" src="https://img.shields.io/badge/测试语料-14%20块真实开源板-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="./results/oracle_baseline.json"><img alt="人类原板 14/14 通过" src="https://img.shields.io/badge/人类原板基线-14%2F14%20通过-15803d?style=for-the-badge&labelColor=111827"></a>
  <a href="./LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="https://gpsx.io"><img alt="GPSX LAB" src="https://img.shields.io/badge/GPSX%20LAB-gpsx.io-2563eb?style=for-the-badge&labelColor=111827"></a>
</p>

## 项目是什么

**Open PCB Routing Benchmarks** 是一套中立的 PCB 自动布线实板基准库。它收集了 **14 块真实可打样的开源 KiCad 电路板**（覆盖 2 层、4 层和 6 层），统一用 **KiCad 10 官方 DRC（`kicad-cli pcb drc`）** 当裁判，让不同布线器在同一套标准下对比结果。

---

## 有什么用

很多布线工具只展示简化网格或挑过的双层小板成绩，看不出放到真实工程里能不能顺利打样。实际电路板有 BGA 逃逸、内电分割和严格的生产线距规则。本仓库锁定 14 块真实开源板和原厂设计规则，避免测试过程中悄悄放宽线距换取通过。

---

## 能实现什么

| 角色 | 能用它做什么 | 直接拿到什么结果 |
| :--- | :--- | :--- |
| **硬件工程师** | 把 [FreeRouting](https://github.com/freerouting/freerouting)、[TraceForge](https://github.com/GPSX-LAB/traceforge) 或其他布线工具放到同一批真实板上，直接对比人类原板。 | 明确的通过/失败结论（零短路、零未连飞线、是否过嘉立创工艺），以及隐藏地铜的逐层清晰看图。 |
| **自动布线 / EDA 开发者** | 在两种实战任务下跑分：**`S1`（局部拥堵区挖空重布）** 与 **`S2`（元件摆位不变、全板清空重布）**。 | 可复现的 JSON 指标：总走线长度、过孔数、绕行率与实际耗时。 |
| **AI / 算法研究者** | 按 [`runners/contract.md`](./runners/contract.md) 接入自己的求解器命令，不用重写 KiCad 解析与质检脚本。 | 防作弊规则保护：裁判在打分前会强制恢复原厂 `.kicad_pro` 与 `.kicad_dru` 文件。 |

---

## 目前实现了什么

- **14/14 人类原板实测通过**：已在 KiCad `10.0.6`（`Darwin arm64`）上完成全部 14 块原板测试。结果显示 `0` 致命违规、`0` 未连飞线、`14/14` 符合嘉立创（JLCPCB）标准工艺，且全部通过 `99 mm` 规则编译金丝雀自检（[`results/oracle_baseline.json`](./results/oracle_baseline.json)）。
- **内置四类运行器接口**：包含 **人类原板基线**（`oracle_runner.py`）、**FreeRouting**（`freerouting_runner.py`）、**TraceForge**（`traceforge_runner.py`）和通用命令行接口 `--runner custom`。
- **自动化裁判自检（`tests/test_judge_unit.py`）**：共含 `5` 项测试，覆盖清单完整性、DRC 违规分类、结果 Schema 与运行器参数（无 `.oss_cache` 时离线通过 `4` 项；运行 `fetch_corpus.py` 拉取语料后同步跑通 `l1_2l_sensor` `S1`/`S2` 与 `99 mm` 金丝雀集成检查）。

> **使用边界**：本仓库只提供中立的 KiCad 10 裁判工具、14 板锁版本清单与人类原板基线数据。参与对比的外部布线器（如 `freerouting.jar` 或 TraceForge 安装包）需由使用者自行准备，仓库内不打包第三方程序。

---

## 实板效果与开发过程产物

以下图片均由裁判脚本导出，已隐藏大面积地铜铺铜（`GROUND HIDDEN`），方便看清每根走线、过孔与潜在断点：

### 1. 四层 ESP32-S3 开发板布线演进（`l3_4l_mcu_qfn` · 顶层 `F.Cu`）

从开发过程里的关键总线骨架阶段，到自动整板重布（`S2`）完成，再到人类工程师原板对照：

| 过程产物：关键总线骨架 | 自动整板重布结果（`S2 After`） | 人类工程师原板（`Oracle`） |
| :---: | :---: | :---: |
| <img src="./docs/assets/showcase/l3_esp32s3_stage_bus_fcu.png" width="240" alt="ESP32-S3 关键总线骨架过程图" /> | <img src="./docs/assets/showcase/l3_esp32s3_auto_s2_fcu.png" width="240" alt="ESP32-S3 S2 自动重布结果" /> | <img src="./docs/assets/showcase/l3_esp32s3_oracle_fcu.png" width="240" alt="ESP32-S3 人类原板参考" /> |
| `340` 段走线 · `102` 过孔（先锁关键通道） | `464` 段走线 · `159` 过孔（整板 `S2` 收敛） | `491` 段走线 · `130` 过孔（`0` 违规 · `0` 未连） |

### 2. 紧凑型双层传感器板对照（`l1_2l_sensor` · 顶层 `F.Cu`）

`25.5 × 25.5 mm` 紧凑 2 层板（`SparkFun Qwiic IMU BMI330`）人类原板与自动重布 `S2` 对比：

| 人类工程师原板（`Oracle`） | 自动整板重布结果（`S2 After`） |
| :---: | :---: |
| <img src="./docs/assets/showcase/l1_2l_sensor_oracle_fcu.png" width="330" alt="BMI330 人类原板" /> | <img src="./docs/assets/showcase/l1_2l_sensor_auto_s2_fcu.png" width="330" alt="BMI330 自动重布结果" /> |
| 顶层 `101` 段走线（全板 `152` 段） · `30` 过孔 | 顶层 `61` 段走线 · `19` 过孔（过孔与表层走线更精简） |

### 3. 高难度六层板测试靶场（`queue: large` · 顶层 `F.Cu`）

检验高密度 BGA 逃逸与大板规模下的真实表现，防止只在 2 层小板上取巧：

| `l12_6l_lpddr4_testbed` · Antmicro LPDDR4 BGA 测试板（6 层） | `l13_6l_xrp_controller` · SparkFun XRP 机器人控制板（6 层） |
| :---: | :---: |
| <img src="./docs/assets/showcase/l12_6l_lpddr4_oracle_fcu.png" width="390" alt="Antmicro LPDDR4 6层板" /> | <img src="./docs/assets/showcase/l13_6l_xrp_oracle_fcu.png" width="360" alt="SparkFun XRP 6层控制板" /> |
| `68` 封装 · `262` 网络 · `1498` 走线 · `248` 过孔 | `387` 封装 · `160` 网络 · `1630` 走线 · `510` 过孔 |

---

## 评测流程

![Open PCB Routing Benchmarks 四步公平评测流程](./docs/assets/benchmark-workflow-zh.svg)

1. **只存清单不拷原板**：`scripts/fetch_corpus.py` 按精确 Git Commit SHA 将 14 块上游开源板拉取到被忽略目录 `.oss_cache/`，保持原始版权边界干净。
2. **两种贴近实战的考题**：
   - **`S1`（局部救急）**：挖空一块高密度热点区域（`8–12 mm`），要求布线器在不破坏周边走线的前提下重新接通。
   - **`S2`（整板重布）**：元件位置与铜区定义不变，清空非锁定走线与过孔后从头布通全板。
3. **规则锁定与金丝雀探针**：裁判打分前先恢复原板 `.kicad_pro` 与 `.kicad_dru`，并用临时副本注入 `99 mm` 规则验证 KiCad 确实编译了规则文件（`dru_compiled == true`），避免“规则未生效却报 0 错误”。

---

## 14 块开源板实测基线（KiCad 10.0.6）

以下为本机（`Darwin arm64`，KiCad `10.0.6`）实测 14 块未修改人类原板的成绩（数据来源：[`results/oracle_baseline.json`](./results/oracle_baseline.json)）：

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

### 3. 直接给已布好的板子打分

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

| 项目 | 定位 | 解决什么问题 | 协议 |
| :--- | :--- | :--- | :---: |
| **[OhMyHardware](https://github.com/GPSX-LAB/ohmyhardware)** | 硬件前期方案对齐 | 改一次 `ProductSpec` JSON，同步更新 3D 外壳、工程草图、PCB 空间检查与屏幕预览，并导出单文件离线 HTML 规格书。 | `MIT` |
| **[TraceForge](https://github.com/GPSX-LAB/traceforge)** | KiCad 10 PCB 自动布线器 | 直接读写 KiCad 10 完成自动布线，不依赖 Java 或 DSN/SES 中转，安全暂存规则并用 `kicad-cli` DRC 逐项核对。 | `MIT` |
| **Open PCB Routing Benchmarks** *（本仓库）* | 14 板中立布线评测 | 用 14 块真实开源 KiCad 板（2/4/6 层）和 KiCad 10 官方 DRC 给各类布线器公平打分，含 `99 mm` 金丝雀防作弊检查与 `S1`/`S2` 任务。 | `MIT` |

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
├── docs/assets/                    # 蜘蛛 Logo、中英 Banner、流程图与实板过程产物 PNG
├── tests/test_judge_unit.py        # 单元测试与 KiCad 10 集成测试
└── LICENSE                         # MIT 开源协议（GPSX LAB LLC）
```

---

## 开源协议与参与贡献

- 本仓库基准脚本、评测裁判与基线数据采用 **[MIT License](./LICENSE)**（`Copyright (c) 2026 GPSX LAB LLC`）。
- 通过 `scripts/fetch_corpus.py` 拉取的上游开源电路板保留各自原仓库协议（`MIT`、`Apache-2.0`、`CC-BY-SA-4.0`），详见 [`manifest/corpus_manifest.yaml`](./manifest/corpus_manifest.yaml)。
- 欢迎补充新的开源板卡或提交第三方布线器实测成绩，请参考 [`CONTRIBUTING.md`](./CONTRIBUTING.md)。
