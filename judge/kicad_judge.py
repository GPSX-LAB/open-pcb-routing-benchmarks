#!/usr/bin/env python3
"""Router-agnostic KiCad 10 PCB DRC judge, DRU canary probe, and geometry metrics collector.

Run directly with KiCad Python to grade any routed `.kicad_pcb` triplet:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
    judge/kicad_judge.py --pcb /path/to/board.kicad_pcb --board-id l3_4l_mcu_qfn
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import pcbnew
import yaml

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]

THIS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
DEFAULT_MANIFEST = REPO_ROOT / "manifest" / "corpus_manifest.yaml"

if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from staged_board import discretize_arc_to_segments, stage_board_triplet  # noqa: E402

SILK_TYPES = {
    "silk_over_copper",
    "silk_overlap",
    "silk_edge_clearance",
    "text_height",
    "text_thickness",
}

NON_ROUTING_KICAD_TYPES = {
    "lib_footprint_issues",
    "lib_footprint_mismatch",
    "footprint_symbol_mismatch",
    "footprint_symbol_field_mismatch",
    "footprint_filters_mismatch",
    "footprint_type_mismatch",
    "duplicate_footprints",
    "extra_footprint",
    "missing_footprint",
    "track_dangling",
    "via_dangling",
    "isolated_copper",
    "starved_thermal",
    "connection_width",
    "copper_sliver",
    "courtyards_overlap",
    "silk_edge_clearance",
    "silk_over_copper",
    "silk_overlap",
    "solder_mask_bridge",
    "text_height",
    "text_thickness",
    "mirrored_text_on_front_layer",
    "nonmirrored_text_on_back_layer",
}


def find_kicad_cli() -> str:
    """Locate `kicad-cli` from `KICAD_CLI`, `PATH`, or standard install paths."""
    candidates = [
        os.environ.get("KICAD_CLI"),
        shutil.which("kicad-cli"),
        "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
        "/usr/bin/kicad-cli",
        "/usr/local/bin/kicad-cli",
    ]
    for cand in candidates:
        if cand and pathlib.Path(cand).exists():
            return str(cand)
    raise FileNotFoundError(
        "Could not locate `kicad-cli`. Set KICAD_CLI env var or add KiCad to PATH."
    )


def get_kicad_version() -> str:
    cli = find_kicad_cli()
    res = subprocess.run([cli, "--version"], capture_output=True, text=True, check=False)
    return res.stdout.strip() or res.stderr.strip() or "unknown"


def _sanitize_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "layer"


def run_kicad_drc(pcb_path: pathlib.Path, out_json: pathlib.Path, refill_zones: bool = True) -> dict[str, Any]:
    """Execute `kicad-cli pcb drc --severity-all --format json` and parse report JSON."""
    out_json.parent.mkdir(parents=True, exist_ok=True)
    cmd = [find_kicad_cli(), "pcb", "drc", "--severity-all", "--format", "json", "-o", str(out_json)]
    if refill_zones:
        cmd.append("--refill-zones")
    cmd.append(str(pcb_path))
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if not out_json.exists():
        raise RuntimeError(f"kicad-cli pcb drc failed (rc={res.returncode}): {res.stderr}\n{res.stdout}")
    return json.loads(out_json.read_text(encoding="utf-8"))


def run_dru_canary(staged_pcb: pathlib.Path, tmp_dir: pathlib.Path) -> dict[str, Any]:
    """Verify `.kicad_dru` rule compilation in KiCad 10 using an isolated 99 mm canary probe."""
    canary_dir = tmp_dir / "canary"
    canary_pcb = stage_board_triplet(staged_pcb, canary_dir)
    dru_path = canary_pcb.with_suffix(".kicad_dru")
    canary_rule = '\n(rule "CANARY_99MM"\n  (constraint clearance (min 99mm))\n)\n'
    if dru_path.exists():
        existing = dru_path.read_text(encoding="utf-8")
        dru_path.write_text(existing.rstrip() + canary_rule, encoding="utf-8")
    else:
        dru_path.write_text("(version 1)\n" + canary_rule, encoding="utf-8")

    drc_json_path = canary_dir / "canary_drc.json"
    drc = run_kicad_drc(canary_pcb, drc_json_path, refill_zones=False)
    canary_hits = 0
    for v in drc.get("violations", []):
        text = f"{v.get('description', '')} {v.get('type', '')}"
        if "CANARY_99MM" in text or "99.0000" in text or "99 mm" in text:
            canary_hits += 1
    # Fallback: massive clearance spike indicates rule compilation even if rule name wasn't echoed
    total_viols = len(drc.get("violations", []))
    dru_compiled = canary_hits > 0 or total_viols >= 20
    return {
        "dru_compiled": dru_compiled,
        "canary_hits": canary_hits,
        "total_canary_violations": total_viols,
    }


def classify_drc(
    drc: dict[str, Any],
    pcb_path: pathlib.Path | None = None,
    exemptions: set[str] | None = None,
    exempt_intrinsic: bool = False,
) -> dict[str, Any]:
    """Classify KiCad DRC output into fatal routing, dangling, silkscreen, intrinsic, and other."""
    exemptions = exemptions or set()
    copper_uuids: set[str] = set()
    if exempt_intrinsic and pcb_path is not None:
        _b = pcbnew.LoadBoard(str(pcb_path))
        copper_uuids = {t.m_Uuid.AsString() for t in _b.GetTracks()}
        copper_uuids |= {z.m_Uuid.AsString() for z in _b.Zones()}

    unconnected = len(drc.get("unconnected_items", []))
    fatal_list: list[dict[str, Any]] = []
    intrinsic_list: list[dict[str, Any]] = []
    silk_list: list[dict[str, Any]] = []
    other_list: list[dict[str, Any]] = []
    dangling_cnt = 0

    for v in drc.get("violations", []):
        vt = v.get("type", "")
        if vt in ("track_dangling", "via_dangling"):
            dangling_cnt += 1
        if vt in SILK_TYPES:
            silk_list.append(v)
        elif vt in NON_ROUTING_KICAD_TYPES:
            other_list.append(v)
        elif vt in exemptions:
            continue
        elif (
            exempt_intrinsic
            and pcb_path is not None
            and v.get("items")
            and not any(it.get("uuid") in copper_uuids for it in v["items"])
        ):
            intrinsic_list.append(v)
        else:
            fatal_list.append(v)

    return {
        "kicad_unconnected": unconnected,
        "kicad_fatal_routing_drc": len(fatal_list),
        "kicad_fatal_by_type": dict(collections.Counter(v.get("type", "") for v in fatal_list)),
        "kicad_footprint_intrinsic_drc": len(intrinsic_list),
        "kicad_footprint_intrinsic_by_type": dict(
            collections.Counter(v.get("type", "") for v in intrinsic_list)
        ),
        "kicad_silkscreen_drc": len(silk_list),
        "kicad_dangling_drc": dangling_cnt,
        "kicad_other_non_routing_drc": len(other_list),
    }


def collect_board_metrics(board: pcbnew.BOARD) -> dict[str, Any]:
    """Compute geometric, wirelength, via, and HPWL detour metrics for a KiCad board."""
    cu_stack = list(board.GetEnabledLayers().CuStack())
    cu_names = [board.GetLayerName(lid) for lid in cu_stack]
    fcu = cu_stack[0] if cu_stack else pcbnew.F_Cu

    bb = board.GetBoardEdgesBoundingBox()
    width_mm = round(pcbnew.ToMM(bb.GetWidth()), 3)
    height_mm = round(pcbnew.ToMM(bb.GetHeight()), 3)

    net_pads: dict[str, list[tuple[float, float]]] = collections.defaultdict(list)
    pad_count = 0
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            pad_count += 1
            nn = pad.GetNetname()
            if nn:
                p = pad.GetPosition()
                net_pads[nn].append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)))

    track_len_by_net: dict[str, float] = collections.defaultdict(float)
    tracks_by_layer: dict[str, int] = {name: 0 for name in cu_names}
    via_pts: list[tuple[float, float]] = []
    track_count = 0
    via_count = 0
    total_track_len = 0.0
    wide_track_len = 0.0
    min_track_w = math.inf
    max_track_w = 0.0
    min_via_dia = math.inf
    min_via_drill = math.inf

    for item in board.GetTracks():
        t = item.Type()
        if t in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T):
            track_count += 1
            lname = board.GetLayerName(item.GetLayer())
            tracks_by_layer[lname] = tracks_by_layer.get(lname, 0) + 1
            if t == pcbnew.PCB_ARC_T:
                seg_len = pcbnew.ToMM(item.GetLength())
            else:
                s, e = item.GetStart(), item.GetEnd()
                seg_len = math.hypot(pcbnew.ToMM(e.x - s.x), pcbnew.ToMM(e.y - s.y))
            total_track_len += seg_len
            w = pcbnew.ToMM(item.GetWidth())
            if w > 0:
                min_track_w = min(min_track_w, w)
                max_track_w = max(max_track_w, w)
                if w >= 0.40 - 1e-4:
                    wide_track_len += seg_len
            nn = item.GetNetname()
            if nn:
                track_len_by_net[nn] += seg_len
        elif t == pcbnew.PCB_VIA_T:
            via_count += 1
            vp = item.GetPosition()
            via_pts.append((pcbnew.ToMM(vp.x), pcbnew.ToMM(vp.y)))
            dia = pcbnew.ToMM(item.GetWidth(fcu))
            drill = pcbnew.ToMM(
                item.GetDrillValue() if hasattr(item, "GetDrillValue") else item.GetDrill()
            )
            if dia > 0:
                min_via_dia = min(min_via_dia, dia)
            if drill > 0:
                min_via_drill = min(min_via_drill, drill)

    via_dispersion_mm = 0.0
    if len(via_pts) >= 2:
        nn_dists = []
        for idx_a, (xa, ya) in enumerate(via_pts):
            min_d = min(
                math.hypot(xa - xb, ya - yb)
                for idx_b, (xb, yb) in enumerate(via_pts)
                if idx_b != idx_a
            )
            nn_dists.append(min_d)
        via_dispersion_mm = round(sum(nn_dists) / len(nn_dists), 3)

    detour_ratios: list[float] = []
    for nn, pts in net_pads.items():
        if len(pts) < 2 or track_len_by_net.get(nn, 0.0) <= 0.1:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        hpwl = (max(xs) - min(xs)) + (max(ys) - min(ys))
        if hpwl >= 0.5:
            detour_ratios.append(track_len_by_net[nn] / hpwl)
    detour_ratios.sort()
    avg_detour = round(sum(detour_ratios) / len(detour_ratios), 3) if detour_ratios else 1.0
    p95_detour = (
        round(detour_ratios[min(len(detour_ratios) - 1, int(0.95 * len(detour_ratios)))], 3)
        if detour_ratios
        else 1.0
    )

    return {
        "layer_count": len(cu_stack),
        "copper_layers": cu_names,
        "board_size_mm": [width_mm, height_mm],
        "footprint_count": len(board.GetFootprints()),
        "pad_count": pad_count,
        "net_count": board.GetNetCount(),
        "track_count": track_count,
        "tracks_by_layer": tracks_by_layer,
        "total_track_length_mm": round(total_track_len, 3),
        "via_count": via_count,
        "via_dispersion_mm": via_dispersion_mm,
        "zone_count": len(board.Zones()),
        "routed_multi_pin_nets": len(detour_ratios),
        "avg_detour_ratio": avg_detour,
        "p95_detour_ratio": p95_detour,
        "min_track_width_mm": None if math.isinf(min_track_w) else round(min_track_w, 4),
        "max_track_width_mm": round(max_track_w, 4) if max_track_w > 0.0 else None,
        "wide_track_length_mm": round(wide_track_len, 3),
        "min_via_diameter_mm": None if math.isinf(min_via_dia) else round(min_via_dia, 4),
        "min_via_drill_mm": None if math.isinf(min_via_drill) else round(min_via_drill, 4),
    }


def check_jlc_dfm(
    board: pcbnew.BOARD,
    fab_profiles: dict[str, Any],
    staged_pcb: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Evaluate trace widths, via dimensions, and default clearance against JLCPCB standard rules."""
    jlc = fab_profiles.get("jlc_standard", {})
    cu_stack = list(board.GetEnabledLayers().CuStack())
    fcu = cu_stack[0] if cu_stack else pcbnew.F_Cu
    tier_key = "two_layer" if len(cu_stack) <= 2 else "multi_layer"
    thresh = jlc.get(tier_key, {})
    req_w = float(thresh.get("min_track_width_mm", 0.127))
    req_clr = float(thresh.get("min_clearance_mm", 0.127))
    req_drill = float(thresh.get("min_via_drill_mm", 0.30))
    req_via_dia = float(thresh.get("min_via_diameter_mm", 0.45))

    ds = board.GetDesignSettings()
    board_min_clr = pcbnew.ToMM(ds.m_MinClearance)
    if staged_pcb is not None:
        pro_path = staged_pcb.with_suffix(".kicad_pro")
        if pro_path.exists():
            try:
                pro_data = json.loads(pro_path.read_text(encoding="utf-8"))
                classes = pro_data.get("net_settings", {}).get("classes", [])
                default_nc = next(
                    (c for c in classes if c.get("name") == "Default"),
                    classes[0] if classes else None,
                )
                if default_nc and "clearance" in default_nc:
                    board_min_clr = float(default_nc["clearance"])
            except Exception:
                pass
    if board_min_clr <= 0.0 and hasattr(ds, "GetSmallestClearanceValue"):
        board_min_clr = pcbnew.ToMM(ds.GetSmallestClearanceValue())

    below_track = 0
    below_via_dia = 0
    below_via_drill = 0
    min_w = math.inf
    min_vd = math.inf
    min_dr = math.inf
    for item in board.GetTracks():
        t = item.Type()
        if t in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T):
            w = pcbnew.ToMM(item.GetWidth())
            if w > 0:
                min_w = min(min_w, w)
                if w + 1e-4 < req_w:
                    below_track += 1
        elif t == pcbnew.PCB_VIA_T:
            dia = pcbnew.ToMM(item.GetWidth(fcu))
            drill = pcbnew.ToMM(
                item.GetDrillValue() if hasattr(item, "GetDrillValue") else item.GetDrill()
            )
            if dia > 0:
                min_vd = min(min_vd, dia)
                if dia + 1e-4 < req_via_dia:
                    below_via_dia += 1
            if drill > 0:
                min_dr = min(min_dr, drill)
                if drill + 1e-4 < req_drill:
                    below_via_drill += 1

    return {
        "profile": "jlc_standard",
        "tier": tier_key,
        "thresholds_mm": thresh,
        "default_netclass_clearance_mm": round(board_min_clr, 4),
        "clearance_below_jlc_default": board_min_clr + 1e-4 < req_clr,
        "min_observed_mm": {
            "track_width": None if math.isinf(min_w) else round(min_w, 4),
            "via_diameter": None if math.isinf(min_vd) else round(min_vd, 4),
            "via_drill": None if math.isinf(min_dr) else round(min_dr, 4),
        },
        "below_standard_counts": {
            "tracks": below_track,
            "via_diameter": below_via_dia,
            "via_drill": below_via_drill,
        },
        "jlc_standard_ready": (
            below_track == 0
            and below_via_dia == 0
            and below_via_drill == 0
            and not (board_min_clr + 1e-4 < req_clr)
        ),
    }


def render_hidden_ground_pngs(
    board: pcbnew.BOARD,
    out_dir: pathlib.Path,
    prefix: str,
    board_title: str,
    only_layers: set[str] | None = None,
) -> list[str]:
    """Render per-copper-layer PNGs with zones/ground copper hidden for visual inspection."""
    if Image is None or ImageDraw is None:
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    bb = board.GetBoardEdgesBoundingBox()
    bx0 = pcbnew.ToMM(bb.GetX()) - 2.0
    by0 = pcbnew.ToMM(bb.GetY()) - 2.0
    bw = max(5.0, pcbnew.ToMM(bb.GetWidth()) + 4.0)
    bh = max(5.0, pcbnew.ToMM(bb.GetHeight()) + 4.0)
    scale = max(8.0, min(20.0, 1800.0 / max(bw, bh)))
    img_w = max(200, int(math.ceil(bw * scale)))
    img_h = max(200, int(math.ceil(bh * scale)))

    def to_px(x_mm: float, y_mm: float) -> tuple[int, int]:
        return (int(round((x_mm - bx0) * scale)), int(round((y_mm - by0) * scale)))

    cu_stack = list(board.GetEnabledLayers().CuStack())
    fcu = cu_stack[0] if cu_stack else pcbnew.F_Cu
    layer_colors = [
        (255, 85, 85),
        (90, 195, 255),
        (255, 180, 70),
        (140, 175, 255),
    ]
    saved_paths: list[str] = []

    for idx, klid in enumerate(cu_stack):
        lname = board.GetLayerName(klid)
        if only_layers is not None and lname not in only_layers:
            continue
        img = Image.new("RGB", (img_w, img_h), (16, 18, 24))
        draw = ImageDraw.Draw(img)

        ox0, oy0 = to_px(pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()))
        ox1, oy1 = to_px(pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
        draw.rectangle([ox0, oy0, ox1, oy1], outline=(110, 115, 130), width=2)
        for dw in board.GetDrawings():
            if dw.GetLayer() == pcbnew.Edge_Cuts and isinstance(dw, pcbnew.PCB_SHAPE):
                if dw.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                    s, e = dw.GetStart(), dw.GetEnd()
                    draw.line(
                        [to_px(pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)), to_px(pcbnew.ToMM(e.x), pcbnew.ToMM(e.y))],
                        fill=(180, 185, 200),
                        width=2,
                    )

        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if not pad.GetLayerSet().Contains(klid):
                    continue
                pos = pad.GetPosition()
                sz = pad.GetSize()
                px, py = to_px(pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))
                w_mm, h_mm = pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)
                rx = max(2, int(round(0.5 * w_mm * scale)))
                ry = max(2, int(round(0.5 * h_mm * scale)))
                col = (95, 210, 125) if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH else (175, 165, 130)
                shape = pad.GetShape()
                deg = float(pad.GetOrientationDegrees())
                deg_mod90 = deg % 90.0
                is_axis_aligned = deg_mod90 < 1e-3 or (90.0 - deg_mod90) < 1e-3
                if shape == pcbnew.PAD_SHAPE_CIRCLE and abs(rx - ry) <= 1:
                    draw.ellipse([px - rx, py - ry, px + rx, py + ry], fill=col)
                elif is_axis_aligned:
                    q90 = int(round(deg / 90.0)) % 2
                    if q90 == 1:
                        rx, ry = ry, rx
                    if shape == pcbnew.PAD_SHAPE_OVAL:
                        draw.rounded_rectangle([px - rx, py - ry, px + rx, py + ry], radius=min(rx, ry), fill=col)
                    elif shape == pcbnew.PAD_SHAPE_ROUNDRECT:
                        draw.rounded_rectangle(
                            [px - rx, py - ry, px + rx, py + ry],
                            radius=max(1, int(round(0.25 * min(rx, ry)))),
                            fill=col,
                        )
                    else:
                        draw.rectangle([px - rx, py - ry, px + rx, py + ry], fill=col)
                else:
                    cx_mm, cy_mm = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                    hw_mm, hh_mm = 0.5 * w_mm, 0.5 * h_mm
                    rad = math.radians(-deg)
                    cs, sn = math.cos(rad), math.sin(rad)
                    pts = [
                        to_px(cx_mm + lx * cs - ly * sn, cy_mm + lx * sn + ly * cs)
                        for lx, ly in ((-hw_mm, -hh_mm), (hw_mm, -hh_mm), (hw_mm, hh_mm), (-hw_mm, hh_mm))
                    ]
                    draw.polygon(pts, fill=col)
                if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                    dsz = pad.GetDrillSize()
                    dw_mm, dh_mm = pcbnew.ToMM(dsz.x), pcbnew.ToMM(dsz.y)
                    if dw_mm > 0.0 and dh_mm > 0.0:
                        drx = max(1, int(round(0.5 * dw_mm * scale)))
                        dry = max(1, int(round(0.5 * dh_mm * scale)))
                        if is_axis_aligned and int(round(deg / 90.0)) % 2 == 1:
                            drx, dry = dry, drx
                        draw.ellipse([px - drx, py - dry, px + drx, py + dry], fill=(16, 18, 24))

        trk_col = layer_colors[idx % len(layer_colors)]
        trk_n = 0
        for item in board.GetTracks():
            if item.GetLayer() != klid:
                continue
            if item.Type() == pcbnew.PCB_TRACE_T:
                trk_n += 1
                s, e = item.GetStart(), item.GetEnd()
                w_px = max(1, int(round(pcbnew.ToMM(item.GetWidth()) * scale)))
                draw.line(
                    [to_px(pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)), to_px(pcbnew.ToMM(e.x), pcbnew.ToMM(e.y))],
                    fill=trk_col,
                    width=w_px,
                )
            elif item.Type() == pcbnew.PCB_ARC_T:
                trk_n += 1
                w_px = max(1, int(round(pcbnew.ToMM(item.GetWidth()) * scale)))
                for (ax, ay), (bx, by) in discretize_arc_to_segments(item):
                    draw.line([to_px(ax, ay), to_px(bx, by)], fill=trk_col, width=w_px)

        via_n = 0
        for item in board.GetTracks():
            if item.Type() == pcbnew.PCB_VIA_T:
                via_n += 1
                p = item.GetPosition()
                cx, cy = to_px(pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))
                r_px = max(2, int(round(0.5 * pcbnew.ToMM(item.GetWidth(fcu)) * scale)))
                hr_px = max(1, int(round(0.35 * r_px)))
                draw.ellipse([cx - r_px, cy - r_px, cx + r_px, cy + r_px], fill=(245, 220, 90))
                draw.ellipse([cx - hr_px, cy - hr_px, cx + hr_px, cy + hr_px], fill=(16, 18, 24))

        draw.rectangle([4, 4, min(img_w - 4, 620), 26], fill=(10, 12, 16))
        draw.text(
            (10, 8),
            f"{board_title} | {lname} | GROUND HIDDEN | tracks={trk_n} vias={via_n}",
            fill=(235, 240, 245),
        )
        out_path = out_dir / f"{prefix}__{_sanitize_name(lname)}_nognd.png"
        img.save(out_path)
        saved_paths.append(str(out_path))
    return saved_paths


def judge_board(
    pcb_path: pathlib.Path,
    entry: dict[str, Any] | None = None,
    fab_profiles: dict[str, Any] | None = None,
    fab_profile: str | None = "jlc",
    run_canary: bool = True,
    render_dir: pathlib.Path | None = None,
    render_prefix: str | None = None,
) -> dict[str, Any]:
    """Grade any routed `.kicad_pcb` triplet with KiCad 10 DRC, DRU canary, and geometry metrics."""
    entry = entry or {}
    fab_profiles = fab_profiles or {}
    exemptions = set(entry.get("known_oracle_exemptions", []))
    exempt_intrinsic = bool(entry.get("exempt_footprint_intrinsic_drc", False))

    with tempfile.TemporaryDirectory(prefix="kicad_judge_") as td:
        tdp = pathlib.Path(td)
        staged = stage_board_triplet(pcb_path, tdp)
        board = pcbnew.LoadBoard(str(staged))

        metrics = collect_board_metrics(board)
        drc_raw = run_kicad_drc(staged, tdp / "kicad_drc.json", refill_zones=True)
        drc = classify_drc(drc_raw, staged, exemptions=exemptions, exempt_intrinsic=exempt_intrinsic)
        canary = run_dru_canary(staged, tdp) if run_canary else {"dru_compiled": None}

        gate_passed = drc["kicad_fatal_routing_drc"] == 0 and drc["kicad_unconnected"] == 0
        if run_canary and canary.get("dru_compiled") is False:
            gate_passed = False

        out: dict[str, Any] = {
            "has_pro": (tdp / f"{staged.stem}.kicad_pro").exists(),
            "has_dru": (tdp / f"{staged.stem}.kicad_dru").exists(),
            "metrics": metrics,
            "drc": drc,
            "dru_canary": canary,
            "gate_passed": gate_passed,
        }
        if fab_profile == "jlc" and fab_profiles:
            out["jlc_dfm"] = check_jlc_dfm(board, fab_profiles, staged_pcb=staged)
        if render_dir is not None:
            title = entry.get("name") or pcb_path.stem
            prefix = render_prefix or (entry.get("id") or pcb_path.stem)
            out["renders"] = render_hidden_ground_pngs(board, render_dir, prefix, title)
        return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Router-agnostic KiCad 10 DRC & metrics judge")
    parser.add_argument("--pcb", type=pathlib.Path, required=True, help="Path to `.kicad_pcb` triplet")
    parser.add_argument("--manifest", type=pathlib.Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--board-id", default=None, help="Optional manifest board ID for exemptions")
    parser.add_argument("--fab-profile", choices=("jlc", "none"), default="jlc")
    parser.add_argument("--no-canary", action="store_true", help="Skip 99mm DRU canary compilation probe")
    parser.add_argument("--render-dir", type=pathlib.Path, default=None)
    parser.add_argument("--output", type=pathlib.Path, default=None)
    args = parser.parse_args()

    manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8")) if args.manifest.exists() else {}
    entry = None
    if args.board_id:
        entry = next((b for b in manifest.get("boards", []) if b["id"] == args.board_id), None)
        if entry is None:
            print(f"Unknown board_id: {args.board_id}", file=sys.stderr)
            return 2

    fab = None if args.fab_profile == "none" else args.fab_profile
    result = judge_board(
        args.pcb,
        entry=entry,
        fab_profiles=manifest.get("fab_profiles", {}),
        fab_profile=fab,
        run_canary=not args.no_canary,
        render_dir=args.render_dir,
    )
    result["pcb"] = str(args.pcb)
    result["kicad_version"] = get_kicad_version()

    payload = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if result["gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
