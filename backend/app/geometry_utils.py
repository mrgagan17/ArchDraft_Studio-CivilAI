from __future__ import annotations

import math
from collections import deque
from typing import Dict, List, Optional, Tuple
from shapely.geometry import box

from .models import (
    DimensionChain,
    Opening,
    Room,
    ValidationSummary,
)


def snap_inch(feet: float) -> float:
    """Snap a dimension in feet to the nearest 1 inch (1/12 ft)."""
    return round(feet * 12.0) / 12.0


def format_ft_in(feet: float) -> str:
    """Format decimal feet into architectural Feet-Inches notation like 16'0\" or 12'6\"."""
    total_inches = int(round(feet * 12.0))
    if total_inches < 0:
        total_inches = 0
    ft = total_inches // 12
    inches = total_inches % 12
    return f"{ft}'{inches}\""


def compute_plot_dimensions(
    target_sqft: float,
    aspect_ratio: float,
    custom_width_ft: Optional[float] = None,
    custom_length_ft: Optional[float] = None,
) -> Tuple[float, float]:
    """
    Compute exact outer plot (width, length) in feet snapped to 1-inch increments,
    such that width * length is within +-1% of target_sqft.
    """
    if custom_width_ft and custom_length_ft:
        return snap_inch(custom_width_ft), snap_inch(custom_length_ft)

    # W * L = target_sqft, L / W = aspect_ratio => W = sqrt(target_sqft / aspect_ratio)
    raw_w = math.sqrt(target_sqft / aspect_ratio)
    # Snap width to nearest 0.5 ft first for clean architectural grids, fallback to 1 inch
    w = round(raw_w * 2.0) / 2.0
    if w < 18.0:
        w = snap_inch(raw_w)
    l = snap_inch(target_sqft / w)

    # Fine-tune if rounding shifted product outside +-0.5%
    best_w, best_l = w, l
    best_err = abs(w * l - target_sqft)
    if best_err > target_sqft * 0.005:
        for dw_in in range(-6, 7):
            cand_w = snap_inch(raw_w + dw_in / 12.0)
            if cand_w < 15.0:
                continue
            cand_l = snap_inch(target_sqft / cand_w)
            err = abs(cand_w * cand_l - target_sqft)
            if err < best_err:
                best_w, best_l, best_err = cand_w, cand_l, err

    return best_w, best_l


def validate_wall_plan(
    target_sqft: float,
    outer_width: float,
    outer_length: float,
    rooms: List[Room],
    openings: List[Opening],
    dimension_chains: List[DimensionChain],
    notes: Optional[List[str]] = None,
) -> ValidationSummary:
    """
    Validate exact mathematical footprint, zero Shapely polygon overlaps,
    100% door/archway connectivity, and exact outer dimension chain sums.
    """
    builtup = outer_width * outer_length
    area_diff_pct = abs(builtup - target_sqft) / target_sqft * 100.0
    within_1_percent = area_diff_pct <= 1.0

    # 1. Check Shapely overlaps across all rooms
    polys = [(r.id, box(r.x, r.y, r.x + r.width, r.y + r.height)) for r in rooms]
    overlap_count = 0
    for i in range(len(polys)):
        id_a, poly_a = polys[i]
        for j in range(i + 1, len(polys)):
            id_b, poly_b = polys[j]
            if poly_a.intersects(poly_b):
                # Check strict positive intersection area (rooms separated by walls should not even touch)
                inter = poly_a.intersection(poly_b)
                if inter.area > 1e-6 or poly_a.intersects(poly_b):
                    overlap_count += 1

    # 2. Check room connectivity via doors & archways
    adj: Dict[str, set] = {r.id: set() for r in rooms}
    adj["EXTERIOR"] = set()
    for op in openings:
        if op.kind in ("door", "archway"):
            if op.room_a in adj and op.room_b in adj:
                adj[op.room_a].add(op.room_b)
                adj[op.room_b].add(op.room_a)

    # Start BFS from EXTERIOR -> reaches Verandah/Staircase -> Hall -> all rooms
    visited = set()
    queue = deque(["EXTERIOR"])
    while queue:
        curr = queue.popleft()
        if curr in visited:
            continue
        visited.add(curr)
        for nxt in adj.get(curr, ()):
            if nxt not in visited:
                queue.append(nxt)

    unconnected = [r.id for r in rooms if r.id not in visited]

    # 3. Check dimension chains sum exactly to outer_width / outer_length
    dim_chains_exact = True
    for chain in dimension_chains:
        expected = outer_width if chain.side in ("top", "bottom") else outer_length
        seg_sum = sum(seg.value_ft for seg in chain.segments)
        if abs(chain.total_ft - expected) > 1e-3 or abs(seg_sum - expected) > 1e-2:
            dim_chains_exact = False
            break

    return ValidationSummary(
        area_diff_pct=round(area_diff_pct, 4),
        within_1_percent=within_1_percent,
        overlap_count=overlap_count,
        unconnected_rooms=unconnected,
        dim_chains_exact=dim_chains_exact,
        notes=notes or [],
    )


def get_door_clearance_boxes(openings: List[Opening]) -> List[Tuple[float, float, float, float]]:
    """
    Return bounding boxes (x1, y1, x2, y2) representing door swing zones so furniture
    placement never blocks any door arc or main entrance.
    """
    boxes: List[Tuple[float, float, float, float]] = []
    for op in openings:
        if op.kind == "door":
            w = op.width_ft
            pad = 0.25
            if op.orientation == "H":
                cx = op.x
                cy = op.y
                if op.swing_dir == "N":
                    boxes.append((cx - w / 2 - pad, cy - w - pad, cx + w / 2 + pad, cy + pad))
                elif op.swing_dir == "S":
                    boxes.append((cx - w / 2 - pad, cy - pad, cx + w / 2 + pad, cy + w + pad))
                else:
                    boxes.append((cx - w / 2 - pad, cy - w - pad, cx + w / 2 + pad, cy + w + pad))
            else:
                cx = op.x
                cy = op.y
                if op.swing_dir == "W":
                    boxes.append((cx - w - pad, cy - w / 2 - pad, cx + pad, cy + w / 2 + pad))
                elif op.swing_dir == "E":
                    boxes.append((cx - pad, cy - w / 2 - pad, cx + w + pad, cy + w / 2 + pad))
                else:
                    boxes.append((cx - w - pad, cy - w / 2 - pad, cx + w + pad, cy + w / 2 + pad))
        elif op.kind == "archway":
            pad = 1.0
            if op.orientation == "H":
                boxes.append((op.x - op.width_ft / 2, op.y - pad, op.x + op.width_ft / 2, op.y + pad))
            else:
                boxes.append((op.x - pad, op.y - op.width_ft / 2, op.x + pad, op.y + op.width_ft / 2))
    return boxes
