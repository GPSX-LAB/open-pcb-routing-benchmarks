# Runner CLI Contract

Any PCB router contender can participate in **Open PCB Routing Benchmarks** by implementing a command matching this CLI interface:

```bash
<runner-cmd> \
  --input-pcb /path/to/stripped_board.kicad_pcb \
  --output-pcb /path/to/routed_board.kicad_pcb \
  --mode s2 \
  --board-id l3_4l_mcu_qfn \
  [--seed 1]
```

## Required Arguments

- `--input-pcb <path>`: Stripped `.kicad_pcb` inside a temporary directory containing matching `.kicad_pro` and `.kicad_dru` companion files.
- `--output-pcb <path>`: Destination path where the routed `.kicad_pcb` must be written.
- `--mode <s1|s2>`:
  - `s1`: Local hotspot window stripped; restore full connectivity while preserving all surrounding traces and locked items.
  - `s2`: All non-locked traces/vias stripped; perform full board routing (`F.Cu`..`B.Cu`) while respecting locked items and zones.
- `--board-id <id>`: Manifest board identifier (for logging/diagnostics only — hardcoding per-board rules or coordinates is disqualifying).
- `--seed <int>` *(optional)*: Perturbation or random seed for multi-run median/IQR evaluation.

## Fair-Play & Invariant Rules

1. **Do not weaken design rules**: `judge/evaluate.py` restores the original `.kicad_pro` and `.kicad_dru` files before running `kicad-cli pcb drc`.
2. **Placement is fixed (`S1`/`S2`)**: Footprints must not be moved, deleted, or rotated outside locked/fixed placement constraints.
3. **Zone integrity**: Preserve existing copper zone definitions. Runners may refill zones before saving; the judge always runs `ZONE_FILLER` and `kicad-cli pcb drc --refill-zones`.
4. **Exit code**: Return `0` on success with `--output-pcb` written; return non-zero on failure.

## Evaluating a Custom Runner

```bash
PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"$PY" judge/evaluate.py \
  --runner custom \
  --runner-cmd "python3 /path/to/my_router.py --input-pcb {input_pcb} --output-pcb {output_pcb} --mode {mode} --board-id {board_id} --seed {seed}" \
  --mode s2 \
  --board l1_2l_sensor \
  --output /tmp/my_router_l1_s2.json
```
