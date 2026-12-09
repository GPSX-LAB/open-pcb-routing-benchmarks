#!/usr/bin/env python3
"""Human Oracle baseline runner (copies unstripped input triplet to output)."""

from __future__ import annotations

import argparse
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
JUDGE_DIR = REPO_ROOT / "judge"
if str(JUDGE_DIR) not in sys.path:
    sys.path.insert(0, str(JUDGE_DIR))

from staged_board import stage_board_triplet  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Human Oracle pass-through runner")
    parser.add_argument("--check", action="store_true", help="Verify runner readiness and exit")
    parser.add_argument("--input-pcb", type=pathlib.Path)
    parser.add_argument("--output-pcb", type=pathlib.Path)
    parser.add_argument("--mode", default="oracle")
    parser.add_argument("--board-id", default="")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    if args.check:
        print("oracle_runner: ready")
        return 0
    if not args.input_pcb or not args.output_pcb:
        parser.error("--input-pcb and --output-pcb are required unless --check is passed")

    stage_board_triplet(args.input_pcb, args.output_pcb.parent, new_name=args.output_pcb.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
