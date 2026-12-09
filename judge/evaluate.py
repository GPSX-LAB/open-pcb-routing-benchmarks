#!/usr/bin/env python3
"""Unified router-agnostic PCB routing benchmark evaluator.

Evaluates `oracle`, `freerouting`, `traceforge`, or any custom external router CLI
against the 14-board OSS KiCad 10 corpus under `oracle`, `s1`, or `s2` modes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import platform
import shlex
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

import pcbnew
import yaml

THIS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
DEFAULT_MANIFEST = REPO_ROOT / "manifest" / "corpus_manifest.yaml"
DEFAULT_CACHE_DIR = pathlib.Path(
    os.environ.get("OPEN_PCB_BENCH_CACHE", str(REPO_ROOT / ".oss_cache"))
)

if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from kicad_judge import get_kicad_version, judge_board  # noqa: E402
from staged_board import save_filled_board, stage_board_triplet  # noqa: E402
from strip_board import prepare_benchmark_board  # noqa: E402


def _quantile_pair(sorted_vals: list[float]) -> tuple[float, float]:
    n = len(sorted_vals)
    if n == 0:
        return (0.0, 0.0)
    if n == 1:
        return (sorted_vals[0], sorted_vals[0])
    mid = n // 2
    lower = sorted_vals[:mid]
    upper = sorted_vals[mid:] if n % 2 == 0 else sorted_vals[mid + 1 :]
    return (statistics.median(lower), statistics.median(upper))


def _stat_summary(vals: list[float], digits: int = 3) -> dict[str, float]:
    s = sorted(vals)
    q1, q3 = _quantile_pair(s)
    return {
        "median": round(statistics.median(s), digits),
        "q1": round(q1, digits),
        "q3": round(q3, digits),
        "min": round(s[0], digits),
        "max": round(s[-1], digits),
    }


def _resolve_runner_cmd(
    runner: str,
    runner_cmd: str | None,
    input_pcb: pathlib.Path,
    output_pcb: pathlib.Path,
    mode: str,
    board_id: str,
    seed: int | None,
) -> list[str]:
    if runner == "custom":
        if not runner_cmd:
            raise ValueError("--runner custom requires --runner-cmd")
        formatted = runner_cmd.format(
            input_pcb=shlex.quote(str(input_pcb)),
            output_pcb=shlex.quote(str(output_pcb)),
            mode=shlex.quote(mode),
            board_id=shlex.quote(board_id),
            seed=shlex.quote(str(seed if seed is not None else 0)),
        )
        return shlex.split(formatted)

    runner_map = {
        "oracle": REPO_ROOT / "runners" / "oracle_runner.py",
        "freerouting": REPO_ROOT / "runners" / "freerouting_runner.py",
        "traceforge": REPO_ROOT / "runners" / "traceforge_runner.py",
    }
    script = runner_map[runner]
    cmd = [
        sys.executable,
        str(script),
        "--input-pcb",
        str(input_pcb),
        "--output-pcb",
        str(output_pcb),
        "--mode",
        mode,
        "--board-id",
        board_id,
    ]
    if seed is not None:
        cmd.extend(["--seed", str(seed)])
    return cmd


def _copy_authoritative_rules(src_pcb: pathlib.Path, dst_pcb: pathlib.Path) -> None:
    """Restore original `.kicad_pro` and `.kicad_dru` alongside a runner's output `.kicad_pcb`."""
    for ext in (".kicad_pro", ".kicad_dru"):
        src_comp = src_pcb.with_suffix(ext)
        dst_comp = dst_pcb.with_suffix(ext)
        if src_comp.exists():
            shutil.copy2(src_comp, dst_comp)
        elif dst_comp.exists():
            dst_comp.unlink()


def evaluate_single(
    entry: dict[str, Any],
    runner: str,
    runner_cmd: str | None,
    mode: str,
    cache_dir: pathlib.Path,
    fab_profiles: dict[str, Any],
    fab_profile: str | None,
    run_canary: bool,
    render_dir: pathlib.Path | None,
    seed: int | None = None,
) -> dict[str, Any]:
    bid = entry["id"]
    src_pcb = cache_dir / bid / entry["pcb_relpath"]
    if not src_pcb.exists():
        raise FileNotFoundError(
            f"Missing cached board {src_pcb}; run `python3 scripts/fetch_corpus.py --board {bid}` first."
        )

    t0 = time.perf_counter()
    if mode == "oracle" or runner == "oracle":
        judged = judge_board(
            src_pcb,
            entry=entry,
            fab_profiles=fab_profiles,
            fab_profile=fab_profile,
            run_canary=run_canary,
            render_dir=render_dir,
            render_prefix=f"{bid}__oracle",
        )
        return {
            "id": bid,
            "lesson": entry["lesson"],
            "name": entry["name"],
            "queue": entry.get("queue", "compact"),
            "license": entry["license"],
            "commit_sha": entry["commit_sha"],
            "runner": runner,
            "mode": mode,
            "seed": seed,
            **judged,
            "elapsed_s": round(time.perf_counter() - t0, 3),
        }

    with tempfile.TemporaryDirectory(prefix=f"pcb_bench_{bid}_{mode}_") as td:
        tdp = pathlib.Path(td)
        strip_dir = tdp / "input"
        out_dir = tdp / "output"
        out_dir.mkdir(parents=True, exist_ok=True)

        stripped_pcb, strip_meta = prepare_benchmark_board(src_pcb, strip_dir, mode=mode, entry=entry)
        output_pcb = out_dir / src_pcb.name

        cmd = _resolve_runner_cmd(
            runner=runner,
            runner_cmd=runner_cmd,
            input_pcb=stripped_pcb,
            output_pcb=output_pcb,
            mode=mode,
            board_id=bid,
            seed=seed,
        )
        t_route0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        route_elapsed_s = round(time.perf_counter() - t_route0, 3)

        if proc.returncode != 0 or not output_pcb.exists():
            return {
                "id": bid,
                "lesson": entry["lesson"],
                "name": entry["name"],
                "queue": entry.get("queue", "compact"),
                "license": entry["license"],
                "commit_sha": entry["commit_sha"],
                "runner": runner,
                "mode": mode,
                "seed": seed,
                "strip_meta": strip_meta,
                "runner_returncode": proc.returncode,
                "runner_error": (proc.stderr or proc.stdout).strip()[-2000:],
                "gate_passed": False,
                "route_elapsed_s": route_elapsed_s,
                "elapsed_s": round(time.perf_counter() - t0, 3),
            }

        # Enforce immutable design rules from original board triplet before judging
        _copy_authoritative_rules(src_pcb, output_pcb)
        judge_dir = tdp / "judge_in"
        staged_out = stage_board_triplet(output_pcb, judge_dir)
        routed_board = pcbnew.LoadBoard(str(staged_out))
        save_filled_board(routed_board, staged_out)

        prefix = f"{bid}__{mode}__{runner}" + (f"_s{seed}" if seed is not None else "")
        judged = judge_board(
            staged_out,
            entry=entry,
            fab_profiles=fab_profiles,
            fab_profile=fab_profile,
            run_canary=run_canary,
            render_dir=render_dir,
            render_prefix=prefix,
        )
        return {
            "id": bid,
            "lesson": entry["lesson"],
            "name": entry["name"],
            "queue": entry.get("queue", "compact"),
            "license": entry["license"],
            "commit_sha": entry["commit_sha"],
            "runner": runner,
            "mode": mode,
            "seed": seed,
            "strip_meta": strip_meta,
            "runner_returncode": proc.returncode,
            **judged,
            "route_elapsed_s": route_elapsed_s,
            "elapsed_s": round(time.perf_counter() - t0, 3),
        }


def _aggregate_boards(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_id.setdefault(row["id"], []).append(row)

    aggregates: list[dict[str, Any]] = []
    for bid, group in by_id.items():
        pass_cnt = sum(1 for r in group if r.get("gate_passed"))
        ok_rows = [r for r in group if "metrics" in r and "drc" in r]
        agg: dict[str, Any] = {
            "id": bid,
            "lesson": group[0]["lesson"],
            "name": group[0]["name"],
            "runs": len(group),
            "gate_passes": pass_cnt,
            "gate_pass_rate": round(pass_cnt / max(1, len(group)), 4),
        }
        if ok_rows:
            agg["vias"] = _stat_summary([float(r["metrics"]["via_count"]) for r in ok_rows], digits=1)
            agg["wirelength_mm"] = _stat_summary(
                [float(r["metrics"]["total_track_length_mm"]) for r in ok_rows], digits=3
            )
            agg["avg_detour_ratio"] = _stat_summary(
                [float(r["metrics"]["avg_detour_ratio"]) for r in ok_rows], digits=3
            )
            agg["unconnected"] = _stat_summary(
                [float(r["drc"]["kicad_unconnected"]) for r in ok_rows], digits=1
            )
            agg["fatal_drc"] = _stat_summary(
                [float(r["drc"]["kicad_fatal_routing_drc"]) for r in ok_rows], digits=1
            )
            agg["elapsed_s"] = _stat_summary([float(r["elapsed_s"]) for r in ok_rows], digits=3)
        aggregates.append(agg)
    return aggregates


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Open PCB Routing Benchmark evaluation")
    parser.add_argument("--manifest", type=pathlib.Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--cache-dir", type=pathlib.Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument(
        "--runner",
        choices=("oracle", "freerouting", "traceforge", "custom"),
        default="oracle",
    )
    parser.add_argument(
        "--runner-cmd",
        default=None,
        help="Command template for --runner custom using {input_pcb}, {output_pcb}, {mode}, {board_id}, {seed}",
    )
    parser.add_argument("--mode", choices=("oracle", "s1", "s2"), default="oracle")
    parser.add_argument("--board", default="all", help="Board ID or 'all'")
    parser.add_argument("--queue", choices=("compact", "large", "all"), default="compact")
    parser.add_argument("--fab-profile", choices=("jlc", "none"), default="jlc")
    parser.add_argument("--seeds", type=int, default=1, help="Number of seeds (1..N) for s1/s2 runs")
    parser.add_argument("--no-canary", action="store_true", help="Skip 99mm DRU canary verification")
    parser.add_argument("--render-dir", type=pathlib.Path, default=None)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()

    if args.runner == "oracle" and args.mode != "oracle":
        print("Notice: --runner oracle grades original unstripped boards.", file=sys.stderr)

    manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8"))
    fab_profiles = manifest.get("fab_profiles", {})
    boards = manifest.get("boards", [])
    if args.board == "all" and args.queue != "all":
        boards = [b for b in boards if b.get("queue", "compact") == args.queue]
    if args.board != "all":
        boards = [b for b in boards if b["id"] == args.board]
        if not boards:
            print(f"Unknown board id: {args.board}", file=sys.stderr)
            return 2

    fab = None if args.fab_profile == "none" else args.fab_profile
    seed_list: list[int | None]
    if args.mode == "oracle" or args.runner == "oracle":
        seed_list = [None]
    elif args.seeds > 1:
        seed_list = list(range(1, args.seeds + 1))
    else:
        seed_list = [None]

    rows: list[dict[str, Any]] = []
    for entry in boards:
        for seed in seed_list:
            row = evaluate_single(
                entry=entry,
                runner=args.runner,
                runner_cmd=args.runner_cmd,
                mode=args.mode,
                cache_dir=args.cache_dir,
                fab_profiles=fab_profiles,
                fab_profile=fab,
                run_canary=not args.no_canary,
                render_dir=args.render_dir,
                seed=seed,
            )
            rows.append(row)
            if "drc" in row and "metrics" in row:
                d = row["drc"]
                m = row["metrics"]
                seed_tag = f" s={seed}" if seed is not None else ""
                canary_tag = (
                    f" canary={'OK' if row.get('dru_canary', {}).get('dru_compiled') else 'FAIL'}"
                    if not args.no_canary
                    else ""
                )
                print(
                    f"[{row['id']}] L{row['lesson']}{seed_tag} {args.runner}/{args.mode} "
                    f"gate={'PASS' if row['gate_passed'] else 'FAIL'} "
                    f"| fatal={d['kicad_fatal_routing_drc']} unconn={d['kicad_unconnected']} "
                    f"intr={d['kicad_footprint_intrinsic_drc']} silk={d['kicad_silkscreen_drc']}{canary_tag} "
                    f"| len={m['total_track_length_mm']}mm vias={m['via_count']} "
                    f"detour={m['avg_detour_ratio']} | {row['elapsed_s']}s"
                )
            else:
                print(
                    f"[{row['id']}] L{row['lesson']} {args.runner}/{args.mode} "
                    f"gate=FAIL | error={row.get('runner_error', 'unknown')[:160]}"
                )

    passed = sum(1 for r in rows if r.get("gate_passed"))
    report: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "kicad_version": get_kicad_version(),
        "host_platform": f"{platform.system()} {platform.machine()}",
        "runner": args.runner,
        "mode": args.mode,
        "queue": args.queue if args.board == "all" else "single",
        "fab_profile": args.fab_profile,
        "seeds": len(seed_list),
        "board_count": len(boards),
        "total_runs": len(rows),
        "gate_passes": passed,
        "gate_pass_rate": round(passed / max(1, len(rows)), 4),
        "board_summaries": _aggregate_boards(rows),
        "runs": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
