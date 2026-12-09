#!/usr/bin/env python3
"""FreeRouting Specctra DSN/SES runner adapter conforming to `runners/contract.md`."""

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

from staged_board import save_filled_board, stage_board_triplet  # noqa: E402


def find_freerouting_jar(explicit_jar: pathlib.Path | None = None) -> pathlib.Path | None:
    candidates = [
        explicit_jar,
        pathlib.Path(os.environ["FREEROUTING_JAR"]) if os.environ.get("FREEROUTING_JAR") else None,
        pathlib.Path.home() / ".local" / "share" / "freerouting" / "freerouting.jar",
        pathlib.Path("/opt/homebrew/opt/freerouting/libexec/freerouting.jar"),
    ]
    for cand in candidates:
        if cand is not None and cand.exists():
            return cand
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="FreeRouting Specctra DSN/SES benchmark runner")
    parser.add_argument("--check", action="store_true", help="Check java and FreeRouting jar availability")
    parser.add_argument("--jar", type=pathlib.Path, default=None, help="Path to freerouting*.jar")
    parser.add_argument("--max-passes", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--input-pcb", type=pathlib.Path)
    parser.add_argument("--output-pcb", type=pathlib.Path)
    parser.add_argument("--mode", default="s2")
    parser.add_argument("--board-id", default="")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    java_bin = shutil.which("java")
    jar_path = find_freerouting_jar(args.jar)

    if args.check:
        ready = bool(java_bin and jar_path)
        print(
            f"freerouting_runner: java={java_bin or 'MISSING'} "
            f"jar={jar_path or 'MISSING (set FREEROUTING_JAR=/path/to/freerouting.jar)'}"
        )
        return 0 if ready else 0

    if not args.input_pcb or not args.output_pcb:
        parser.error("--input-pcb and --output-pcb are required unless --check is passed")
    if not java_bin:
        print("Error: `java` not found in PATH.", file=sys.stderr)
        return 2
    if not jar_path:
        print(
            "Error: FreeRouting JAR not found. Pass --jar or set FREEROUTING_JAR=/path/to/freerouting.jar.",
            file=sys.stderr,
        )
        return 2

    import pcbnew

    with tempfile.TemporaryDirectory(prefix="freerouting_run_") as td:
        tdp = pathlib.Path(td)
        work_pcb = stage_board_triplet(args.input_pcb, tdp, new_name=args.output_pcb.name)
        dsn_path = tdp / "board.dsn"
        ses_path = tdp / "board.ses"

        board = pcbnew.LoadBoard(str(work_pcb))
        if not pcbnew.ExportSpecctraDSN(board, str(dsn_path)):
            print("Error: pcbnew.ExportSpecctraDSN failed.", file=sys.stderr)
            return 1

        cmd = [
            java_bin,
            "-Djava.awt.headless=true",
            "-jar",
            str(jar_path),
            "-de",
            str(dsn_path),
            "-do",
            str(ses_path),
            "-mp",
            str(args.max_passes),
            "-dl",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, check=False)
        if res.returncode != 0 or not ses_path.exists():
            print(f"FreeRouting failed (rc={res.returncode}): {res.stderr}\n{res.stdout}", file=sys.stderr)
            return 1

        board = pcbnew.LoadBoard(str(work_pcb))
        if not pcbnew.ImportSpecctraSES(board, str(ses_path)):
            print("Error: pcbnew.ImportSpecctraSES failed.", file=sys.stderr)
            return 1
        save_filled_board(board, args.output_pcb)
        for ext in (".kicad_pro", ".kicad_dru"):
            comp = work_pcb.with_suffix(ext)
            if comp.exists():
                shutil.copy2(comp, args.output_pcb.with_suffix(ext))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
