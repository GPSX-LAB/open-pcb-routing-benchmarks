#!/usr/bin/env python3
"""External TraceForge contender runner adapter conforming to `runners/contract.md`.

Invokes an existing local TraceForge installation (`TRACEFORGE_ROOT` + `TRACEFORGE_BIN` or
`--traceforge-root`) without bundling TraceForge internals in this benchmark repository.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
JUDGE_DIR = REPO_ROOT / "judge"
if str(JUDGE_DIR) not in sys.path:
    sys.path.insert(0, str(JUDGE_DIR))

from staged_board import stage_board_triplet  # noqa: E402


def _find_traceforge_root(explicit: pathlib.Path | None = None) -> pathlib.Path | None:
    candidates = [
        explicit,
        pathlib.Path(os.environ["TRACEFORGE_ROOT"]) if os.environ.get("TRACEFORGE_ROOT") else None,
        REPO_ROOT.parent / "traceforge",
        REPO_ROOT.parent / "traceforge-core",
    ]
    for cand in candidates:
        if cand is not None and (cand / "adapters" / "kicad-python" / "router_bridge.py").exists():
            return cand
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="TraceForge contender runner adapter")
    parser.add_argument("--check", action="store_true", help="Check TraceForge adapter & binary availability")
    parser.add_argument("--traceforge-root", type=pathlib.Path, default=None)
    parser.add_argument("--router-bin", type=pathlib.Path, default=None)
    parser.add_argument("--input-pcb", type=pathlib.Path)
    parser.add_argument("--output-pcb", type=pathlib.Path)
    parser.add_argument("--mode", choices=("s1", "s2"), default="s2")
    parser.add_argument("--board-id", default="")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    tf_root = _find_traceforge_root(args.traceforge_root)
    tf_bin = args.router_bin or (
        pathlib.Path(os.environ["TRACEFORGE_BIN"]) if os.environ.get("TRACEFORGE_BIN") else None
    )
    if tf_bin is None and tf_root is not None:
        for rel in ("bin/router-cli", "target/release/router-cli"):
            cand = tf_root / rel
            if cand.exists():
                tf_bin = cand
                break

    if args.check:
        print(
            f"traceforge_runner: root={tf_root or 'MISSING (set TRACEFORGE_ROOT)'} "
            f"bin={tf_bin or 'MISSING (set TRACEFORGE_BIN)'}"
        )
        return 0

    if not args.input_pcb or not args.output_pcb:
        parser.error("--input-pcb and --output-pcb are required unless --check is passed")
    if tf_root is None or tf_bin is None or not tf_bin.exists():
        print(
            "Error: TraceForge root/binary not found. Set TRACEFORGE_ROOT and TRACEFORGE_BIN.",
            file=sys.stderr,
        )
        return 2

    adapter_dir = tf_root / "adapters" / "kicad-python"
    if str(adapter_dir) not in sys.path:
        sys.path.insert(0, str(adapter_dir))

    import pcbnew
    from router_bridge import (
        apply_route_result,
        close_pour_connectivity,
        export_board_to_ir,
        extract_net_width_intent,
        run_guarded_gloss_and_cleanup,
    )
    from silkscreen_solver import solve_silkscreen_in_memory
    from staged_board import save_filled_board as tf_save_filled_board

    with tempfile.TemporaryDirectory(prefix="tf_runner_") as td:
        tdp = pathlib.Path(td)
        staged = stage_board_triplet(args.input_pcb, tdp, new_name=args.output_pcb.name)
        board = pcbnew.LoadBoard(str(staged))
        net_width_overrides = extract_net_width_intent(board, staged)
        ir_dict, _ = export_board_to_ir(
            staged,
            include_tasks=True,
            net_width_overrides=net_width_overrides,
        )
        ir_path = tdp / "route_in.ir.json"
        route_out = tdp / "route_out.json"
        ir_path.write_text(
            __import__("json").dumps(ir_dict),
            encoding="utf-8",
        )
        cmd = [str(tf_bin), "route", "--input", str(ir_path), "--output", str(route_out), "--staged"]
        if args.seed is not None:
            cmd.extend(["--perturb-seed", str(args.seed)])
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not route_out.exists():
            print(f"router-cli failed ({res.returncode}): {res.stderr}", file=sys.stderr)
            return 1

        protected = {lyr["name"] for lyr in ir_dict["layers"] if lyr["role"] == "reference_plane"}
        apply_route_result(staged, route_out, protected_layers=protected)
        routed_board = pcbnew.LoadBoard(str(staged))
        tf_save_filled_board(routed_board, staged)
        close_pour_connectivity(
            staged,
            tf_bin,
            net_width_overrides=net_width_overrides,
            initial_task_count=len(ir_dict.get("tasks", [])),
        )
        run_guarded_gloss_and_cleanup(staged, tf_bin, net_width_overrides=net_width_overrides)
        routed_board = pcbnew.LoadBoard(str(staged))
        visible_refs = {
            fp.GetReference() for fp in routed_board.GetFootprints() if fp.Reference().IsVisible()
        }
        solve_silkscreen_in_memory(staged, tdp / "silk", visible_refs=visible_refs)

        args.output_pcb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged, args.output_pcb)
        for ext in (".kicad_pro", ".kicad_dru"):
            comp = staged.with_suffix(ext)
            if comp.exists():
                shutil.copy2(comp, args.output_pcb.with_suffix(ext))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
