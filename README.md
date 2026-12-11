# <img src="./docs/assets/logo-spider.svg" width="44" height="44" align="absmiddle" alt="Open PCB Routing Benchmarks Logo" /> Open PCB Routing Benchmarks

[中文](./README.zh-CN.md) · [What It Is](#what-it-is) · [Why Use It](#why-use-it) · [What It Can Do](#what-it-can-do) · [What Is Working Today](#what-is-working-today) · [Visual Proof](#visual-proof-real-boards-and-routing-artifacts) · [Verified Baseline](#14-board-verified-baseline-kicad-1006) · [Quick Start](#quick-start)

![Open PCB Routing Benchmarks Fair Evaluation Suite for PCB Auto-Routers](./docs/assets/benchmark-banner.svg)

<p align="center">
  <a href="https://www.kicad.org/"><img alt="KiCad 10" src="https://img.shields.io/badge/KiCad-10.0.6%20Judge-374151?style=for-the-badge&logo=kicad&logoColor=white&labelColor=111827"></a>
  <a href="./manifest/corpus_manifest.yaml"><img alt="14 Real Boards" src="https://img.shields.io/badge/Corpus-14%20OSS%20Boards-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="./results/oracle_baseline.json"><img alt="Oracle 14/14 PASS" src="https://img.shields.io/badge/Human%20Oracle-14%2F14%20PASS-15803d?style=for-the-badge&labelColor=111827"></a>
  <a href="./LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-374151?style=for-the-badge&labelColor=111827"></a>
  <a href="https://gpsx.io"><img alt="GPSX LAB" src="https://img.shields.io/badge/GPSX%20LAB-gpsx.io-2563eb?style=for-the-badge&labelColor=111827"></a>
</p>

## What It Is

**Open PCB Routing Benchmarks** is an open, router-neutral test suite for PCB auto-routers. It evaluates **any** PCB routing tool on **14 real, manufacturable open-source KiCad boards** (2-layer, 4-layer, and 6-layer) using KiCad 10's official manufacturing check (`kicad-cli pcb drc`) as the sole referee.

---

## Why Use It

Many router demos only report results on synthetic grid puzzles or hand-picked 2-layer breakouts. Those numbers rarely show whether a tool handles real BGA escapes, split planes, tight keepouts, and factory clearance rules. This suite locks 14 upstream open-source boards and enforces their original `.kicad_pro` and `.kicad_dru` design rules so no contender can pass by loosening clearances.

---

## What It Can Do

| Who You Are | What You Can Do | What You Get Out |
| :--- | :--- | :--- |
| **Hardware Engineer** | Compare [FreeRouting](https://github.com/freerouting/freerouting), [TraceForge](https://github.com/GPSX-LAB/traceforge), or a custom router against human-routed reference boards on real designs. | Clear pass/fail scores (`0` shorts, `0` missing wires, JLCPCB factory-ready check) plus copper-only images for visual inspection. |
| **Auto-Router / EDA Builder** | Test your engine on two practical workloads: **`S1`** (fix one crowded hotspot) and **`S2`** (reroute an entire board from scratch with parts fixed). | Reproducible JSON metrics (wire length, via count, detour efficiency, wall-clock time) across 2L, 4L, and 6L boards. |
| **AI / ML Researcher** | Plug in any solver CLI via [`runners/contract.md`](./runners/contract.md) without writing KiCad boilerplate. | Rule-lock enforcement: original `.kicad_pro` and `.kicad_dru` files are restored before grading so clearance rules stay intact. |

---

## What Is Working Today

- **14/14 Human Reference Boards Pass**: Every board in [`manifest/corpus_manifest.yaml`](./manifest/corpus_manifest.yaml) ran through KiCad `10.0.6` (`Darwin arm64`) with `0` fatal routing errors, `0` missing connections, `14/14` JLCPCB standard DFM pass, and `14/14` `99 mm` rule-compilation sanity passes ([`results/oracle_baseline.json`](./results/oracle_baseline.json)).
- **Four Runner Adapters Included**: Ready-to-run adapters for **Human Oracle** (`runners/oracle_runner.py`), **FreeRouting** (`runners/freerouting_runner.py`), **TraceForge** (`runners/traceforge_runner.py`), and any external `--runner custom` CLI.
- **Automated Judge Test Suite (`tests/test_judge_unit.py`)**: Contains `5` automated checks covering manifest integrity, DRC classification, schema validation, runner flags, and live KiCad 10 `S1`/`S2` + `99 mm` canary verification (`4` run offline; the live board check runs once `fetch_corpus.py` populates `.oss_cache`).

> **Scope Note**: This repository ships the neutral KiCad 10 judge, board manifest, and verified 14-board Human Oracle baseline (`results/oracle_baseline.json`). External contenders (`freerouting.jar` or a TraceForge install) must be supplied by the user; no third-party solver binaries are bundled here.

---

## Visual Proof: Real Boards and Routing Artifacts

All renders below hide solid ground copper pours (`GROUND HIDDEN`) so you can inspect every trace, via, pad, and potential stub directly.

### 1. 4-Layer ESP32-S3 Routing Progression (`l3_4l_mcu_qfn`, Top Copper `F.Cu`)

Comparison across an intermediate bus skeleton during development, a completed automated `S2` reroute, and the original human layout:

| In-Progress Bus Skeleton | Automated Full Reroute (`S2 After`) | Original Human Reference (`Oracle`) |
| :---: | :---: | :---: |
| <img src="./docs/assets/showcase/l3_esp32s3_stage_bus_fcu.png" width="240" alt="ESP32-S3 bus skeleton F.Cu" /> | <img src="./docs/assets/showcase/l3_esp32s3_auto_s2_fcu.png" width="240" alt="ESP32-S3 S2 automated reroute F.Cu" /> | <img src="./docs/assets/showcase/l3_esp32s3_oracle_fcu.png" width="240" alt="ESP32-S3 Human Oracle F.Cu" /> |
| `340` tracks · `102` vias (bus skeleton locked before full fill) | `464` tracks · `159` vias (full `S2` completion) | `491` tracks · `130` vias (`0` fatal DRC · `0` unconn) |

### 2. Compact 2-Layer Sensor Board (`l1_2l_sensor`, Top Copper `F.Cu`)

Side-by-side comparison on a `25.5 x 25.5 mm` 2-layer IMU board (`SparkFun Qwiic IMU BMI330`):

| Original Human Reference (`Oracle`) | Automated Full Reroute (`S2 After`) |
| :---: | :---: |
| <img src="./docs/assets/showcase/l1_2l_sensor_oracle_fcu.png" width="330" alt="BMI330 Human Oracle F.Cu" /> | <img src="./docs/assets/showcase/l1_2l_sensor_auto_s2_fcu.png" width="330" alt="BMI330 Automated S2 F.Cu" /> |
| `101` F.Cu tracks (`152` total) · `30` vias | `61` F.Cu tracks · `19` vias (shorter surface routing) |

### 3. Hard 6-Layer Boards (`queue: large`, Top Copper `F.Cu`)

High-density BGA and robotics controller targets included to test scaling beyond simple 2L/4L boards:

| `l12_6l_lpddr4_testbed`: Antmicro LPDDR4 Testbed (6L) | `l13_6l_xrp_controller`: SparkFun XRP Controller (6L) |
| :---: | :---: |
| <img src="./docs/assets/showcase/l12_6l_lpddr4_oracle_fcu.png" width="390" alt="Antmicro LPDDR4 Testbed 6L F.Cu" /> | <img src="./docs/assets/showcase/l13_6l_xrp_oracle_fcu.png" width="360" alt="SparkFun XRP Controller 6L F.Cu" /> |
| `68` footprints · `262` nets · `1498` tracks · `248` vias | `387` footprints · `160` nets · `1630` tracks · `510` vias |

---

## How Evaluation Works

![How Open PCB Routing Benchmarks Works](./docs/assets/benchmark-workflow.svg)

1. **Same Real Boards**: `scripts/fetch_corpus.py` clones the exact pinned commit SHA of each board into `.oss_cache/`. No third-party PCB files are committed to this repository.
2. **Two Practical Workloads**:
   - **`S1` (Local Fix)**: Clears copper inside one dense hotspot window (`8-12 mm`) and requires the router to reconnect everything without disturbing surrounding traces.
   - **`S2` (Full Reroute)**: Strips all unlocked tracks and vias while keeping component placement and copper zone definitions intact.
3. **Rule-Lock and Sanity Canary**: Before running `kicad-cli pcb drc --severity-all --refill-zones`, `judge/evaluate.py` restores the original `.kicad_pro` and `.kicad_dru` files and runs an isolated `99 mm` clearance canary check (`dru_compiled == true`) so silent rule-check failures cannot slip through.

---

## 14-Board Verified Baseline (KiCad 10.0.6)

Measured on `Darwin arm64` across all 14 unmodified Human Oracle boards ([`results/oracle_baseline.json`](./results/oracle_baseline.json)):

| ID | Layers | Queue | Board Name | Size (mm) | Parts | Nets | Tracks | Vias | Wire (mm) | Fatal / Missing | JLC Ready |
| :--- | :---: | :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `l1_2l_sensor` | 2L | compact | SparkFun Qwiic IMU BMI330 | 25.5×25.5 | 63 | 23 | 152 | 30 | 214.0 | `0 / 0` | Yes |
| `l2_dcdc_power` | 2L | compact | Smart Battery Charger | 54.9×30.1 | 27 | 17 | 195 | 26 | 495.6 | `0 / 0` | Yes |
| `l3_4l_mcu_qfn` | 4L | compact | SparkFun Thing Plus ESP32-S3 | 23.0×58.5 | 139 | 73 | 800 | 130 | 1442.7 | `0 / 0` | Yes |
| `l4_dense_interface` | 2L | compact | SparkFun BMV080 Breakout | 24.2×12.8 | 55 | 17 | 177 | 60 | 179.1 | `0 / 0` | Yes |
| `l5_4l_usbc_power` | 4L | compact | Antmicro USB-C Power Adapter | 21.9×52.5 | 124 | 71 | 600 | 229 | 437.7 | `0 / 0`* | Yes |
| `l6_4l_audio_qfn` | 4L | compact | SparkFun Audio Player MY1690X | 25.5×25.5 | 74 | 40 | 254 | 66 | 351.3 | `0 / 0`* | Yes |
| `l7_4l_touch_bga` | 4L | compact | SparkFun Red Vision Touch | 59.8×53.4 | 115 | 51 | 281 | 90 | 932.4 | `0 / 0` | Yes |
| `l8_4l_cam_hm01b0` | 4L | compact | SparkFun Camera HM01B0 | 23.0×35.7 | 115 | 34 | 227 | 78 | 438.6 | `0 / 0` | Yes |
| `l9_4l_imu_usbc` | 4L | compact | SparkFun IM19 IMU Breakout | 43.3×43.3 | 122 | 61 | 397 | 133 | 871.7 | `0 / 0` | Yes |
| `l10_4l_gnss_m8q` | 4L | compact | SparkFun Qwiic GNSS SAM-M8Q | 25.5×25.5 | 73 | 46 | 334 | 71 | 456.4 | `0 / 0`* | Yes |
| `l11_4l_stepper_qfn` | 4L | compact | SparkFun Stepper TC78H670FTG | 15.3×20.4 | 44 | 18 | 108 | 33 | 137.7 | `0 / 0`* | Yes |
| `l12_6l_lpddr4_testbed` | 6L | large | Antmicro LPDDR4 Testbed | 69.8×30.2 | 68 | 262 | 1498 | 248 | 957.2 | `0 / 0`* | Yes |
| `l13_6l_xrp_controller` | 6L | large | SparkFun XRP Controller | 63.6×54.1 | 387 | 160 | 1630 | 510 | 2980.0 | `0 / 0` | Yes |
| `l14_4l_pico_ice` | 4L | large | tinyVision.ai pico-ice (Rev3) | 23.0×61.1 | 101 | 98 | 1689 | 189 | 2289.4 | `0 / 0` | Yes |

*\* Notes: `l5` (11), `l6` (1), and `l10` (8) carry footprint-intrinsic connector or mounting-hole DRC items in the upstream library (`exempt_footprint_intrinsic_drc: true`, involving zero tracks or vias). `l11` and `l12` carry `known_oracle_exemptions: [zones_intersect]` for overlapping source zone polygons.*

---

## Quick Start

### Requirements

- **KiCad 10** (`kicad-cli` plus KiCad's bundled Python with `pcbnew` and `PyYAML`; `Pillow` optional for `--render-dir`)
- **Git**

### 1. Download the 14 Pinned Boards

```bash
python3 scripts/fetch_corpus.py --board all --queue all
```

### 2. Run the Judge Tests

```bash
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"$PY" tests/test_judge_unit.py
```

### 3. Grade Any Routed Board Directly

```bash
"$PY" judge/kicad_judge.py \
  --pcb .oss_cache/l1_2l_sensor/Hardware/SparkFun_Qwiic_IMU_BMI330.kicad_pcb \
  --board-id l1_2l_sensor
```

### 4. Plug In FreeRouting, TraceForge, or Your Own Router

```bash
# FreeRouting (requires Java + freerouting.jar)
export FREEROUTING_JAR=/path/to/freerouting.jar
"$PY" judge/evaluate.py --runner freerouting --mode s2 --board l1_2l_sensor --output /tmp/fr_l1_s2.json

# TraceForge (requires external TRACEFORGE_ROOT + TRACEFORGE_BIN)
export TRACEFORGE_ROOT=/path/to/traceforge
export TRACEFORGE_BIN=/path/to/router-cli
"$PY" judge/evaluate.py --runner traceforge --mode s2 --board l1_2l_sensor --seeds 3 --output /tmp/tf_l1_s2.json

# Any custom router CLI (see runners/contract.md)
"$PY" judge/evaluate.py \
  --runner custom \
  --runner-cmd "python3 /path/to/my_router.py --input-pcb {input_pcb} --output-pcb {output_pcb} --mode {mode} --board-id {board_id} --seed {seed}" \
  --mode s2 \
  --board l1_2l_sensor \
  --output /tmp/custom_l1_s2.json
```

---

## GPSX LAB Hardware and EDA Ecosystem

| Project | Role | What It Solves | License |
| :--- | :--- | :--- | :---: |
| **[OhMyHardware](https://github.com/GPSX-LAB/ohmyhardware)** | Early Product Spec Alignment | Syncs 3D enclosures, 2D engineering sketches, PCB clearance checks, screen states, and offline HTML spec exports from one `ProductSpec` JSON file. | `MIT` |
| **[TraceForge](https://github.com/GPSX-LAB/traceforge)** | KiCad 10 PCB Auto-Router | Routes KiCad 10 boards without Java or DSN/SES roundtrips, stages rules safely in `/tmp`, cleans silkscreen, and verifies against `kicad-cli` DRC. | `MIT` |
| **Open PCB Routing Benchmarks** *(this repository)* | 14-Board Fair Benchmark | Grades any PCB router on 14 real open-source KiCad boards (2L/4L/6L) using KiCad 10 official DRC, `99 mm` canary checks, and `S1`/`S2` tasks. | `MIT` |

---

## Repository Structure

```text
open-pcb-routing-benchmarks/
├── manifest/corpus_manifest.yaml   # 14 pinned OSS KiCad boards + JLCPCB DFM thresholds
├── scripts/fetch_corpus.py         # Exact-SHA corpus fetcher -> .oss_cache/ (gitignored)
├── judge/
│   ├── kicad_judge.py              # Standalone KiCad 10 DRC + 99mm canary + geometry + PNG renderer
│   ├── strip_board.py              # Deterministic S1/S2 copper stripper
│   ├── staged_board.py             # Safe /tmp triplet staging & zone-fill helpers
│   └── evaluate.py                 # Multi-runner, multi-seed evaluation orchestrator
├── runners/
│   ├── contract.md                 # Simple CLI contract for plugging in any router
│   ├── oracle_runner.py            # Human-routed reference baseline
│   ├── freerouting_runner.py       # Specctra DSN/SES bridge for FreeRouting
│   └── traceforge_runner.py        # External TraceForge adapter
├── results/
│   ├── schema.json                 # Report JSON Schema (v1.0)
│   └── oracle_baseline.json        # Measured 14-board KiCad 10.0.6 Human Oracle baseline
├── docs/assets/                    # Spider logo, bilingual banners, workflow SVGs & showcase PNGs
├── tests/test_judge_unit.py        # Automated unit & KiCad 10 integration tests
└── LICENSE                         # MIT License (GPSX LAB LLC)
```

---

## License and Credits

- Benchmark harness, scripts, and baseline JSONs: **[MIT License](./LICENSE)** (Copyright (c) 2026 GPSX LAB LLC).
- Upstream PCB designs fetched by `scripts/fetch_corpus.py` keep their original open-hardware licenses (`MIT`, `Apache-2.0`, `CC-BY-SA-4.0`) as listed in [`manifest/corpus_manifest.yaml`](./manifest/corpus_manifest.yaml).
- Want to add a board or submit your router's results? See [`CONTRIBUTING.md`](./CONTRIBUTING.md).
