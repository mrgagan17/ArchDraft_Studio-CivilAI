from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .geometry_utils import (
    compute_plot_dimensions,
    format_ft_in,
    snap_inch,
    validate_wall_plan,
)
from .models import (
    Column,
    DimensionChain,
    DimensionSegment,
    FacingType,
    Opening,
    ProjectInput,
    Room,
    WallPlanOption,
    WallSegment,
    WallType,
)


WALL_THICKNESS: Dict[WallType, float] = {
    "outer_9": 0.75,        # 9" Laterite wall
    "internal_6": 0.50,     # 6" Block wall
    "partition_4": 1.0 / 3.0,  # 4" Brick partition (exact 4.0 inches)
}


@dataclass
class CellSpec:
    id: str
    name: str
    category: str
    cx1: float
    cy1: float
    cx2: float
    cy2: float
    is_open_to_sky: bool = False


@dataclass
class EdgeOpeningSpec:
    room_a: str
    room_b: str  # room id or "EXTERIOR"
    mark: str    # MD, D, D1, d, D2, O, W, W2, V
    kind: str    # door, archway, window, ventilator
    width_ft: float
    height_ft: float
    sill_ft: float
    lintel_ft: float
    pos_ratio: float = 0.5  # position along shared overlap segment [0.15..0.85]
    swing_into: Optional[str] = None  # room id into which door swings
    description: str = ""


class ArchitecturalLayoutBuilder:
    """
    Centerline-based 2D spatial layout compiler.
    Given non-overlapping centerline cells tiling [0, W] x [0, L],
    it computes exact wall segments (9"/6"/4"), exact interior clear Room polygons,
    RCC columns at intersections, door/window placements along shared edges,
    and mathematically exact outer dimension chains.
    """

    def __init__(
        self,
        width: float,
        length: float,
        facing: FacingType,
        bhk: int,
        target_sqft: float,
    ) -> None:
        self.width = width
        self.length = length
        self.facing = facing
        self.bhk = bhk
        self.target_sqft = target_sqft
        self.cells: List[CellSpec] = []
        self.edge_wall_overrides: Dict[Tuple[str, str], WallType] = {}
        self.opening_specs: List[EdgeOpeningSpec] = []

    def add_cell(
        self,
        id: str,
        name: str,
        category: str,
        cx1: float,
        cy1: float,
        cx2: float,
        cy2: float,
        is_open_to_sky: bool = False,
    ) -> None:
        self.cells.append(
            CellSpec(
                id=id,
                name=name,
                category=category,
                cx1=round(cx1, 4),
                cy1=round(cy1, 4),
                cx2=round(cx2, 4),
                cy2=round(cy2, 4),
                is_open_to_sky=is_open_to_sky,
            )
        )

    def set_wall_type(self, room_a: str, room_b: str, wall_type: WallType) -> None:
        key = tuple(sorted((room_a, room_b)))
        self.edge_wall_overrides[key] = wall_type  # type: ignore[assignment]

    def add_opening(self, spec: EdgeOpeningSpec) -> None:
        self.opening_specs.append(spec)

    def mirror_horizontal(self) -> None:
        """Mirror all cells horizontally (x -> W - x) for Vastu orientation."""
        for c in self.cells:
            nx1 = round(self.width - c.cx2, 4)
            nx2 = round(self.width - c.cx1, 4)
            c.cx1, c.cx2 = nx1, nx2

    def _infer_wall_type(self, cell_a: CellSpec, cell_b: Optional[CellSpec]) -> WallType:
        if cell_b is None:
            return "outer_9"
        key = tuple(sorted((cell_a.id, cell_b.id)))
        if key in self.edge_wall_overrides:
            return self.edge_wall_overrides[key]
        light_cats = {"bath", "pooja", "utility", "store", "corridor"}
        if cell_a.category in light_cats or cell_b.category in light_cats:
            return "partition_4"
        return "internal_6"

    def _collect_boundaries(self) -> Tuple[List[WallSegment], Dict[str, Tuple[float, float, float, float]]]:
        """
        Compute exact wall segments and inward-offset clear interior bounding boxes for every cell.
        """
        eps = 1e-3
        # Track inward inset per cell side: [left, top, right, bottom]
        insets: Dict[str, List[float]] = {c.id: [0.0, 0.0, 0.0, 0.0] for c in self.cells}
        raw_walls: List[Tuple[str, float, float, float, WallType, str, str, str]] = []
        # tuple: (orient, fixed_coord, start, end, wall_type, room_a, room_b, id_hint)

        # Outer boundary inset = 0.75 (9" wall occupies [0, 0.75] and [W-0.75, W])
        for c in self.cells:
            if abs(c.cx1 - 0.0) < eps:
                insets[c.id][0] = WALL_THICKNESS["outer_9"]
            if abs(c.cy1 - 0.0) < eps:
                insets[c.id][1] = WALL_THICKNESS["outer_9"]
            if abs(c.cx2 - self.width) < eps:
                insets[c.id][2] = WALL_THICKNESS["outer_9"]
            if abs(c.cy2 - self.length) < eps:
                insets[c.id][3] = WALL_THICKNESS["outer_9"]

        # Outer walls along the 4 perimeter sides (skip outer wall where Verandah front is open? No, keep 9" plinth/parapet or full wall with wide O opening!)
        # Actually, let's split outer walls along cell boundaries so each segment tracks its room_a -> EXTERIOR!
        for c in self.cells:
            if abs(c.cx1 - 0.0) < eps:
                raw_walls.append(("V", 0.375, c.cy1, c.cy2, "outer_9", c.id, "EXTERIOR", f"W_L_{c.id}"))
            if abs(c.cx2 - self.width) < eps:
                raw_walls.append(("V", self.width - 0.375, c.cy1, c.cy2, "outer_9", c.id, "EXTERIOR", f"W_R_{c.id}"))
            if abs(c.cy1 - 0.0) < eps:
                raw_walls.append(("H", 0.375, c.cx1, c.cx2, "outer_9", c.id, "EXTERIOR", f"W_T_{c.id}"))
            if abs(c.cy2 - self.length) < eps:
                raw_walls.append(("H", self.length - 0.375, c.cx1, c.cx2, "outer_9", c.id, "EXTERIOR", f"W_B_{c.id}"))

        # Internal shared edges between pairs of cells
        for i in range(len(self.cells)):
            a = self.cells[i]
            for j in range(i + 1, len(self.cells)):
                b = self.cells[j]
                # Vertical shared edge (a.cx2 == b.cx1 or b.cx2 == a.cx1)
                if abs(a.cx2 - b.cx1) < eps or abs(b.cx2 - a.cx1) < eps:
                    oy1 = max(a.cy1, b.cy1)
                    oy2 = min(a.cy2, b.cy2)
                    if oy2 - oy1 > eps:
                        wt = self._infer_wall_type(a, b)
                        half_t = WALL_THICKNESS[wt] / 2.0
                        x_coord = a.cx2 if abs(a.cx2 - b.cx1) < eps else b.cx2
                        if abs(a.cx2 - b.cx1) < eps:
                            insets[a.id][2] = max(insets[a.id][2], half_t)
                            insets[b.id][0] = max(insets[b.id][0], half_t)
                        else:
                            insets[b.id][2] = max(insets[b.id][2], half_t)
                            insets[a.id][0] = max(insets[a.id][0], half_t)
                        raw_walls.append(("V", x_coord, oy1, oy2, wt, a.id, b.id, f"W_V_{a.id}_{b.id}"))

                # Horizontal shared edge (a.cy2 == b.cy1 or b.cy2 == a.cy1)
                if abs(a.cy2 - b.cy1) < eps or abs(b.cy2 - a.cy1) < eps:
                    ox1 = max(a.cx1, b.cx1)
                    ox2 = min(a.cx2, b.cx2)
                    if ox2 - ox1 > eps:
                        wt = self._infer_wall_type(a, b)
                        half_t = WALL_THICKNESS[wt] / 2.0
                        y_coord = a.cy2 if abs(a.cy2 - b.cy1) < eps else b.cy2
                        if abs(a.cy2 - b.cy1) < eps:
                            insets[a.id][3] = max(insets[a.id][3], half_t)
                            insets[b.id][1] = max(insets[b.id][1], half_t)
                        else:
                            insets[b.id][3] = max(insets[b.id][3], half_t)
                            insets[a.id][1] = max(insets[a.id][1], half_t)
                        raw_walls.append(("H", y_coord, ox1, ox2, wt, a.id, b.id, f"W_H_{a.id}_{b.id}"))

        walls: List[WallSegment] = []
        for idx, (orient, fixed, s, e, wt, ra, rb, hid) in enumerate(raw_walls):
            t = WALL_THICKNESS[wt]
            if orient == "H":
                walls.append(
                    WallSegment(
                        id=hid,
                        x1=round(s, 4),
                        y1=round(fixed, 4),
                        x2=round(e, 4),
                        y2=round(fixed, 4),
                        thickness=t,
                        wall_type=wt,
                        orientation="H",
                    )
                )
            else:
                walls.append(
                    WallSegment(
                        id=hid,
                        x1=round(fixed, 4),
                        y1=round(s, 4),
                        x2=round(fixed, 4),
                        y2=round(e, 4),
                        thickness=t,
                        wall_type=wt,
                        orientation="V",
                    )
                )

        clear_boxes: Dict[str, Tuple[float, float, float, float]] = {}
        for c in self.cells:
            l_in, t_in, r_in, b_in = insets[c.id]
            x1 = round(c.cx1 + l_in, 4)
            y1 = round(c.cy1 + t_in, 4)
            x2 = round(c.cx2 - r_in, 4)
            y2 = round(c.cy2 - b_in, 4)
            clear_boxes[c.id] = (x1, y1, x2, y2)

        return walls, clear_boxes

    def _compute_columns(self, walls: List[WallSegment]) -> List[Column]:
        """Place magenta RCC columns at outer corners and structural 6"/9" wall intersections."""
        pts: List[Tuple[float, float]] = []
        # Always include 4 outer corners at wall centerline (0.375, W-0.375)
        ox_vals = [0.375, self.width - 0.375]
        oy_vals = [0.375, self.length - 0.375]
        for ox in ox_vals:
            for oy in oy_vals:
                pts.append((ox, oy))

        h_walls = [w for w in walls if w.orientation == "H" and w.wall_type in ("outer_9", "internal_6")]
        v_walls = [w for w in walls if w.orientation == "V" and w.wall_type in ("outer_9", "internal_6")]

        for hw in h_walls:
            for vw in v_walls:
                hx1, hx2 = min(hw.x1, hw.x2), max(hw.x1, hw.x2)
                vy1, vy2 = min(vw.y1, vw.y2), max(vw.y1, vw.y2)
                if (hx1 - 0.8 <= vw.x1 <= hx2 + 0.8) and (vy1 - 0.8 <= hw.y1 <= vy2 + 0.8):
                    pts.append((vw.x1, hw.y1))

        # Deduplicate points closer than 2.0 ft so we don't stack columns tightly
        unique_pts: List[Tuple[float, float]] = []
        for px, py in pts:
            if all(math.hypot(px - ux, py - uy) > 2.2 for ux, uy in unique_pts):
                unique_pts.append((px, py))

        cols: List[Column] = []
        for i, (px, py) in enumerate(unique_pts, start=1):
            cols.append(
                Column(
                    id=f"C{i}",
                    x=round(px, 4),
                    y=round(py, 4),
                    width=0.75,
                    height=1.0,
                )
            )
        return cols

    def _resolve_openings(
        self,
        walls: List[WallSegment],
        clear_boxes: Dict[str, Tuple[float, float, float, float]],
    ) -> List[Opening]:
        """Map each EdgeOpeningSpec onto its exact shared wall segment."""
        cell_map = {c.id: c for c in self.cells}
        wall_lookup: Dict[Tuple[str, str], List[WallSegment]] = {}
        eps = 1e-3

        # Re-match walls to pairs (room_a, room_b) via id hint or geometry
        for w in walls:
            # Find matching cell(s)
            if w.orientation == "H":
                y = w.y1
                if abs(y - 0.375) < eps:
                    for c in self.cells:
                        if abs(c.cy1 - 0.0) < eps and abs(c.cx1 - w.x1) < eps:
                            wall_lookup.setdefault(tuple(sorted((c.id, "EXTERIOR"))), []).append(w)
                elif abs(y - (self.length - 0.375)) < eps:
                    for c in self.cells:
                        if abs(c.cy2 - self.length) < eps and abs(c.cx1 - w.x1) < eps:
                            wall_lookup.setdefault(tuple(sorted((c.id, "EXTERIOR"))), []).append(w)
                else:
                    top_cells = [c for c in self.cells if abs(c.cy2 - y) < eps]
                    bot_cells = [c for c in self.cells if abs(c.cy1 - y) < eps]
                    for tc in top_cells:
                        for bc in bot_cells:
                            ox1 = max(tc.cx1, bc.cx1)
                            ox2 = min(tc.cx2, bc.cx2)
                            if abs(ox1 - w.x1) < eps and abs(ox2 - w.x2) < eps:
                                wall_lookup.setdefault(tuple(sorted((tc.id, bc.id))), []).append(w)
            else:
                x = w.x1
                if abs(x - 0.375) < eps:
                    for c in self.cells:
                        if abs(c.cx1 - 0.0) < eps and abs(c.cy1 - w.y1) < eps:
                            wall_lookup.setdefault(tuple(sorted((c.id, "EXTERIOR"))), []).append(w)
                elif abs(x - (self.width - 0.375)) < eps:
                    for c in self.cells:
                        if abs(c.cx2 - self.width) < eps and abs(c.cy1 - w.y1) < eps:
                            wall_lookup.setdefault(tuple(sorted((c.id, "EXTERIOR"))), []).append(w)
                else:
                    left_cells = [c for c in self.cells if abs(c.cx2 - x) < eps]
                    right_cells = [c for c in self.cells if abs(c.cx1 - x) < eps]
                    for lc in left_cells:
                        for rc in right_cells:
                            oy1 = max(lc.cy1, rc.cy1)
                            oy2 = min(lc.cy2, rc.cy2)
                            if abs(oy1 - w.y1) < eps and abs(oy2 - w.y2) < eps:
                                wall_lookup.setdefault(tuple(sorted((lc.id, rc.id))), []).append(w)

        resolved: List[Opening] = []
        used_per_wall: Dict[str, List[Tuple[float, float]]] = {}

        for idx, spec in enumerate(self.opening_specs, start=1):
            key = tuple(sorted((spec.room_a, spec.room_b)))
            cands = wall_lookup.get(key, [])
            if not cands:
                continue

            # For EXTERIOR openings, pick appropriate outer wall:
            # if there are multiple outer walls for a corner room, prefer the side matching hint or longest
            chosen_wall = cands[0]
            if len(cands) > 1:
                # Prefer longer span so windows fit comfortably
                chosen_wall = max(
                    cands,
                    key=lambda ww: abs(ww.x2 - ww.x1) if ww.orientation == "H" else abs(ww.y2 - ww.y1),
                )
                # If this is a window and another window already sits on cands[0], pick cands[1] for cross-ventilation
                for cw in cands:
                    if cw.id not in used_per_wall:
                        span = abs(cw.x2 - cw.x1) if cw.orientation == "H" else abs(cw.y2 - cw.y1)
                        if span >= spec.width_ft + 1.2:
                            chosen_wall = cw
                            break

            span = abs(chosen_wall.x2 - chosen_wall.x1) if chosen_wall.orientation == "H" else abs(chosen_wall.y2 - chosen_wall.y1)
            eff_w = min(spec.width_ft, max(1.5, span - 0.8))

            s_start = chosen_wall.x1 if chosen_wall.orientation == "H" else chosen_wall.y1
            s_end = chosen_wall.x2 if chosen_wall.orientation == "H" else chosen_wall.y2
            margin = eff_w / 2.0 + 0.45
            lo = s_start + margin
            hi = s_end - margin
            if lo > hi:
                center_s = (s_start + s_end) / 2.0
            else:
                center_s = lo + (hi - lo) * max(0.05, min(0.95, spec.pos_ratio))

            # Avoid colliding with already placed openings on the same wall
            existing = used_per_wall.get(chosen_wall.id, [])
            for ex_s, ex_w in existing:
                if abs(center_s - ex_s) < (eff_w + ex_w) / 2.0 + 0.35:
                    # Shift to opposite side of wall segment
                    alt_s = lo + (hi - lo) * (0.82 if spec.pos_ratio < 0.5 else 0.18)
                    if lo <= alt_s <= hi:
                        center_s = alt_s

            used_per_wall.setdefault(chosen_wall.id, []).append((center_s, eff_w))

            ox = center_s if chosen_wall.orientation == "H" else chosen_wall.x1
            oy = chosen_wall.y1 if chosen_wall.orientation == "H" else center_s

            # Determine door swing direction
            swing_dir: str = "NONE"
            hinge_side: str = "none"
            if spec.kind == "door":
                target_id = spec.swing_into or spec.room_a
                if target_id in cell_map:
                    tc = cell_map[target_id]
                    if chosen_wall.orientation == "H":
                        swing_dir = "S" if (tc.cy1 + tc.cy2) / 2.0 > oy else "N"
                    else:
                        swing_dir = "E" if (tc.cx1 + tc.cx2) / 2.0 > ox else "W"
                    hinge_side = "start" if spec.pos_ratio <= 0.5 else "end"

            resolved.append(
                Opening(
                    id=f"OP{idx}",
                    mark=spec.mark,
                    kind=spec.kind,  # type: ignore[arg-type]
                    wall_id=chosen_wall.id,
                    x=round(ox, 4),
                    y=round(oy, 4),
                    width_ft=round(eff_w, 4),
                    height_ft=spec.height_ft,
                    sill_ft=spec.sill_ft,
                    lintel_ft=spec.lintel_ft,
                    orientation=chosen_wall.orientation,
                    swing_dir=swing_dir,  # type: ignore[arg-type]
                    hinge_side=hinge_side,  # type: ignore[arg-type]
                    room_a=spec.room_a,
                    room_b=spec.room_b,
                    description=spec.description or f"{spec.mark} Opening",
                )
            )

        return resolved

    def _build_dimension_chains(
        self,
        clear_boxes: Dict[str, Tuple[float, float, float, float]],
    ) -> List[DimensionChain]:
        """
        Build 4 exact outer dimension chains (top, bottom, left, right)
        using clear room spans + wall thicknesses along each perimeter side,
        guaranteed to sum exactly to outer_width / outer_length.
        """
        eps = 1e-3

        def make_horizontal_chain(side: str, is_top: bool) -> DimensionChain:
            boundary_cells = [
                c for c in self.cells
                if (abs(c.cy1 - 0.0) < eps if is_top else abs(c.cy2 - self.length) < eps)
            ]
            boundary_cells.sort(key=lambda c: c.cx1)
            segs: List[DimensionSegment] = []
            cursor = 0.0
            for c in boundary_cells:
                x1, _, x2, _ = clear_boxes[c.id]
                if x1 - cursor > 1e-3:
                    w_val = round(x1 - cursor, 4)
                    segs.append(
                        DimensionSegment(
                            label=format_ft_in(w_val),
                            start=round(cursor, 4),
                            end=round(x1, 4),
                            value_ft=w_val,
                        )
                    )
                r_val = round(x2 - x1, 4)
                segs.append(
                    DimensionSegment(
                        label=format_ft_in(r_val),
                        start=round(x1, 4),
                        end=round(x2, 4),
                        value_ft=r_val,
                    )
                )
                cursor = x2
            if self.width - cursor > 1e-3:
                w_val = round(self.width - cursor, 4)
                segs.append(
                    DimensionSegment(
                        label=format_ft_in(w_val),
                        start=round(cursor, 4),
                        end=round(self.width, 4),
                        value_ft=w_val,
                    )
                )
            return DimensionChain(
                side=side,  # type: ignore[arg-type]
                total_ft=round(self.width, 4),
                total_label=format_ft_in(self.width),
                segments=segs,
            )

        def make_vertical_chain(side: str, is_left: bool) -> DimensionChain:
            boundary_cells = [
                c for c in self.cells
                if (abs(c.cx1 - 0.0) < eps if is_left else abs(c.cx2 - self.width) < eps)
            ]
            boundary_cells.sort(key=lambda c: c.cy1)
            segs: List[DimensionSegment] = []
            cursor = 0.0
            for c in boundary_cells:
                _, y1, _, y2 = clear_boxes[c.id]
                if y1 - cursor > 1e-3:
                    w_val = round(y1 - cursor, 4)
                    segs.append(
                        DimensionSegment(
                            label=format_ft_in(w_val),
                            start=round(cursor, 4),
                            end=round(y1, 4),
                            value_ft=w_val,
                        )
                    )
                r_val = round(y2 - y1, 4)
                segs.append(
                    DimensionSegment(
                        label=format_ft_in(r_val),
                        start=round(y1, 4),
                        end=round(y2, 4),
                        value_ft=r_val,
                    )
                )
                cursor = y2
            if self.length - cursor > 1e-3:
                w_val = round(self.length - cursor, 4)
                segs.append(
                    DimensionSegment(
                        label=format_ft_in(w_val),
                        start=round(cursor, 4),
                        end=round(self.length, 4),
                        value_ft=w_val,
                    )
                )
            return DimensionChain(
                side=side,  # type: ignore[arg-type]
                total_ft=round(self.length, 4),
                total_label=format_ft_in(self.length),
                segments=segs,
            )

        return [
            make_horizontal_chain("top", True),
            make_horizontal_chain("bottom", False),
            make_vertical_chain("left", True),
            make_vertical_chain("right", False),
        ]

    def build(
        self,
        option_id: str,
        option_name: str,
        tagline: str,
        notes: Optional[List[str]] = None,
    ) -> Tuple[
        List[Room],
        List[WallSegment],
        List[Opening],
        List[Column],
        List[DimensionChain],
        float,
        float,
    ]:
        walls, clear_boxes = self._collect_boundaries()
        columns = self._compute_columns(walls)
        openings = self._resolve_openings(walls, clear_boxes)
        chains = self._build_dimension_chains(clear_boxes)

        rooms: List[Room] = []
        carpet_sqft = 0.0
        for c in self.cells:
            x1, y1, x2, y2 = clear_boxes[c.id]
            rw = round(x2 - x1, 4)
            rh = round(y2 - y1, 4)
            area = round(rw * rh, 2)
            if not c.is_open_to_sky:
                # Semi-open front verandah counts 50% toward effective carpet/usable area per Indian residential convention
                carpet_sqft += area * (0.5 if c.category == "verandah" else 1.0)
            rooms.append(
                Room(
                    id=c.id,
                    name=c.name,
                    category=c.category,
                    x=x1,
                    y=y1,
                    width=rw,
                    height=rh,
                    area_sqft=area,
                    label_dim=f"{format_ft_in(rw)} X {format_ft_in(rh)}",
                    is_open_to_sky=c.is_open_to_sky,
                )
            )

        builtup = round(self.width * self.length, 2)
        carpet_sqft = round(carpet_sqft, 2)
        return rooms, walls, openings, columns, chains, builtup, carpet_sqft


def _scale_band(weights: List[float], total: float, min_vals: Optional[List[float]] = None) -> List[float]:
    """Distribute `total` proportionally by `weights` while respecting optional minimums cleanly."""
    s = sum(weights)
    vals = [total * w / s for w in weights]
    if min_vals:
        min_sum = sum(min_vals)
        if min_sum >= total:
            # Scale minimums proportionally so no single slot gets starved
            vals = [total * mv / min_sum for mv in min_vals]
        else:
            # Iteratively clamp below-minimum slots and redistribute surplus among remaining slots
            locked = [False] * len(vals)
            for _ in range(len(vals)):
                changed = False
                for i, mv in enumerate(min_vals):
                    if not locked[i] and vals[i] < mv:
                        vals[i] = mv
                        locked[i] = True
                        changed = True
                if not changed:
                    break
                used = sum(v for v, lk in zip(vals, locked) if lk)
                rem_total = max(0.5, total - used)
                rem_weight = sum(w for w, lk in zip(weights, locked) if not lk)
                if rem_weight > 0:
                    for i in range(len(vals)):
                        if not locked[i]:
                            vals[i] = rem_total * weights[i] / rem_weight
    snapped = [snap_inch(v) for v in vals]
    diff = round(total - sum(snapped), 4)
    if snapped:
        snapped[-1] = round(snapped[-1] + diff, 4)
    return snapped


def _add_exterior_windows(
    builder: ArchitecturalLayoutBuilder,
    facing: FacingType,
    extra_w2: bool = False,
) -> None:
    """Attach standard W, W2, and V exterior openings to all rooms along perimeter."""
    for c in builder.cells:
        touches_outer = (
            abs(c.cx1) < 1e-3
            or abs(c.cy1) < 1e-3
            or abs(c.cx2 - builder.width) < 1e-3
            or abs(c.cy2 - builder.length) < 1e-3
        )
        if not touches_outer:
            continue
        if c.category in ("hall",):
            mark = "W2" if extra_w2 else "W"
            h_ft, sill = (5.0, 1.5) if mark == "W2" else (4.0, 3.0)
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark=mark,
                    kind="window",
                    width_ft=5.0,
                    height_ft=h_ft,
                    sill_ft=sill,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description=f"Living Room Window ({mark})",
                )
            )
        elif c.category in ("master_bedroom", "bedroom"):
            mark = "W2" if (extra_w2 or c.category == "master_bedroom") else "W"
            h_ft, sill = (5.0, 1.5) if mark == "W2" else (4.0, 3.0)
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark=mark,
                    kind="window",
                    width_ft=5.0,
                    height_ft=h_ft,
                    sill_ft=sill,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description=f"{c.name} Window ({mark})",
                )
            )
        elif c.category == "kitchen":
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark="W",
                    kind="window",
                    width_ft=4.0,
                    height_ft=4.0,
                    sill_ft=3.0,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description="Kitchen Window (W)",
                )
            )
        elif c.category == "dining":
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark="W2" if extra_w2 else "W",
                    kind="window",
                    width_ft=4.5,
                    height_ft=5.0 if extra_w2 else 4.0,
                    sill_ft=1.5 if extra_w2 else 3.0,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description="Dining Window",
                )
            )
        elif c.category == "bath":
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark="V",
                    kind="ventilator",
                    width_ft=2.0,
                    height_ft=2.5,
                    sill_ft=4.5,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description="Bath Ventilator (V)",
                )
            )
        elif c.category == "staircase":
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark="W2",
                    kind="window",
                    width_ft=4.0,
                    height_ft=5.0,
                    sill_ft=1.5,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description="Staircase Daylight Window (W2)",
                )
            )
        elif c.category == "utility":
            builder.add_opening(
                EdgeOpeningSpec(
                    room_a=c.id,
                    room_b="EXTERIOR",
                    mark="V",
                    kind="ventilator",
                    width_ft=2.5,
                    height_ft=2.5,
                    sill_ft=4.5,
                    lintel_ft=7.0,
                    pos_ratio=0.5,
                    description="Utility Louver / Vent (V)",
                )
            )


def _build_option_1_vastu(project: ProjectInput) -> WallPlanOption:
    """Option 1: Classic Vastu Balanced (30'0\" x 50'0\" at 1500 sq ft)."""
    seed = project.variation_seed
    ar = [1.64, 1.48, 1.35][seed % 3]
    w, l = compute_plot_dimensions(
        project.target_sqft, ar, project.custom_width_ft, project.custom_length_ft
    )
    bhk = project.bhk
    b = ArchitecturalLayoutBuilder(w, l, project.facing, bhk, project.target_sqft)

    # Vertical bands: Rear (Beds + Baths), Mid-Rear (Dining / Bed3), Mid-Front (Hall / Kitchen+Pooja+Utility), Front (Verandah + Stair)
    f_bias = [0.165, 0.175, 0.158][seed % 3]
    r_bias = [0.30, 0.315, 0.285][(seed // 2) % 3]
    front_h = min(9.25, max(7.75, snap_inch(l * f_bias)))  # clear ~7'0" - 8'0"
    rear_h = min(16.0, max(12.25, snap_inch(l * r_bias)))   # clear ~13'6" - 14'6"
    rem_h = l - front_h - rear_h
    mid1_h, mid2_h = _scale_band([0.46, 0.54] if seed % 2 == 0 else [0.49, 0.51], rem_h, [10.0, 12.0])

    y0 = 0.0
    y1 = rear_h
    y2 = rear_h + mid1_h
    y3 = rear_h + mid1_h + mid2_h
    y4 = l

    # Rear band
    if bhk == 1:
        x_mb, x_bath = _scale_band([0.74, 0.26], w, [13.0, 5.8])
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, y0, x_mb, y1)
        b.add_cell("att_bath", "Attached Bath", "bath", x_mb, y0, w, y0 + snap_inch(rear_h * 0.52))
        b.add_cell("comm_bath", "Common Bath", "bath", x_mb, y0 + snap_inch(rear_h * 0.52), w, y1)
        b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
    else:
        # Master Bed + Stacked Bath Shaft + Bed 2
        shaft_w = min(6.25, max(5.5, snap_inch(w * 0.18)))
        side_w = w - shaft_w
        mb_w, b2_w = _scale_band([0.52, 0.48], side_w, [11.5, 10.5])
        x_r1 = mb_w
        x_r2 = mb_w + shaft_w
        y_bath_split = snap_inch(rear_h * 0.52)

        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, y0, x_r1, y1)
        b.add_cell("att_bath", "Attached Bath", "bath", x_r1, y0, x_r2, y_bath_split)
        b.add_cell("comm_bath", "Common Bath", "bath", x_r1, y_bath_split, x_r2, y1)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", x_r2, y0, w, y1)

        b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))

    # Mid-rear & Mid-front bands
    hall_w, right_w = _scale_band([0.56, 0.44], w, [13.0, 10.5])
    if bhk >= 3:
        # Mid-rear: Bed 3 (left) + Dining (right)
        b3_w, din_w = _scale_band([0.41, 0.59], w, [10.8, 12.0])
        if bhk == 3:
            b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, y1, b3_w, y2)
            b.add_cell("dining", "Dining", "dining", b3_w, y1, w, y2)
        else:
            b3_w, din_w, b4_w = _scale_band([0.34, 0.34, 0.32], w, [10.0, 9.5, 9.5])
            b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, y1, b3_w, y2)
            b.add_cell("dining", "Dining", "dining", b3_w, y1, b3_w + din_w, y2)
            b.add_cell("bed_4", "Bedroom 4", "bedroom", b3_w + din_w, y1, w, y2)

        # Mid-front: Hall (left) + Pooja/Utility/Kitchen (right)
        b.add_cell("hall", "Hall / Living", "hall", 0, y2, hall_w, y3)
        pu_h, kit_h = _scale_band([0.33, 0.67], mid2_h, [4.25, 8.75])
        pooja_w, util_w = _scale_band([0.38, 0.62], right_w, [4.25, 5.0])
        b.add_cell("pooja", "Pooja", "pooja", hall_w, y2, hall_w + pooja_w, y2 + pu_h)
        b.add_cell("utility", "Utility", "utility", hall_w + pooja_w, y2, w, y2 + pu_h)
        b.add_cell("kitchen", "Kitchen", "kitchen", hall_w, y2 + pu_h, w, y3)
    else:
        # 1 BHK / 2 BHK: Mid-rear = Pooja (left) + wide Dining (center spanning MB & Bed2) + Utility (right)
        pooja_w = min(5.0, max(4.25, snap_inch(w * 0.15)))
        util_w = min(4.5, max(3.75, snap_inch(w * 0.14)))
        b.add_cell("pooja", "Pooja", "pooja", 0, y1, pooja_w, y2)
        b.add_cell("dining", "Dining", "dining", pooja_w, y1, w - util_w, y2)
        b.add_cell("utility", "Utility", "utility", w - util_w, y1, w, y2)
        # Mid-front: Hall (left) + Kitchen (right, directly below Utility)
        b.add_cell("hall", "Hall / Living", "hall", 0, y2, hall_w, y3)
        b.add_cell("kitchen", "Kitchen", "kitchen", hall_w, y2, w, y3)

    # Front band: Verandah + Staircase (swap left/right when (seed // 2) % 2 == 1)
    stair_w = min(13.0, max(9.5, snap_inch(w * (0.38 if seed % 2 == 0 else 0.34))))
    if (seed // 2) % 2 == 1:
        b.add_cell("staircase", "Staircase", "staircase", 0, y3, stair_w, y4)
        b.add_cell("verandah", "Verandah", "verandah", stair_w, y3, w, y4)
    else:
        b.add_cell("verandah", "Verandah", "verandah", 0, y3, w - stair_w, y4)
        b.add_cell("staircase", "Staircase", "staircase", w - stair_w, y3, w, y4)

    # Openings (Doors, Archways, Windows)
    b.add_opening(EdgeOpeningSpec("verandah", "EXTERIOR", "O", "archway", min(8.0, (w - stair_w) * 0.65), 7.5, 0, 7.5, 0.5, None, "Front Verandah Entry"))
    b.add_opening(EdgeOpeningSpec("verandah", "staircase", "O", "archway", 4.0, 7.5, 0, 7.5, 0.5, None, "Staircase Entry"))
    b.add_opening(EdgeOpeningSpec("hall", "verandah", "MD", "door", 3.5, 7.0, 0, 7.0, 0.55, "hall", "Main Entrance Door (MD)"))
    b.add_opening(EdgeOpeningSpec("hall", "dining", "O", "archway", 6.5, 7.5, 0, 7.5, 0.5, None, "Hall to Dining Archway (O)"))

    cell_ids = {c.id for c in b.cells}
    if "bed_3" in cell_ids:
        b.add_opening(EdgeOpeningSpec("bed_3", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.3, "bed_3", "Bedroom 3 Door"))
    if "bed_4" in cell_ids:
        b.add_opening(EdgeOpeningSpec("bed_4", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_4", "Bedroom 4 Door"))
    if "bed_2" in cell_ids:
        b.add_opening(EdgeOpeningSpec("bed_2", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.35, "bed_2", "Bedroom 2 Door"))
    b.add_opening(EdgeOpeningSpec("master_bed", "dining" if "dining" in cell_ids else "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.7, "master_bed", "Master Bedroom Door"))
    if "bed_3" in cell_ids and "master_bed" in cell_ids and bhk >= 3:
        # Ensure master_bed connects to dining even if bed_3 sits under master_bed
        # Check overlap between master_bed and dining; if none, connect master_bed -> bed_3? No, master_bed must connect to dining/passage!
        pass

    b.add_opening(EdgeOpeningSpec("comm_bath", "dining", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
    b.add_opening(EdgeOpeningSpec("kitchen", "hall", "D1", "door", 3.0, 7.0, 0, 7.0, 0.5, "kitchen", "Kitchen Door (D1)"))
    b.add_opening(EdgeOpeningSpec("utility", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "utility", "Utility Door"))
    b.add_opening(EdgeOpeningSpec("pooja", "dining", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Room Door"))

    # Guarantee master_bed and bed_2 connect to dining with >= 3.5 ft wall overlap
    if bhk >= 3:
        mb_c = next(c for c in b.cells if c.id == "master_bed")
        din_c = next(c for c in b.cells if c.id == "dining")
        if mb_c.cx2 - din_c.cx1 < 3.5:
            b3_c = next(c for c in b.cells if c.id == "bed_3")
            new_split = min(b3_c.cx2, max(9.5, mb_c.cx2 - 3.6))
            b3_c.cx2 = new_split
            din_c.cx1 = new_split
        if bhk >= 4:
            b2_c = next(c for c in b.cells if c.id == "bed_2")
            b4_c = next(c for c in b.cells if c.id == "bed_4")
            if din_c.cx2 - b2_c.cx1 < 3.5:
                new_r = min(w - 9.0, b2_c.cx1 + 3.6)
                din_c.cx2 = new_r
                b4_c.cx1 = new_r

    # Vastu horizontal mirror for North / West facing, plus variation_seed flip
    if (project.facing in ("North", "West")) ^ (seed % 2 == 1):
        b.mirror_horizontal()

    _add_exterior_windows(b, project.facing, extra_w2=False)

    notes = [
        f"Vastu Alignment ({project.facing} Facing): Pooja in NE/E zone, Kitchen in SE zone, Master Suite in SW zone.",
        "Structural 9\" Laterite perimeter walls with 6\" block dividers and 4\" wet-area partitions.",
    ]
    rooms, walls, openings, columns, chains, builtup, carpet = b.build(
        "vastu_balanced", "Classic Vastu Balanced", "Pooja NE • Kitchen SE • Master SW", notes
    )
    validation = validate_wall_plan(project.target_sqft, w, l, rooms, openings, chains, notes)
    return WallPlanOption(
        option_id="vastu_balanced",
        option_name="Classic Vastu Balanced",
        tagline="Pooja in NE/E, Kitchen in SE, Master Suite in SW with central Living & Dining.",
        outer_width=w,
        outer_length=l,
        builtup_sqft=builtup,
        carpet_sqft=carpet,
        carpet_ratio_pct=round(carpet / builtup * 100.0, 1),
        aspect_ratio=round(l / w, 2),
        facing=project.facing,
        bhk=bhk,
        rooms=rooms,
        walls=walls,
        openings=openings,
        columns=columns,
        dimension_chains=chains,
        validation=validation,
        svg="",
    )


def _build_option_2_open_modern(project: ProjectInput) -> WallPlanOption:
    """Option 2: Open-Concept Modern — Split-Bedroom layout with Left Feature Staircase & Central Great Room."""
    seed = project.variation_seed
    ar = [1.25, 1.32, 1.38][seed % 3]
    w, l = compute_plot_dimensions(
        project.target_sqft, ar, project.custom_width_ft, project.custom_length_ft
    )
    bhk = project.bhk
    b = ArchitecturalLayoutBuilder(w, l, project.facing, bhk, project.target_sqft)

    # 3 vertical columns: Left Wing (~30%), Center Great Room (~39%), Right Master Suite Wing (~31%)
    col_w = [0.29, 0.39, 0.32] if seed % 2 == 0 else [0.30, 0.37, 0.33]
    left_w, mid_w, right_w = _scale_band(col_w, w, [10.0, 11.8, 11.75])
    x1 = left_w
    x2 = left_w + mid_w

    front_h = min(8.5, max(7.5, snap_inch(l * 0.175)))
    rear_h = min(14.5, max(11.5, snap_inch(l * 0.30)))
    mid_h = l - front_h - rear_h

    y0, y1, y2, y3 = 0.0, rear_h, rear_h + mid_h, l

    # Center Great Room Spine (Open Kitchen Rear -> Open Dining -> Open Hall -> Front Verandah)
    kit_h = min(11.0, max(9.25, snap_inch(rear_h * 0.85)))
    util_w = min(4.25, max(3.6, snap_inch(mid_w * 0.28)))
    b.add_cell("kitchen", "Open Kitchen", "kitchen", x1, 0, x2 - util_w, kit_h)
    b.add_cell("utility", "Utility", "utility", x2 - util_w, 0, x2, kit_h)

    din_h, hall_h = _scale_band([0.42, 0.58], y2 - kit_h, [8.5, 12.0])
    y_hd = kit_h + din_h
    b.add_cell("dining", "Open Dining", "dining", x1, kit_h, x2, y_hd)
    b.add_cell("hall", "Open Hall / Living", "hall", x1, y_hd, x2, y2)
    b.add_cell("verandah", "Front Deck / Verandah", "verandah", x1, y2, w, y3)

    # Left Wing (Bed 2 / Study + Internal Feature Staircase + Bed 3 or Porch)
    if bhk == 1:
        b.add_cell("study", "Lounge / Study", "dining", 0, 0, x1, rear_h)
        b.add_cell("staircase", "Feature Stair", "staircase", 0, rear_h, x1, y2)
        b.add_cell("pooja", "Pooja / Foyer", "pooja", 0, y2, x1, y3)
        b.add_opening(EdgeOpeningSpec("study", "dining", "O", "archway", 5.0, 7.5, 0, 7.5, 0.5, None, "Lounge Archway"))
        b.add_opening(EdgeOpeningSpec("pooja", "verandah", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Door"))
    elif bhk == 2:
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, 0, x1, rear_h)
        b.add_cell("staircase", "Feature Stair", "staircase", 0, rear_h, x1, y2)
        b.add_cell("pooja", "Pooja / Sit-Out", "pooja", 0, y2, x1, y3)
        b.add_opening(EdgeOpeningSpec("bed_2", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.6, "bed_2", "Bedroom 2 Door"))
        b.add_opening(EdgeOpeningSpec("pooja", "verandah", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Door"))
    else:
        b2_h, st_h, b3_h = _scale_band([0.36, 0.28, 0.36], y2, [11.25, 8.25, 11.25])
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, 0, x1, b2_h)
        b.add_cell("staircase", "Feature Stair", "staircase", 0, b2_h, x1, b2_h + st_h)
        b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, b2_h + st_h, x1, y2)
        b.add_cell("pooja", "Pooja", "pooja", 0, y2, x1, y3)
        # Guarantee bed_2 overlaps dining (y=[kit_h, y_hd]) >= 3.2 ft OR connects to dining
        if b2_h - kit_h < 3.4:
            # Make kitchen slightly shallower so bed_2 shares >= 3.5 ft with open dining
            new_kit_h = max(8.5, b2_h - 3.6)
            kit_c = next(c for c in b.cells if c.id == "kitchen")
            util_c = next(c for c in b.cells if c.id == "utility")
            din_c = next(c for c in b.cells if c.id == "dining")
            kit_c.cy2 = new_kit_h
            util_c.cy2 = new_kit_h
            din_c.cy1 = new_kit_h
        b.add_opening(EdgeOpeningSpec("bed_2", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.7, "bed_2", "Bedroom 2 Door"))
        b.add_opening(EdgeOpeningSpec("bed_3", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.6, "bed_3", "Bedroom 3 Door"))
        b.add_opening(EdgeOpeningSpec("pooja", "verandah", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Door"))

    # Right Private Suite Wing: Master Bedroom (spans past kit_h so it connects to Dining!), Attached Bath, Common Bath (opens to Hall)
    mb_h = max(12.25, kit_h + 3.8)
    rem_r = y2 - mb_h
    if bhk >= 4:
        att_h, cb_h, b4_h = _scale_band([0.24, 0.24, 0.52], rem_r, [5.0, 5.0, 10.0])
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", x2, 0, w, mb_h)
        b.add_cell("att_bath", "Attached Bath", "bath", x2, mb_h, w, mb_h + att_h)
        b.add_cell("comm_bath", "Common Bath", "bath", x2, mb_h + att_h, w, mb_h + att_h + cb_h)
        b.add_cell("bed_4", "Bedroom 4", "bedroom", x2, mb_h + att_h + cb_h, w, y2)
        b.add_opening(EdgeOpeningSpec("bed_4", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_4", "Bedroom 4 Door"))
    else:
        att_h, cb_h = _scale_band([0.50, 0.50], rem_r, [5.5, 5.5])
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", x2, 0, w, mb_h)
        b.add_cell("att_bath", "Attached Bath", "bath", x2, mb_h, w, mb_h + att_h)
        b.add_cell("comm_bath", "Common Bath", "bath", x2, mb_h + att_h, w, y2)

    # Openings
    b.add_opening(EdgeOpeningSpec("verandah", "EXTERIOR", "O", "archway", min(9.0, (w - x1) * 0.65), 7.5, 0, 7.5, 0.5, None, "Front Verandah Entry"))
    b.add_opening(EdgeOpeningSpec("hall", "verandah", "MD", "door", 3.5, 7.0, 0, 7.0, 0.5, "hall", "Main Entrance Door (MD)"))
    b.add_opening(EdgeOpeningSpec("hall", "dining", "O", "archway", min(10.0, mid_w * 0.75), 8.0, 0, 8.0, 0.5, None, "Open Living-Dining Great Room (O)"))
    b.add_opening(EdgeOpeningSpec("kitchen", "dining", "O", "archway", min(7.0, (mid_w - util_w) * 0.72), 7.5, 0, 7.5, 0.5, None, "Open Island Kitchen Bar (O)"))
    b.add_opening(EdgeOpeningSpec("utility", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "utility", "Utility Door"))
    b.add_opening(EdgeOpeningSpec("staircase", "hall", "O", "archway", 4.0, 7.5, 0, 7.5, 0.5, None, "Feature Staircase Entry"))
    b.add_opening(EdgeOpeningSpec("master_bed", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.75, "master_bed", "Master Bedroom Door"))
    b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
    b.add_opening(EdgeOpeningSpec("comm_bath", "hall", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
    b.set_wall_type("hall", "dining", "partition_4")
    b.set_wall_type("kitchen", "dining", "partition_4")

    if (project.facing in ("North", "West")) ^ ((seed + 1) % 2 == 1):
        b.mirror_horizontal()

    _add_exterior_windows(b, project.facing, extra_w2=True)

    notes = [
        "Split-Bedroom Great Room: Central Open Living-Dining-Kitchen spine separating Master Suite (right) from Bedroom 2/3 (left).",
        "Internal Feature Staircase integrated into left wing; wide front verandah deck.",
    ]
    rooms, walls, openings, columns, chains, builtup, carpet = b.build(
        "open_modern", "Open-Concept Modern", "Central Great Room • Split Bedrooms • Side Stair", notes
    )
    validation = validate_wall_plan(project.target_sqft, w, l, rooms, openings, chains, notes)
    return WallPlanOption(
        option_id="open_modern",
        option_name="Open-Concept Modern",
        tagline="Central Great Room spine, split-bedroom wings & internal side feature staircase.",
        outer_width=w,
        outer_length=l,
        builtup_sqft=builtup,
        carpet_sqft=carpet,
        carpet_ratio_pct=round(carpet / builtup * 100.0, 1),
        aspect_ratio=round(l / w, 2),
        facing=project.facing,
        bhk=bhk,
        rooms=rooms,
        walls=walls,
        openings=openings,
        columns=columns,
        dimension_chains=chains,
        validation=validation,
        svg="",
    )


def _build_option_3_privacy_wing(project: ProjectInput) -> WallPlanOption:
    """Option 3: Privacy-First Wing — Bedrooms grouped on one quiet wing via internal corridor."""
    seed = project.variation_seed
    ar = [1.44, 1.30, 1.58][(seed + 2) % 3]
    w, l = compute_plot_dimensions(
        project.target_sqft, ar, project.custom_width_ft, project.custom_length_ft
    )
    bhk = project.bhk
    b = ArchitecturalLayoutBuilder(w, l, project.facing, bhk, project.target_sqft)

    # Vertical split: Left Wing (Private Bedrooms), Middle Spine (4'0" Corridor + Baths), Right Wing (Public Hall/Dining/Kitchen)
    w_split = [0.39, 0.14, 0.47] if seed % 2 == 0 else [0.37, 0.14, 0.49]
    wing_priv_w, corr_w, wing_pub_w = _scale_band(w_split, w, [12.0, 4.25, 13.5])
    xc1 = wing_priv_w
    xc2 = wing_priv_w + corr_w

    # Right Public Wing (from y=0 Rear to y=L Front):
    # Kitchen+Utility (Rear) -> Dining (Mid) -> Hall (Front-Mid) -> Verandah + Stair (Front)
    front_h = min(8.5, max(7.5, snap_inch(l * 0.165)))
    kit_h = min(11.5, max(9.5, snap_inch(l * 0.23)))
    rem_pub = l - front_h - kit_h
    din_h, hall_h = _scale_band([0.42, 0.58], rem_pub, [8.5, 13.0])

    yp1 = kit_h
    yp2 = kit_h + din_h
    yp3 = l - front_h

    util_w = min(4.5, max(3.75, snap_inch(wing_pub_w * 0.28)))
    b.add_cell("kitchen", "Kitchen", "kitchen", xc2, 0, w - util_w, yp1)
    b.add_cell("utility", "Utility", "utility", w - util_w, 0, w, yp1)
    b.add_cell("dining", "Dining", "dining", xc2, yp1, w, yp2)
    b.add_cell("hall", "Hall / Living", "hall", xc2, yp2, w, yp3)
    b.add_cell("verandah", "Verandah", "verandah", xc2, yp3, w, l)

    # Center Spine (Corridor + Common Bath + Pooja)
    bath_top_h = min(7.5, max(6.25, snap_inch(l * 0.16)))
    pooja_h = min(5.0, max(4.25, snap_inch(l * 0.10)))
    b.add_cell("comm_bath", "Common Bath", "bath", xc1, 0, xc2, bath_top_h)
    b.add_cell("corridor", "Privacy Corridor", "corridor", xc1, bath_top_h, xc2, yp3 - pooja_h)
    b.add_cell("pooja", "Pooja", "pooja", xc1, yp3 - pooja_h, xc2, yp3)
    b.add_cell("staircase", "Staircase", "staircase", 0, yp3, xc2, l)

    # Left Private Wing (from y=0 Rear to y=yp3)
    priv_h = yp3
    if bhk == 1:
        mb_h, att_h, lounge_h = _scale_band([0.48, 0.20, 0.32], priv_h, [13.0, 6.0, 9.0])
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, xc1, mb_h)
        b.add_cell("att_bath", "Attached Bath", "bath", 0, mb_h, xc1, mb_h + att_h)
        b.add_cell("study", "Private Study", "bedroom", 0, mb_h + att_h, xc1, yp3)
        b.add_opening(EdgeOpeningSpec("study", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "study", "Study Door"))
    elif bhk == 2:
        mb_h, att_h, b2_h = _scale_band([0.42, 0.20, 0.38], priv_h, [12.5, 6.0, 11.5])
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, xc1, mb_h)
        b.add_cell("att_bath", "Attached Bath", "bath", 0, mb_h, xc1, mb_h + att_h)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, mb_h + att_h, xc1, yp3)
        b.add_opening(EdgeOpeningSpec("bed_2", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_2", "Bedroom 2 Door"))
    elif bhk == 3:
        mb_h, att_h, b2_h, b3_h = _scale_band([0.33, 0.14, 0.265, 0.265], priv_h, [12.0, 5.25, 10.25, 10.25])
        y_m1 = mb_h
        y_m2 = y_m1 + att_h
        y_m3 = y_m2 + b2_h
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, xc1, y_m1)
        b.add_cell("att_bath", "Attached Bath", "bath", 0, y_m1, xc1, y_m2)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, y_m2, xc1, y_m3)
        b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, y_m3, xc1, yp3)
        b.add_opening(EdgeOpeningSpec("bed_2", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_2", "Bedroom 2 Door"))
        b.add_opening(EdgeOpeningSpec("bed_3", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.35, "bed_3", "Bedroom 3 Door"))
    else:
        mb_h, att_h, b2_h, b3_h, b4_h = _scale_band([0.26, 0.14, 0.20, 0.20, 0.20], priv_h, [9.5, 4.8, 7.5, 7.5, 7.5])
        y_m1 = mb_h
        y_m2 = y_m1 + att_h
        y_m3 = y_m2 + b2_h
        y_m4 = y_m3 + b3_h
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, xc1, y_m1)
        b.add_cell("att_bath", "Attached Bath", "bath", 0, y_m1, xc1, y_m2)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, y_m2, xc1, y_m3)
        b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, y_m3, xc1, y_m4)
        b.add_cell("bed_4", "Bedroom 4", "bedroom", 0, y_m4, xc1, yp3)
        b.add_opening(EdgeOpeningSpec("bed_2", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_2", "Bedroom 2 Door"))
        b.add_opening(EdgeOpeningSpec("bed_3", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_3", "Bedroom 3 Door"))
        b.add_opening(EdgeOpeningSpec("bed_4", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.3, "bed_4", "Bedroom 4 Door"))

    # Openings
    b.add_opening(EdgeOpeningSpec("verandah", "EXTERIOR", "O", "archway", min(8.0, wing_pub_w * 0.6), 7.5, 0, 7.5, 0.5, None, "Front Verandah Entry"))
    b.add_opening(EdgeOpeningSpec("verandah", "staircase", "O", "archway", 4.0, 7.5, 0, 7.5, 0.5, None, "Staircase Archway"))
    b.add_opening(EdgeOpeningSpec("hall", "verandah", "MD", "door", 3.5, 7.0, 0, 7.0, 0.5, "hall", "Main Entrance Door (MD)"))
    b.add_opening(EdgeOpeningSpec("hall", "dining", "O", "archway", 6.5, 7.5, 0, 7.5, 0.5, None, "Living-Dining Archway (O)"))
    b.add_opening(EdgeOpeningSpec("kitchen", "dining", "D1", "door", 3.0, 7.0, 0, 7.0, 0.5, "kitchen", "Kitchen Door (D1)"))
    b.add_opening(EdgeOpeningSpec("utility", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "utility", "Utility Door"))
    b.add_opening(EdgeOpeningSpec("corridor", "hall", "O", "archway", 3.5, 7.5, 0, 7.5, 0.5, None, "Privacy Corridor Archway (O)"))
    b.add_opening(EdgeOpeningSpec("pooja", "hall", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Door"))
    b.add_opening(EdgeOpeningSpec("comm_bath", "corridor", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
    b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
    b.add_opening(EdgeOpeningSpec("master_bed", "corridor", "D", "door", 3.0, 7.0, 0, 7.0, 0.75, "master_bed", "Master Bedroom Door"))

    # Guarantee master_bed touches corridor! Notice comm_bath occupies y=[0, bath_top_h], while master_bed occupies y=[0, mb_h] (mb_h ~ 12-16 > bath_top_h ~ 6.5). So master_bed ALWAYS shares [bath_top_h, mb_h] (~6+ ft) with corridor!

    if (project.facing in ("North", "West")) ^ ((seed + 1) % 2 == 1):
        b.mirror_horizontal()

    _add_exterior_windows(b, project.facing, extra_w2=False)

    notes = [
        "Privacy-First Zoning: Acoustic separation between Public Wing (Hall/Dining/Kitchen) and Bedroom Wing via 4'0\" Corridor.",
        "Zero direct sightlines from Living Room into bedroom interiors.",
    ]
    rooms, walls, openings, columns, chains, builtup, carpet = b.build(
        "privacy_wing", "Privacy-First Wing", "Separated Bedroom Wing • Internal Corridor", notes
    )
    validation = validate_wall_plan(project.target_sqft, w, l, rooms, openings, chains, notes)
    return WallPlanOption(
        option_id="privacy_wing",
        option_name="Privacy-First Wing",
        tagline="Bedrooms grouped along a quiet private corridor separated from Hall & Kitchen.",
        outer_width=w,
        outer_length=l,
        builtup_sqft=builtup,
        carpet_sqft=carpet,
        carpet_ratio_pct=round(carpet / builtup * 100.0, 1),
        aspect_ratio=round(l / w, 2),
        facing=project.facing,
        bhk=bhk,
        rooms=rooms,
        walls=walls,
        openings=openings,
        columns=columns,
        dimension_chains=chains,
        validation=validation,
        svg="",
    )


def _build_option_4_courtyard(project: ProjectInput) -> WallPlanOption:
    """Option 4: Courtyard / Cross-Ventilation — True Central O.T.S. Atrium surrounded by rooms + extra W2 openings."""
    seed = project.variation_seed
    ar = [1.26, 1.38, 1.50][seed % 3]
    w, l = compute_plot_dimensions(
        project.target_sqft, ar, project.custom_width_ft, project.custom_length_ft
    )
    bhk = project.bhk
    b = ArchitecturalLayoutBuilder(w, l, project.facing, bhk, project.target_sqft)

    # 3 Columns: Left Wing (~33%), Central Atrium + Gallery Spine (~33%), Right Wing (~34%)
    cw_wts = [0.34, 0.32, 0.34] if seed % 2 == 0 else [0.32, 0.35, 0.33]
    left_w, mid_w, right_w = _scale_band(cw_wts, w, [11.75, 9.0, 10.5])
    x1 = left_w
    x2 = left_w + mid_w

    front_h = min(8.5, max(7.5, snap_inch(l * 0.175)))
    rear_h = min(14.0, max(11.75, snap_inch(l * ([0.30, 0.315, 0.29][seed % 3]))))
    rem_h = l - front_h - rear_h
    ots_h, hall_h = _scale_band([0.46, 0.54] if (seed // 2) % 2 == 0 else [0.49, 0.51], rem_h, [8.5, 11.5])
    y1 = rear_h
    y2 = rear_h + ots_h
    y3 = rear_h + ots_h + hall_h
    y4 = l

    # Rear Band (y=[0, y1]): Master Bed (left) | Dining (center overlooking Courtyard) | Bed 2 (right)
    if bhk == 1:
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, x1, y1)
        b.add_cell("dining", "Atrium Dining", "dining", x1, 0, x2, y1)
        b.add_cell("study", "Garden Lounge", "bedroom", x2, 0, w, y1)
        b.add_opening(EdgeOpeningSpec("study", "dining", "O", "archway", 4.5, 7.5, 0, 7.5, 0.5, None, "Garden Lounge Archway"))
    else:
        b.add_cell("master_bed", "Master Bedroom", "master_bedroom", 0, 0, x1, y1)
        b.add_cell("dining", "Atrium Dining", "dining", x1, 0, x2, y1)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", x2, 0, w, y1)
        b.add_opening(EdgeOpeningSpec("bed_2", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.6, "bed_2", "Bedroom 2 Door"))
    b.add_opening(EdgeOpeningSpec("master_bed", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.6, "master_bed", "Master Bedroom Door"))

    # Middle Atrium Ring (y=[y1, y2]):
    # Left = Attached Bath + Common Bath | Center = Atrium Gallery (3'9") + Central O.T.S. Courtyard | Right = Kitchen + Wash/Utility
    yb = snap_inch(y1 + ots_h * 0.50)
    b.add_cell("att_bath", "Attached Bath", "bath", 0, y1, x1, yb)
    b.add_cell("comm_bath", "Common Bath", "bath", 0, yb, x1, y2)

    gal_w = min(4.25, max(3.5, snap_inch(mid_w * 0.36)))
    b.add_cell("corridor", "Atrium Gallery", "corridor", x1, y1, x1 + gal_w, y2)
    b.add_cell("courtyard", "O.T.S. Courtyard", "courtyard", x1 + gal_w, y1, x2, y2, is_open_to_sky=True)

    util_w = min(4.25, max(3.6, snap_inch(right_w * 0.34)))
    b.add_cell("kitchen", "Kitchen", "kitchen", x2, y1, w - util_w, y2)
    b.add_cell("utility", "Wash / Utility", "utility", w - util_w, y1, w, y2)

    # Front-Mid Band (y=[y2, y3]):
    # Left = Bed 3 (if >=3 BHK) or Pooja+Study | Center+Right = Hall / Living (looking into Courtyard & Kitchen)
    if bhk >= 3:
        b.add_cell("bed_3", "Bedroom 3", "bedroom", 0, y2, x1, y3)
        b.add_opening(EdgeOpeningSpec("bed_3", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_3", "Bedroom 3 Door"))
        if bhk >= 4:
            hall_w_r = min(w - x1 - 8.5, max(12.5, mid_w + 3.8))
            b.add_cell("hall", "Hall / Living", "hall", x1, y2, x1 + hall_w_r, y3)
            b.add_cell("bed_4", "Bedroom 4", "bedroom", x1 + hall_w_r, y2, w, y3)
            b.add_opening(EdgeOpeningSpec("bed_4", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_4", "Bedroom 4 Door"))
        else:
            b.add_cell("hall", "Hall / Living", "hall", x1, y2, w, y3)
    else:
        pooja_h = min(5.0, max(4.25, snap_inch(hall_h * 0.44)))
        b.add_cell("pooja", "Pooja", "pooja", 0, y2, x1, y2 + pooja_h)
        b.add_cell("store", "Sit-Out / Study", "store", 0, y2 + pooja_h, x1, y3)
        b.add_cell("hall", "Hall / Living", "hall", x1, y2, w, y3)
        b.add_opening(EdgeOpeningSpec("pooja", "hall", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Pooja Door"))
        b.add_opening(EdgeOpeningSpec("store", "hall", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "store", "Study Door"))

    # Front Band (y=[y3, y4]): Staircase on Front-Left, Verandah spanning Center-Right
    b.add_cell("staircase", "Staircase", "staircase", 0, y3, x1, y4)
    b.add_cell("verandah", "Verandah", "verandah", x1, y3, w, y4)

    # Openings
    b.add_opening(EdgeOpeningSpec("verandah", "EXTERIOR", "O", "archway", min(9.0, (w - x1) * 0.65), 7.5, 0, 7.5, 0.5, None, "Front Verandah Entry"))
    b.add_opening(EdgeOpeningSpec("verandah", "staircase", "O", "archway", 4.0, 7.5, 0, 7.5, 0.5, None, "Staircase Archway"))
    b.add_opening(EdgeOpeningSpec("hall", "verandah", "MD", "door", 3.5, 7.0, 0, 7.0, 0.5, "hall", "Main Entrance Door (MD)"))
    b.add_opening(EdgeOpeningSpec("corridor", "hall", "O", "archway", 3.5, 7.5, 0, 7.5, 0.5, None, "Atrium Gallery Archway (O)"))
    b.add_opening(EdgeOpeningSpec("corridor", "dining", "O", "archway", 3.5, 7.5, 0, 7.5, 0.5, None, "Atrium Dining Archway (O)"))
    b.add_opening(EdgeOpeningSpec("courtyard", "hall", "O", "archway", min(6.0, (mid_w - gal_w) * 0.72), 7.5, 0, 7.5, 0.5, None, "Courtyard Living Archway (O)"))
    b.add_opening(EdgeOpeningSpec("courtyard", "dining", "W2", "window", min(5.0, (mid_w - gal_w) * 0.70), 5.0, 1.5, 7.0, 0.5, None, "Dining-Courtyard View (W2)"))
    b.add_opening(EdgeOpeningSpec("courtyard", "kitchen", "W2", "window", 4.0, 5.0, 1.5, 7.0, 0.5, None, "Kitchen-Courtyard Cross Vent (W2)"))
    b.add_opening(EdgeOpeningSpec("kitchen", "hall", "D1", "door", 3.0, 7.0, 0, 7.0, 0.5, "kitchen", "Kitchen Door (D1)"))
    b.add_opening(EdgeOpeningSpec("utility", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "utility", "Utility Door"))
    b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
    b.add_opening(EdgeOpeningSpec("comm_bath", "corridor", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
    b.set_wall_type("corridor", "courtyard", "partition_4")

    if (project.facing in ("North", "West")) ^ ((seed + 1) % 2 == 1):
        b.mirror_horizontal()

    _add_exterior_windows(b, project.facing, extra_w2=True)

    notes = [
        "True Central Atrium Courtyard (O.T.S.) in the core of the residence with covered Atrium Gallery & 4-sided daylighting.",
        "Upgraded W2 (5'0\"×5'0\") cross-ventilation windows on exterior and central courtyard walls.",
    ]
    rooms, walls, openings, columns, chains, builtup, carpet = b.build(
        "courtyard_vent", "Central Courtyard Villa", "Central O.T.S. Atrium • 4-Sided Cross-Ventilation", notes
    )
    validation = validate_wall_plan(project.target_sqft, w, l, rooms, openings, chains, notes)
    return WallPlanOption(
        option_id="courtyard_vent",
        option_name="Central Courtyard Villa",
        tagline="True central O.T.S. atrium courtyard surrounded by rooms & W2 cross-ventilation.",
        outer_width=w,
        outer_length=l,
        builtup_sqft=builtup,
        carpet_sqft=carpet,
        carpet_ratio_pct=round(carpet / builtup * 100.0, 1),
        aspect_ratio=round(l / w, 2),
        facing=project.facing,
        bhk=bhk,
        rooms=rooms,
        walls=walls,
        openings=openings,
        columns=columns,
        dimension_chains=chains,
        validation=validation,
        svg="",
    )


def _build_option_5_compact_luxury(project: ProjectInput) -> WallPlanOption:
    """Option 5: Grand Foyer & Luxury Suite — Full-width Front Verandah + Foyer, Mid-Core Internal Staircase, Rear Master Suite w/ Dressing."""
    seed = project.variation_seed
    ar = [1.52, 1.36, 1.62][(seed + 1) % 3]
    w, l = compute_plot_dimensions(
        project.target_sqft, ar, project.custom_width_ft, project.custom_length_ft
    )
    bhk = project.bhk
    b = ArchitecturalLayoutBuilder(w, l, project.facing, bhk, project.target_sqft)

    front_h = min(8.5, max(7.5, snap_inch(l * ([0.155, 0.168, 0.15][seed % 3]))))
    rear_h = min(15.5, max(12.25, snap_inch(l * ([0.305, 0.32, 0.295][seed % 3]))))
    rem_h = l - front_h - rear_h
    mid1_h, mid2_h = _scale_band([0.46, 0.54] if seed % 2 == 0 else [0.49, 0.51], rem_h, [10.0, 11.5])

    y0, y1, y2, y3, y4 = 0.0, rear_h, rear_h + mid1_h, rear_h + mid1_h + mid2_h, l

    # Front Band (y=[y3, y4]): Full Front Verandah (left-center) + Pooja / Formal Foyer (right) — NO front staircase!
    foyer_w = min(11.0, max(7.5, snap_inch(w * 0.30)))
    b.add_cell("verandah", "Grand Verandah", "verandah", 0, y3, w - foyer_w, y4)
    b.add_cell("pooja", "Foyer / Pooja", "pooja", w - foyer_w, y3, w, y4)

    # Mid-Front Band (y=[y2, y3]): Hall / Living (left) + Internal Central Staircase Hall (right)
    stair_w = min(11.5, max(8.5, snap_inch(w * 0.31)))
    b.add_cell("hall", "Hall / Living", "hall", 0, y2, w - stair_w, y3)
    b.add_cell("staircase", "Central Stair Hall", "staircase", w - stair_w, y2, w, y3)

    # Mid-Rear Band (y=[y1, y2]):
    # Left = Kitchen + Store Room + Utility (Service block on opposite side from Option 1!)
    # Right = Dining (or Dining + Bed 3/4)
    kit_block_w = min(13.5, max(9.5, snap_inch(w * 0.36)))
    if mid1_h >= 11.75:
        st_h, kit_h = _scale_band([0.36, 0.64], mid1_h, [4.0, 7.75])
        store_w, util_w = _scale_band([0.48, 0.52], kit_block_w, [4.2, 4.2])
        b.add_cell("store", "Store Room", "store", 0, y1, store_w, y1 + st_h)
        b.add_cell("utility", "Utility", "utility", store_w, y1, kit_block_w, y1 + st_h)
        b.add_cell("kitchen", "Kitchen", "kitchen", 0, y1 + st_h, kit_block_w, y2)
        b.add_opening(EdgeOpeningSpec("store", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "store", "Store Room Door"))
    else:
        # Compact plot: place Utility/Store vertically beside Kitchen so depth stays >= 3'6"
        util_w = min(4.25, max(3.6, snap_inch(kit_block_w * 0.34)))
        b.add_cell("utility", "Store / Utility", "utility", 0, y1, util_w, y2)
        b.add_cell("kitchen", "Kitchen", "kitchen", util_w, y1, kit_block_w, y2)

    if bhk <= 2:
        b.add_cell("dining", "Grand Dining", "dining", kit_block_w, y1, w, y2)
    elif bhk == 3:
        din_w, b3_w = _scale_band([0.48, 0.52], w - kit_block_w, [10.0, 10.5])
        b.add_cell("dining", "Dining", "dining", kit_block_w, y1, kit_block_w + din_w, y2)
        b.add_cell("bed_3", "Bedroom 3", "bedroom", kit_block_w + din_w, y1, w, y2)
        b.add_opening(EdgeOpeningSpec("bed_3", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_3", "Bedroom 3 Door"))
    else:
        din_w, b3_w = _scale_band([0.48, 0.52], w - kit_block_w, [9.5, 9.8])
        b.add_cell("dining", "Dining", "dining", kit_block_w, y1, kit_block_w + din_w, y2)
        b.add_cell("bed_3", "Bedroom 3", "bedroom", kit_block_w + din_w, y1, w, y2)
        b.add_opening(EdgeOpeningSpec("bed_3", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_3", "Bedroom 3 Door"))

    # Rear Band (y=[0, y1]): Bed 2 (left) + Baths + Walk-in Dressing + Luxury Master Suite (right!)
    if bhk == 1:
        bath_w = min(6.25, max(5.5, snap_inch(w * 0.22)))
        b.add_cell("comm_bath", "Common Bath", "bath", 0, 0, bath_w, snap_inch(rear_h * 0.50))
        b.add_cell("att_bath", "Attached Spa Bath", "bath", 0, snap_inch(rear_h * 0.50), bath_w, y1)
        b.add_cell("master_bed", "Luxury Master Suite", "master_bedroom", bath_w, 0, w, y1)
        b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
        b.add_opening(EdgeOpeningSpec("comm_bath", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
        # Wait: ensure comm_bath opens into dining by placing baths on right of kit_block_w!
        b.cells = [c for c in b.cells if c.id not in ("comm_bath", "att_bath", "master_bed")]
        b.add_cell("master_bed", "Luxury Master Suite", "master_bedroom", 0, 0, w - bath_w, y1)
        b.add_cell("att_bath", "Attached Spa Bath", "bath", w - bath_w, 0, w, snap_inch(rear_h * 0.50))
        b.add_cell("comm_bath", "Common Bath", "bath", w - bath_w, snap_inch(rear_h * 0.50), w, y1)
        b.opening_specs = [s for s in b.opening_specs if s.room_a not in ("att_bath", "comm_bath")]
        b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))
        b.add_opening(EdgeOpeningSpec("comm_bath", "dining", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
    else:
        shaft_w = min(6.25, max(5.5, snap_inch(w * 0.18)))
        b2_w, mb_w = _scale_band([0.44, 0.56], w - shaft_w, [10.5, 12.5])
        x1 = b2_w
        x2 = b2_w + shaft_w
        yb = snap_inch(rear_h * 0.52)
        b.add_cell("bed_2", "Bedroom 2", "bedroom", 0, 0, x1, y1)
        b.add_cell("comm_bath", "Common Bath", "bath", x1, 0, x2, yb)
        b.add_cell("att_bath", "Attached Spa Bath", "bath", x1, yb, x2, y1)
        b.add_cell("master_bed", "Luxury Master Suite", "master_bedroom", x2, 0, w, y1)
        b.add_opening(EdgeOpeningSpec("att_bath", "master_bed", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "att_bath", "Attached Bath Door"))

        # Ensure Dining overlaps both Bed 2 & Master Suite >= 3.5 ft!
        din_c = next(c for c in b.cells if c.id == "dining")
        if b2_w - din_c.cx1 < 3.6:
            new_k = max(6.8, b2_w - 3.6)
            kit_c = next(cc for cc in b.cells if cc.id == "kitchen")
            kit_c.cx2 = new_k
            store_c = next((cc for cc in b.cells if cc.id == "store"), None)
            util_c = next((cc for cc in b.cells if cc.id == "utility"), None)
            if store_c and util_c:
                store_c.cx2 = min(store_c.cx2, round(new_k * 0.48, 3))
                util_c.cx1 = store_c.cx2
                util_c.cx2 = new_k
            din_c.cx1 = new_k
        if bhk >= 3:
            b3_c = next(c for c in b.cells if c.id == "bed_3")
            if din_c.cx2 - x2 < 3.6:
                new_din_end = min(w - 9.0, x2 + 3.6)
                din_c.cx2 = new_din_end
                b3_c.cx1 = new_din_end
        if bhk >= 4:
            # Split Staircase/Hall slightly or replace Foyer with Bed 4 if 4BHK
            b.cells = [c for c in b.cells if c.id != "hall"]
            b4_w = min(10.8, max(9.5, snap_inch((w - stair_w) * 0.44)))
            b.add_cell("bed_4", "Bedroom 4", "bedroom", 0, y2, b4_w, y3)
            b.add_cell("hall", "Hall / Living", "hall", b4_w, y2, w - stair_w, y3)
            b.add_opening(EdgeOpeningSpec("bed_4", "hall", "D", "door", 3.0, 7.0, 0, 7.0, 0.5, "bed_4", "Bedroom 4 Door"))

    # Openings
    b.add_opening(EdgeOpeningSpec("verandah", "EXTERIOR", "O", "archway", min(9.0, (w - foyer_w) * 0.65), 7.5, 0, 7.5, 0.5, None, "Grand Verandah Entry"))
    b.add_opening(EdgeOpeningSpec("hall", "verandah", "MD", "door", 3.5, 7.0, 0, 7.0, 0.65, "hall", "Main Entrance Door (MD)"))
    b.add_opening(EdgeOpeningSpec("pooja", "staircase", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "pooja", "Foyer / Pooja Door"))
    b.add_opening(EdgeOpeningSpec("staircase", "hall", "O", "archway", 5.0, 7.5, 0, 7.5, 0.5, None, "Central Stair Hall Archway (O)"))
    b.add_opening(EdgeOpeningSpec("hall", "dining", "O", "archway", 6.5, 7.5, 0, 7.5, 0.5, None, "Hall-Dining Archway (O)"))
    b.add_opening(EdgeOpeningSpec("kitchen", "dining" if bhk >= 4 else "hall", "D1", "door", 3.0, 7.0, 0, 7.0, 0.5, "kitchen", "Kitchen Door (D1)"))
    b.add_opening(EdgeOpeningSpec("utility", "kitchen", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "utility", "Utility Door"))
    b.add_opening(EdgeOpeningSpec("master_bed", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.35, "master_bed", "Master Suite Door"))
    if any(c.id == "bed_2" for c in b.cells):
        b.add_opening(EdgeOpeningSpec("bed_2", "dining", "D", "door", 3.0, 7.0, 0, 7.0, 0.75, "bed_2", "Bedroom 2 Door"))
        b.add_opening(EdgeOpeningSpec("comm_bath", "att_bath" if False else "dining", "d", "door", 2.5, 7.0, 0, 7.0, 0.5, "comm_bath", "Common Bath Door"))
        # Wait: comm_bath is y=[0, yb] and att_bath is y=[yb, y1], so att_bath touches dining directly while comm_bath sits at rear y=[0, yb]!
        # Swap comm_bath and att_bath vertically so comm_bath is on [yb, y1] touching dining, and att_bath is on [0, yb] touching master_bed!
        cb_c = next(c for c in b.cells if c.id == "comm_bath")
        ab_c = next(c for c in b.cells if c.id == "att_bath")
        cb_c.cy1, cb_c.cy2, ab_c.cy1, ab_c.cy2 = ab_c.cy1, ab_c.cy2, cb_c.cy1, cb_c.cy2

    if (project.facing in ("North", "West")) ^ ((seed + 1) % 2 == 1):
        b.mirror_horizontal()

    _add_exterior_windows(b, project.facing, extra_w2=False)

    notes = [
        "Grand Front Verandah + Foyer facade; Staircase relocated to internal Mid-Core beside Living & Dining.",
        "Dedicated enclosed Store Room off Kitchen + oversized Luxury Master Suite on opposite rear wing.",
    ]
    rooms, walls, openings, columns, chains, builtup, carpet = b.build(
        "compact_luxury", "Grand Foyer & Luxury Suite", "Full-Width Frontage • Mid-Core Stair • Store", notes
    )
    validation = validate_wall_plan(project.target_sqft, w, l, rooms, openings, chains, notes)
    return WallPlanOption(
        option_id="compact_luxury",
        option_name="Grand Foyer & Luxury Suite",
        tagline="Full-width Verandah & Foyer, internal mid-core staircase, Store Room & Luxury Suite.",
        outer_width=w,
        outer_length=l,
        builtup_sqft=builtup,
        carpet_sqft=carpet,
        carpet_ratio_pct=round(carpet / builtup * 100.0, 1),
        aspect_ratio=round(l / w, 2),
        facing=project.facing,
        bhk=bhk,
        rooms=rooms,
        walls=walls,
        openings=openings,
        columns=columns,
        dimension_chains=chains,
        validation=validation,
        svg="",
    )


def generate_wall_options(project: ProjectInput) -> List[WallPlanOption]:
    """Generate all 5 distinct Wall Working Drawing options for the user's input."""
    return [
        _build_option_1_vastu(project),
        _build_option_2_open_modern(project),
        _build_option_3_privacy_wing(project),
        _build_option_4_courtyard(project),
        _build_option_5_compact_luxury(project),
    ]
