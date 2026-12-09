#!/usr/bin/env python3
"""Unit and KiCad 10 integration tests for Open PCB Routing Benchmarks."""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
JUDGE_DIR = REPO_ROOT / "judge"
RUNNERS_DIR = REPO_ROOT / "runners"
MANIFEST_PATH = REPO_ROOT / "manifest" / "corpus_manifest.yaml"

if str(JUDGE_DIR) not in sys.path:
    sys.path.insert(0, str(JUDGE_DIR))

import pcbnew  # noqa: E402
from kicad_judge import classify_drc, run_dru_canary  # noqa: E402
from strip_board import prepare_benchmark_board  # noqa: E402


def _cached_board(board_id: str) -> pathlib.Path | None:
    cache_root = pathlib.Path(
        os.environ.get("OPEN_PCB_BENCH_CACHE", str(REPO_ROOT / ".oss_cache"))
    )
    manifest = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
    entry = next((b for b in manifest["boards"] if b["id"] == board_id), None)
    if not entry:
        return None
    cand = cache_root / board_id / entry["pcb_relpath"]
    return cand if cand.exists() else None


class ManifestTests(unittest.TestCase):
    def test_manifest_integrity(self) -> None:
        data = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data.get("version"), 1)
        self.assertIn("jlc_standard", data.get("fab_profiles", {}))
        boards = data.get("boards", [])
        self.assertEqual(len(boards), 14)

        seen_ids: set[str] = set()
        for b in boards:
            bid = b["id"]
            self.assertNotIn(bid, seen_ids)
            seen_ids.add(bid)
            self.assertRegex(b["commit_sha"], r"^[0-9a-f]{40}$")
            self.assertTrue(b["repo_url"].startswith("https://"))
            self.assertTrue(b["license"])
            self.assertTrue(b["pcb_relpath"].endswith(".kicad_pcb"))
            self.assertIn(b.get("queue", "compact"), ("compact", "large"))


class ClassifyDrcTests(unittest.TestCase):
    def test_classify_drc_splits_categories_and_exemptions(self) -> None:
        sample = {
            "unconnected_items": [{"description": "unconn"}],
            "violations": [
                {"type": "clearance", "description": "track clearance"},
                {"type": "zones_intersect", "description": "zone overlap"},
                {"type": "track_dangling", "description": "dangling end"},
                {"type": "silk_over_copper", "description": "silk on pad"},
                {"type": "courtyards_overlap", "description": "courtyard"},
            ],
        }
        res = classify_drc(sample, pcb_path=None, exemptions={"zones_intersect"})
        self.assertEqual(res["kicad_unconnected"], 1)
        self.assertEqual(res["kicad_fatal_routing_drc"], 1)
        self.assertEqual(res["kicad_fatal_by_type"], {"clearance": 1})
        self.assertEqual(res["kicad_dangling_drc"], 1)
        self.assertEqual(res["kicad_silkscreen_drc"], 1)
        self.assertEqual(res["kicad_other_non_routing_drc"], 2)


class RunnerCheckTests(unittest.TestCase):
    def test_runner_check_flags(self) -> None:
        for script in ("oracle_runner.py", "freerouting_runner.py", "traceforge_runner.py"):
            res = subprocess.run(
                [sys.executable, str(RUNNERS_DIR / script), "--check"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=f"{script} --check failed: {res.stderr}")
            self.assertTrue(res.stdout.strip())


class KiCadIntegrationTests(unittest.TestCase):
    def test_strip_s1_s2_and_dru_canary_on_l1(self) -> None:
        l1_pcb = _cached_board("l1_2l_sensor")
        if l1_pcb is None:
            self.skipTest("l1_2l_sensor not present in OPEN_PCB_BENCH_CACHE / .oss_cache")

        manifest = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8"))
        l1_entry = next(b for b in manifest["boards"] if b["id"] == "l1_2l_sensor")
        orig_board = pcbnew.LoadBoard(str(l1_pcb))
        orig_tracks = len(orig_board.GetTracks())
        orig_fps = len(orig_board.GetFootprints())
        orig_zones = len(orig_board.Zones())

        with tempfile.TemporaryDirectory(prefix="bench_test_") as td:
            tdp = pathlib.Path(td)

            # DRU canary probe verifies KiCad 10 rule compilation
            canary = run_dru_canary(l1_pcb, tdp)
            self.assertTrue(canary["dru_compiled"], msg=f"Canary failed: {canary}")
            self.assertGreater(canary["total_canary_violations"], 0)

            # S1 strips a subset of tracks
            s1_pcb, s1_meta = prepare_benchmark_board(l1_pcb, tdp / "s1", mode="s1", entry=l1_entry)
            s1_board = pcbnew.LoadBoard(str(s1_pcb))
            self.assertGreater(s1_meta["stripped_items"], 0)
            self.assertLess(len(s1_board.GetTracks()), orig_tracks)
            self.assertGreater(len(s1_board.GetTracks()), 0)
            self.assertEqual(len(s1_board.GetFootprints()), orig_fps)

            # S2 strips all unlocked tracks/vias while keeping footprints and zones intact
            s2_pcb, s2_meta = prepare_benchmark_board(l1_pcb, tdp / "s2", mode="s2", entry=l1_entry)
            s2_board = pcbnew.LoadBoard(str(s2_pcb))
            self.assertEqual(s2_meta["stripped_items"], orig_tracks)
            self.assertEqual(len(s2_board.GetTracks()), 0)
            self.assertEqual(len(s2_board.GetFootprints()), orig_fps)
            self.assertEqual(len(s2_board.Zones()), orig_zones)

    def test_schema_file_is_valid_json(self) -> None:
        schema_path = REPO_ROOT / "results" / "schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(schema["properties"]["schema_version"]["const"], "1.0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
