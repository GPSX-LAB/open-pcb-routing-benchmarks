# Open PCB Routing Benchmarks

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A reproducible, **router-agnostic** KiCad 10 PCB routing benchmark suite across **14 pinned open-source boards** (2-layer, 4-layer, and 6-layer), graded deterministically with `kicad-cli pcb drc`, a `.kicad_dru` rule-compilation canary probe, HPWL detour metrics, and JLCPCB standard DFM checks.

Built by **[GPSX LAB LLC](https://gpsx.io)** (`@gpsxlab`) to evaluate any PCB autorouter—human baselines, [FreeRouting](https://github.com/freerouting/freerouting), [TraceForge](https://github.com/GPSX-LAB/traceforge), academic RL/ML routers, or custom engines—on equal footing without proprietary board bias.

---

## Why This Repo Exists

Most PCB routing benchmarks either rely on synthetic grid toy problems or embed solver-specific assumptions inside the grading script. **Open PCB Routing Benchmarks** separates the benchmark into three strict layers:

1. **Pinned Real-World KiCad Corpus (`manifest/corpus_manifest.yaml`)**: 14 open-hardware boards (`MIT`, `Apache-2.0`, `CC-BY-SA-4.0`) pinned by exact Git commit SHA and fetched on demand into `.oss_cache/` (zero third-party board files committed here).
2. **Deterministic KiCad 10 Judge (`judge/kicad_judge.py`)**: Evaluates any routed `.kicad_pcb` triplet (`.kicad_pcb` + `.kicad_pro` + `.kicad_dru`) with `kicad-cli pcb drc --severity-all --refill-zones`, a `99 mm` DRU compilation canary probe, wirelength/via/detour statistics, and optional hidden-ground copper renders.
3. **Fair-Play Runner Contract (`runners/contract.md`)**: Any router CLI can plug in for `S1` (local hotspot ripup & reroute) or `S2` (fixed placement, full non-locked copper reroute). Before grading, `judge/evaluate.py` restores the original `.kicad_pro` and `.kicad_dru` files so contenders cannot weaken design rules.

---

## Measured Human Oracle Baseline (KiCad 10.0.6)

Measured on `Darwin arm64` with KiCad `10.0.6` (`results/oracle_baseline.json`, `14/14` gate pass, `dru_compiled = true`, `jlc_standard_ready = true` across all 14 boards):

| ID | L | Queue | Board | Size (mm) | FPs | Nets | Tracks | Vias | Length (mm) | Avg Detour | Fatal / Unconn | Intr / Silk | Time (s) |
| :--- | :---: | :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | ---: |
| `l1_2l_sensor` | 2L | compact | SparkFun Qwiic IMU BMI330 | 25.5×25.5 | 63 | 23 | 152 | 30 | 214.036 | 1.079 | `0 / 0` | `0 / 0` | 2.449 |
| `l2_dcdc_power` | 2L | compact | Smart Battery Charger | 54.939×30.073 | 27 | 17 | 195 | 26 | 495.587 | 1.228 | `0 / 0` | `0 / 0` | 2.436 |
| `l3_4l_mcu_qfn` | 4L | compact | SparkFun Thing Plus ESP32-S3 | 22.96×58.52 | 139 | 73 | 800 | 130 | 1442.678 | 1.112 | `0 / 0` | `0 / 0` | 3.416 |
| `l4_dense_interface` | 2L | compact | SparkFun BMV080 Breakout | 24.18×12.75 | 55 | 17 | 177 | 60 | 179.092 | 1.125 | `0 / 0` | `0 / 1` | 2.471 |
| `l5_4l_usbc_power` | 4L | compact | Antmicro USB-C Power Adapter | 21.936×52.531 | 124 | 71 | 600 | 229 | 437.651 | 0.955 | `0 / 0` | `11 / 33` | 3.737 |
| `l6_4l_audio_qfn` | 4L | compact | SparkFun Audio Player MY1690X | 25.5×25.5 | 74 | 40 | 254 | 66 | 351.328 | 1.113 | `0 / 0` | `1 / 2` | 2.633 |
| `l7_4l_touch_bga` | 4L | compact | SparkFun Red Vision Touch | 59.79×53.44 | 115 | 51 | 281 | 90 | 932.435 | 0.930 | `0 / 0` | `0 / 0` | 2.622 |
| `l8_4l_cam_hm01b0` | 4L | compact | SparkFun Camera HM01B0 | 22.96×35.66 | 115 | 34 | 227 | 78 | 438.624 | 1.003 | `0 / 0` | `0 / 0` | 2.607 |
| `l9_4l_imu_usbc` | 4L | compact | SparkFun IM19 IMU Breakout | 43.28×43.28 | 122 | 61 | 397 | 133 | 871.697 | 1.083 | `0 / 0` | `0 / 0` | 2.757 |
| `l10_4l_gnss_m8q` | 4L | compact | SparkFun Qwiic GNSS SAM-M8Q | 25.5×25.5 | 73 | 46 | 334 | 71 | 456.400 | 1.310 | `0 / 0` | `8 / 0` | 2.636 |
| `l11_4l_stepper_qfn` | 4L | compact | SparkFun Stepper TC78H670FTG | 15.34×20.42 | 44 | 18 | 108 | 33 | 137.673 | 0.972 | `0 / 0` | `0 / 0` | 2.605 |
| `l12_6l_lpddr4_testbed` | 6L | large | Antmicro LPDDR4 Testbed | 69.75×30.15 | 68 | 262 | 1498 | 248 | 957.242 | 1.135 | `0 / 0` | `0 / 0` | 4.389 |
| `l13_6l_xrp_controller` | 6L | large | SparkFun XRP Controller | 63.6×54.075 | 387 | 160 | 1630 | 510 | 2979.993 | 1.035 | `0 / 0` | `0 / 0` | 11.813 |
| `l14_4l_pico_ice` | 4L | large | tinyVision.ai pico-ice (Rev3) | 22.988×61.087 | 101 | 98 | 1689 | 189 | 2289.379 | 1.147 | `0 / 0` | `0 / 17` | 4.741 |

> **Notes on Oracle DRC Classification**:
> - `Intr` (`kicad_footprint_intrinsic_drc`) counts source-board footprint-internal items (such as pad-to-NPTH inside a connector or mounting-hole padstack) on boards with `exempt_footprint_intrinsic_drc: true` (`l5`, `l6`, `l10`), referencing no routed track or via.
> - `l11` and `l12` carry `known_oracle_exemptions: [zones_intersect]` for pre-existing overlapping zone polygons on the source boards.
> - `Avg Detour` is mean `(net_routed_length / net_HPWL)` across multi-pin routed nets; values `< 1.0` occur when copper zone pours connect pins without explicit point-to-point trace segments.

---

## Quick Start

### Prerequisites

- **KiCad 10** (`kicad-cli` + KiCad's bundled Python with `pcbnew` and `PyYAML`; optional `Pillow` for `--render-dir` hidden-ground PNGs)
- **Git** (to fetch pinned board SHAs)
- Optional contenders: Java + `freerouting.jar` for FreeRouting, or a local [TraceForge](https://github.com/GPSX-LAB/traceforge) install

### 1. Fetch Pinned Open-Source Boards

```bash
# Fetch compact queue (l1-l11) or all 14 boards into .oss_cache/
python3 scripts/fetch_corpus.py --board all --queue all
```

### 2. Run Unit & KiCad Integration Tests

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

### 4. Reproduce the 14-Board Human Oracle Baseline

```bash
"$PY" judge/evaluate.py \
  --runner oracle \
  --mode oracle \
  --board all \
  --queue all \
  --fab-profile jlc \
  --output results/oracle_baseline.json
```

---

## Evaluating Contender Routers (`S1` / `S2`)

### Benchmark Modes

- **`s1` (Hotspot Ripup & Reroute)**: Selects a deterministic high-density bounding box (`s1_mask.window_mm`), strips unlocked tracks/vias inside it, and grades restoration of full connectivity without breaking surrounding copper.
- **`s2` (Full Reroute, Fixed Placement)**: Strips all non-locked tracks and vias across the board while preserving component placement, mounting holes, keepouts, and copper zone outlines.

### Built-In Runner Adapters

- **FreeRouting** (via `pcbnew.ExportSpecctraDSN` -> `java -jar` -> `pcbnew.ImportSpecctraSES`):
  ```bash
  export FREEROUTING_JAR=/path/to/freerouting.jar
  "$PY" runners/freerouting_runner.py --check
  "$PY" judge/evaluate.py --runner freerouting --mode s2 --board l1_2l_sensor --output /tmp/fr_l1_s2.json
  ```
- **TraceForge** (external install via `TRACEFORGE_ROOT` + `TRACEFORGE_BIN`):
  ```bash
  export TRACEFORGE_ROOT=/path/to/traceforge
  export TRACEFORGE_BIN=/path/to/router-cli
  "$PY" runners/traceforge_runner.py --check
  "$PY" judge/evaluate.py --runner traceforge --mode s2 --board l1_2l_sensor --seeds 3 --output /tmp/tf_l1_s2.json
  ```
- **Custom Router CLI** (see [`runners/contract.md`](runners/contract.md)):
  ```bash
  "$PY" judge/evaluate.py \
    --runner custom \
    --runner-cmd "python3 /path/to/my_router.py --input-pcb {input_pcb} --output-pcb {output_pcb} --mode {mode} --board-id {board_id} --seed {seed}" \
    --mode s2 \
    --board l1_2l_sensor \
    --output /tmp/custom_l1_s2.json
  ```

---

## Repository Structure

```text
open-pcb-routing-benchmarks/
├── manifest/corpus_manifest.yaml   # 14 pinned OSS KiCad boards + JLCPCB DFM thresholds
├── scripts/fetch_corpus.py         # Exact-SHA corpus fetcher -> .oss_cache/ (gitignored)
├── judge/
│   ├── kicad_judge.py              # Router-agnostic KiCad 10 DRC + DRU canary + metrics
│   ├── strip_board.py              # Deterministic S1/S2 copper stripper
│   ├── staged_board.py             # Safe /tmp triplet staging & zone-fill helpers
│   └── evaluate.py                 # Multi-runner, multi-seed evaluation orchestrator
├── runners/
│   ├── contract.md                 # Fair-play CLI contract for third-party routers
│   ├── oracle_runner.py            # Human-routed reference baseline
│   ├── freerouting_runner.py       # Specctra DSN/SES bridge for FreeRouting
│   └── traceforge_runner.py        # External TraceForge adapter
├── results/
│   ├── schema.json                 # JSON Schema (schema_version = "1.0")
│   └── oracle_baseline.json        # Measured 14-board KiCad 10.0.6 Oracle baseline
├── tests/test_judge_unit.py        # Unit + KiCad 10 integration tests
├── CONTRIBUTING.md
└── LICENSE                         # MIT License (GPSX LAB LLC)
```

---

## License

All benchmark harness code, manifest metadata, and baseline result files in this repository are licensed under the **[MIT License](LICENSE)** (`Copyright (c) 2026 GPSX LAB LLC`).

Third-party PCB designs fetched by `scripts/fetch_corpus.py` retain their original upstream open-hardware licenses (`MIT`, `Apache-2.0`, `CC-BY-SA-4.0`) as recorded in `manifest/corpus_manifest.yaml`.
