#!/usr/bin/env python3
"""Deterministic S1 (hotspot window) & S2 (full board) copper-stripping task generator."""

from __future__ import annotations

import pathlib
from typing import Any

import pcbnew

from staged_board import save_filled_board, stage_board_triplet


def select_s1_window(board: pcbnew.BOARD, mask_cfg: dict[str, Any]) -> tuple[float, float, float, float]:
    """Select a deterministic `(x0, y0, x1, y1)` hotspot window in mm."""
    if "bbox" in mask_cfg:
        b = mask_cfg["bbox"]
        return (float(b[0]), float(b[1]), float(b[2]), float(b[3]))

    win_mm = float(mask_cfg.get("window_mm", 8.0))
    pts: list[tuple[float, float]] = []
    for item in board.GetTracks():
        if not item.IsLocked():
            if item.Type() == pcbnew.PCB_TRACE_T:
                s, e = item.GetStart(), item.GetEnd()
                pts.append((0.5 * pcbnew.ToMM(s.x + e.x), 0.5 * pcbnew.ToMM(s.y + e.y)))
            elif item.Type() == pcbnew.PCB_ARC_T:
                m = item.GetMid()
                pts.append((pcbnew.ToMM(m.x), pcbnew.ToMM(m.y)))

    if not pts:
        bb = board.GetBoardEdgesBoundingBox()
        cx = pcbnew.ToMM(bb.GetCenter().x)
        cy = pcbnew.ToMM(bb.GetCenter().y)
    else:
        best_score = -1
        best_pt = pts[0]
        half = 0.5 * win_mm
        for px, py in pts[:: max(1, len(pts) // 80)]:
            cnt = sum(1 for qx, qy in pts if abs(qx - px) <= half and abs(qy - py) <= half)
            if cnt > best_score:
                best_score = cnt
                best_pt = (px, py)
        cx, cy = best_pt

    half = 0.5 * win_mm
    return (round(cx - half, 4), round(cy - half, 4), round(cx + half, 4), round(cy + half, 4))


def strip_tracks_in_box(
    board: pcbnew.BOARD,
    box: tuple[float, float, float, float] | None,
    keep_locked: bool = True,
) -> int:
    """Remove unlocked traces, arcs, and vias inside `box` (or everywhere when `box is None`)."""
    removed = 0
    x0, y0, x1, y1 = box if box is not None else (-1e9, -1e9, 1e9, 1e9)
    for item in list(board.GetTracks()):
        if keep_locked and item.IsLocked():
            continue
        t = item.Type()
        if t in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T):
            s, e = item.GetStart(), item.GetEnd()
            sx, sy = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            ex, ey = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            if t == pcbnew.PCB_ARC_T:
                mx, my = pcbnew.ToMM(item.GetMid().x), pcbnew.ToMM(item.GetMid().y)
            else:
                mx, my = 0.5 * (sx + ex), 0.5 * (sy + ey)
            in_box = (
                (x0 <= mx <= x1 and y0 <= my <= y1)
                or (x0 <= sx <= x1 and y0 <= sy <= y1)
                or (x0 <= ex <= x1 and y0 <= ey <= y1)
            )
            if box is None or in_box:
                board.Delete(item)
                removed += 1
        elif t == pcbnew.PCB_VIA_T:
            if box is None:
                board.Delete(item)
                removed += 1
            else:
                p = item.GetPosition()
                vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
                if x0 <= vx <= x1 and y0 <= vy <= y1:
                    board.Delete(item)
                    removed += 1
    return removed


def prepare_benchmark_board(
    src_pcb: pathlib.Path,
    out_dir: pathlib.Path,
    mode: str,
    entry: dict[str, Any],
) -> tuple[pathlib.Path, dict[str, Any]]:
    """Stage a triplet copy into `out_dir` and strip copper according to `mode` (`s1` or `s2`)."""
    if mode not in ("s1", "s2"):
        raise ValueError(f"Unsupported strip mode {mode!r}; expected 's1' or 's2'.")
    staged = stage_board_triplet(src_pcb, out_dir)
    board = pcbnew.LoadBoard(str(staged))
    keep_locked = bool(entry.get("s2_keep_locked", True))
    mask_box = select_s1_window(board, entry.get("s1_mask", {})) if mode == "s1" else None
    removed = strip_tracks_in_box(board, mask_box, keep_locked=keep_locked)
    save_filled_board(board, staged)
    meta = {
        "mode": mode,
        "stripped_items": removed,
        "mask_box_mm": list(mask_box) if mask_box else None,
        "keep_locked": keep_locked,
        "staged_pcb": str(staged),
    }
    return staged, meta
