#!/usr/bin/env python3
"""Safe staged KiCad board triplet helpers (`.kicad_pcb` + `.kicad_pro` + `.kicad_dru`)."""

from __future__ import annotations

import math
import pathlib
import shutil
import tempfile
from typing import Any, Sequence

import pcbnew


def discretize_arc_to_segments(
    arc: Any,
    max_chord_err_mm: float = 0.005,
    max_step_deg: float = 15.0,
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Discretize a KiCad `PCB_ARC` into connected `(start_mm, end_mm)` segments."""
    s_iu, m_iu, e_iu = arc.GetStart(), arc.GetMid(), arc.GetEnd()
    s = (pcbnew.ToMM(s_iu.x), pcbnew.ToMM(s_iu.y))
    m = (pcbnew.ToMM(m_iu.x), pcbnew.ToMM(m_iu.y))
    e = (pcbnew.ToMM(e_iu.x), pcbnew.ToMM(e_iu.y))

    c_iu = arc.GetCenter()
    cx, cy = pcbnew.ToMM(c_iu.x), pcbnew.ToMM(c_iu.y)
    r = pcbnew.ToMM(arc.GetRadius())

    sa = math.atan2(s[1] - cy, s[0] - cx)
    ma = math.atan2(m[1] - cy, m[0] - cx)
    ea = math.atan2(e[1] - cy, e[0] - cx)
    two_pi = 2.0 * math.pi
    d_mid_ccw = (ma - sa) % two_pi
    d_end_ccw = (ea - sa) % two_pi
    if d_end_ccw <= 1e-9 and math.hypot(e[0] - s[0], e[1] - s[1]) <= 1e-6:
        sweep = two_pi if d_mid_ccw >= 0.0 else -two_pi
    elif d_mid_ccw <= d_end_ccw + 1e-9:
        sweep = d_end_ccw
    else:
        sweep = -(two_pi - d_end_ccw)

    if r < 1e-4 or abs(sweep) < 1e-6:
        out: list[tuple[tuple[float, float], tuple[float, float]]] = []
        if math.hypot(m[0] - s[0], m[1] - s[1]) > 1e-6:
            out.append((s, m))
        if math.hypot(e[0] - m[0], e[1] - m[1]) > 1e-6:
            out.append((m, e))
        if not out and math.hypot(e[0] - s[0], e[1] - s[1]) > 1e-6:
            out.append((s, e))
        return out

    step_rad = math.radians(max_step_deg)
    if r > max_chord_err_mm:
        cos_arg = max(-1.0, min(1.0, 1.0 - max_chord_err_mm / r))
        dtheta_err = 2.0 * math.acos(cos_arg)
        if dtheta_err > 1e-6:
            step_rad = min(step_rad, dtheta_err)
    n = max(2, min(32, int(math.ceil(abs(sweep) / step_rad))))

    pts: list[tuple[float, float]] = [s]
    for idx in range(1, n):
        ang = sa + sweep * (idx / n)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    pts.append(e)

    segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-7:
            segs.append((p0, p1))
    return segs


def stage_board_triplet(
    src_pcb: pathlib.Path,
    dst_dir: pathlib.Path,
    new_name: str | None = None,
    fallback_dirs: Sequence[pathlib.Path] = (),
) -> pathlib.Path:
    """Copy `.kicad_pcb` along with matching `.kicad_pro` and `.kicad_dru` into `dst_dir`.

    Prevents KiCad ZONE_FILLER / DRC from silently falling back to wide default clearances
    when a standalone `.kicad_pcb` is staged in `/tmp`.
    """
    dst_dir.mkdir(parents=True, exist_ok=True)
    target_name = new_name or src_pcb.name
    dst_pcb = dst_dir / target_name
    if src_pcb.resolve() != dst_pcb.resolve():
        shutil.copy2(src_pcb, dst_pcb)

    src_stem = src_pcb.stem
    dst_stem = dst_pcb.stem
    search_dirs = [src_pcb.parent, *[pathlib.Path(d) for d in fallback_dirs]]
    for ext in (".kicad_pro", ".kicad_dru"):
        chosen: pathlib.Path | None = None
        for d in search_dirs:
            cand = d / f"{src_stem}{ext}"
            if cand.exists():
                chosen = cand
                break
            any_ext = sorted(d.glob(f"*{ext}"))
            if any_ext:
                chosen = any_ext[0]
                break
        if chosen is not None:
            dst_comp = dst_dir / f"{dst_stem}{ext}"
            if chosen.resolve() != dst_comp.resolve():
                shutil.copy2(chosen, dst_comp)
    return dst_pcb


def save_filled_board(board: pcbnew.BOARD, out_path: pathlib.Path) -> None:
    """Refill all copper zones, rebuild connectivity, and save `.kicad_pcb`."""
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.BuildConnectivity()
    board.Save(str(out_path))


class StagedBoard:
    """Context manager staging `.kicad_{pcb,pro,dru}` in an isolated temp directory."""

    def __init__(
        self,
        src_pcb: pathlib.Path,
        prefix: str = "staged_pcb_",
        work_name: str | None = None,
        fallback_dirs: Sequence[pathlib.Path] = (),
    ) -> None:
        self.src_pcb = pathlib.Path(src_pcb)
        self.prefix = prefix
        self.work_name = work_name or self.src_pcb.name
        self.fallback_dirs = tuple(pathlib.Path(d) for d in fallback_dirs)
        self._td: tempfile.TemporaryDirectory | None = None
        self.tmp_dir: pathlib.Path | None = None
        self.work_pcb: pathlib.Path | None = None

    def __enter__(self) -> "StagedBoard":
        self._td = tempfile.TemporaryDirectory(prefix=self.prefix)
        self.tmp_dir = pathlib.Path(self._td.name)
        self.work_pcb = stage_board_triplet(
            self.src_pcb,
            self.tmp_dir,
            new_name=self.work_name,
            fallback_dirs=self.fallback_dirs,
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if self._td is not None:
            self._td.cleanup()
        return False

    def load(self) -> pcbnew.BOARD:
        assert self.work_pcb is not None
        return pcbnew.LoadBoard(str(self.work_pcb))

    def save_filled(self, board: pcbnew.BOARD, out_path: pathlib.Path | None = None) -> None:
        assert self.work_pcb is not None
        save_filled_board(board, out_path or self.work_pcb)
