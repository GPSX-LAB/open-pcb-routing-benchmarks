# Contributing to Open PCB Routing Benchmarks

We welcome new open-source KiCad boards, third-party router runners, and reproducible benchmark baselines.

## Adding a Board to the Corpus

Every board in `manifest/corpus_manifest.yaml` must meet these criteria:

1. **Verifiable Open-Source License**: Explicit OSI-approved or CERN/CC-BY-SA hardware license (`MIT`, `Apache-2.0`, `CERN-OHL-*`, `CC-BY-SA-4.0`, etc.). No non-commercial (`*-NC*`) or proprietary designs.
2. **Pinned Commit SHA**: Provide a 40-character `commit_sha` and `pcb_relpath` so `scripts/fetch_corpus.py` reproduces the exact board revision.
3. **Clean Human Oracle Baseline**: Under `judge/kicad_judge.py` with KiCad 10 `kicad-cli pcb drc --severity-all --refill-zones`, the unmodified board must pass with `kicad_fatal_routing_drc == 0` and `kicad_unconnected == 0` (any board-intrinsic connector/Zone overlap must be documented explicitly in `exempt_footprint_intrinsic_drc` or `known_oracle_exemptions`).

## Submitting a Router Contender

1. Implement the CLI contract in [`runners/contract.md`](./runners/contract.md).
2. Run `judge/evaluate.py` across the `compact` queue (`l1`–`l11`, ideally `--seeds 3` or higher) and `large` queue (`l12`–`l14`) if supported.
3. Include KiCad version, host OS/CPU, wall-clock timing, and full pass/fail counts (including failed runs and DRC breakdown) without cherry-picking.
