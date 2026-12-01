from __future__ import annotations

import datetime
import math
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from .models import (
    DimensionChain,
    FacingType,
    Opening,
    ProjectInput,
    WallPlanOption,
)


SHEET_W = 1600
SHEET_H = 1050
DRAW_X1 = 105.0
DRAW_Y1 = 95.0
DRAW_X2 = 1065.0
DRAW_Y2 = 955.0
SIDEBAR_X = 1130.0
SIDEBAR_W = 445.0


class CADTransform:
    """Maps plan coordinates in feet [0..outer_w, 0..outer_l] into the CAD viewport."""

    def __init__(self, outer_w: float, outer_l: float) -> None:
        avail_w = DRAW_X2 - DRAW_X1
        avail_h = DRAW_Y2 - DRAW_Y1
        self.scale = min(avail_w / max(outer_w, 1.0), avail_h / max(outer_l, 1.0))
        plan_px_w = outer_w * self.scale
        plan_px_h = outer_l * self.scale
        self.ox = DRAW_X1 + (avail_w - plan_px_w) / 2.0
        self.oy = DRAW_Y1 + (avail_h - plan_px_h) / 2.0
        self.outer_w = outer_w
        self.outer_l = outer_l

    def px(self, x_ft: float) -> float:
        return round(self.ox + x_ft * self.scale, 2)

    def py(self, y_ft: float) -> float:
        return round(self.oy + y_ft * self.scale, 2)

    def ps(self, d_ft: float) -> float:
        return round(d_ft * self.scale, 2)


def svg_header(title: str) -> List[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SHEET_W}" height="{SHEET_H}" viewBox="0 0 {SHEET_W} {SHEET_H}">',
        f"<title>{escape(title)}</title>",
        f'<rect x="0" y="0" width="{SHEET_W}" height="{SHEET_H}" fill="#FFFFFF"/>',
        # Outer double architectural border
        f'<rect x="14" y="14" width="{SHEET_W - 28}" height="{SHEET_H - 28}" fill="none" stroke="#0F172A" stroke-width="2.5"/>',
        f'<rect x="20" y="20" width="{SHEET_W - 40}" height="{SHEET_H - 40}" fill="none" stroke="#475569" stroke-width="0.9"/>',
        # Subtle engineering dot/line grid in drawing bay
        f'<rect x="28" y="28" width="{SIDEBAR_X - 42}" height="{SHEET_H - 56}" fill="#FAFCFF" stroke="#CBD5E1" stroke-width="1"/>',
    ]


def draw_walls_and_columns(
    parts: List[str],
    tr: CADTransform,
    wall_plan: WallPlanOption,
    muted: bool = False,
) -> None:
    """Render walls (deep slate-teal 9\", terracotta 6\", stone grey 4\") and structural columns, or muted grey for electrical sheet."""
    color_map = {
        "outer_9": "#CBD5E1" if muted else "#0F4C5C",
        "internal_6": "#CBD5E1" if muted else "#B45309",
        "partition_4": "#E2E8F0" if muted else "#64748B",
    }
    stroke_map = {
        "outer_9": "#94A3B8" if muted else "#092C36",
        "internal_6": "#94A3B8" if muted else "#78350F",
        "partition_4": "#CBD5E1" if muted else "#334155",
    }

    # Subtle room floor tint + O.T.S. Courtyard crosshatch
    for room in wall_plan.rooms:
        rx, ry = tr.px(room.x), tr.py(room.y)
        rw, rh = tr.ps(room.width), tr.ps(room.height)
        if room.is_open_to_sky:
            parts.append(
                f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="#F4F7F2" stroke="#65A30D" stroke-width="1" stroke-dasharray="5,4"/>'
            )
            parts.append(
                f'<line x1="{rx}" y1="{ry}" x2="{rx + rw}" y2="{ry + rh}" stroke="#84CC16" stroke-width="0.8" stroke-dasharray="4,4"/>'
            )
            parts.append(
                f'<line x1="{rx + rw}" y1="{ry}" x2="{rx}" y2="{ry + rh}" stroke="#84CC16" stroke-width="0.8" stroke-dasharray="4,4"/>'
            )

    # Render wall segments as filled rectangles centered on wall centerline
    for w in wall_plan.walls:
        fill = color_map[w.wall_type]
        stroke = stroke_map[w.wall_type]
        t_px = max(2.0, tr.ps(w.thickness))
        if w.orientation == "H":
            x = tr.px(min(w.x1, w.x2))
            width = tr.ps(abs(w.x2 - w.x1))
            y = tr.py(w.y1) - t_px / 2.0
            parts.append(
                f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{t_px:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="0.7"/>'
            )
        else:
            x = tr.px(w.x1) - t_px / 2.0
            y = tr.py(min(w.y1, w.y2))
            height = tr.ps(abs(w.y2 - w.y1))
            parts.append(
                f'<rect x="{x:.2f}" y="{y:.2f}" width="{t_px:.2f}" height="{height:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="0.7"/>'
            )

    # Render RCC Columns (structural deep plum/charcoal or muted)
    col_fill = "#94A3B8" if muted else "#4C1D95"
    col_stroke = "#64748B" if muted else "#2E1065"
    for c in wall_plan.columns:
        cw = max(6.0, tr.ps(c.width))
        ch = max(6.0, tr.ps(c.height * 0.85))
        cx = tr.px(c.x) - cw / 2.0
        cy = tr.py(c.y) - ch / 2.0
        parts.append(
            f'<rect x="{cx:.2f}" y="{cy:.2f}" width="{cw:.2f}" height="{ch:.2f}" fill="{col_fill}" stroke="{col_stroke}" stroke-width="1"/>'
        )


def draw_openings(
    parts: List[str],
    tr: CADTransform,
    openings: List[Opening],
    show_tags: bool = True,
    muted: bool = False,
) -> None:
    """Draw CAD doors (with quarter-circle swing arc), open archways, windows, and ventilators."""
    wall_clear = "#FFFFFF"
    line_col = "#64748B" if muted else "#0F172A"
    arc_col = "#94A3B8" if muted else "#0284C7"
    win_col = "#94A3B8" if muted else "#0369A1"

    for op in openings:
        cx, cy = tr.px(op.x), tr.py(op.y)
        w_px = tr.ps(op.width_ft)
        cut_t = 13.0

        if op.kind == "door":
            if op.orientation == "H":
                parts.append(f'<rect x="{cx - w_px/2:.2f}" y="{cy - cut_t/2:.2f}" width="{w_px:.2f}" height="{cut_t:.2f}" fill="{wall_clear}"/>')
                hx = cx - w_px / 2.0 if op.hinge_side == "start" else cx + w_px / 2.0
                tip_x = cx + w_px / 2.0 if op.hinge_side == "start" else cx - w_px / 2.0
                dy = -w_px if op.swing_dir == "N" else w_px
                # Door leaf
                parts.append(f'<line x1="{hx:.2f}" y1="{cy:.2f}" x2="{hx:.2f}" y2="{cy + dy:.2f}" stroke="{line_col}" stroke-width="1.8"/>')
                # Swing arc
                sweep = 1 if ((op.hinge_side == "start" and op.swing_dir == "N") or (op.hinge_side != "start" and op.swing_dir == "S")) else 0
                parts.append(
                    f'<path d="M {hx:.2f} {cy + dy:.2f} A {w_px:.2f} {w_px:.2f} 0 0 {sweep} {tip_x:.2f} {cy:.2f}" fill="none" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="3,2"/>'
                )
            else:
                parts.append(f'<rect x="{cx - cut_t/2:.2f}" y="{cy - w_px/2:.2f}" width="{cut_t:.2f}" height="{w_px:.2f}" fill="{wall_clear}"/>')
                hy = cy - w_px / 2.0 if op.hinge_side == "start" else cy + w_px / 2.0
                tip_y = cy + w_px / 2.0 if op.hinge_side == "start" else cy - w_px / 2.0
                dx = -w_px if op.swing_dir == "W" else w_px
                parts.append(f'<line x1="{cx:.2f}" y1="{hy:.2f}" x2="{cx + dx:.2f}" y2="{hy:.2f}" stroke="{line_col}" stroke-width="1.8"/>')
                sweep = 0 if ((op.hinge_side == "start" and op.swing_dir == "W") or (op.hinge_side != "start" and op.swing_dir == "E")) else 1
                parts.append(
                    f'<path d="M {cx + dx:.2f} {hy:.2f} A {w_px:.2f} {w_px:.2f} 0 0 {sweep} {cx:.2f} {tip_y:.2f}" fill="none" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="3,2"/>'
                )

            if show_tags:
                parts.append(
                    f'<text x="{cx:.2f}" y="{cy + 3:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="9" font-weight="bold" fill="#B91C1C" text-anchor="middle">{escape(op.mark)}</text>'
                )

        elif op.kind == "archway":
            if op.orientation == "H":
                parts.append(f'<rect x="{cx - w_px/2:.2f}" y="{cy - cut_t/2:.2f}" width="{w_px:.2f}" height="{cut_t:.2f}" fill="{wall_clear}"/>')
                parts.append(f'<line x1="{cx - w_px/2:.2f}" y1="{cy - 3:.2f}" x2="{cx + w_px/2:.2f}" y2="{cy - 3:.2f}" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="4,3"/>')
                parts.append(f'<line x1="{cx - w_px/2:.2f}" y1="{cy + 3:.2f}" x2="{cx + w_px/2:.2f}" y2="{cy + 3:.2f}" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="4,3"/>')
            else:
                parts.append(f'<rect x="{cx - cut_t/2:.2f}" y="{cy - w_px/2:.2f}" width="{cut_t:.2f}" height="{w_px:.2f}" fill="{wall_clear}"/>')
                parts.append(f'<line x1="{cx - 3:.2f}" y1="{cy - w_px/2:.2f}" x2="{cx - 3:.2f}" y2="{cy + w_px/2:.2f}" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="4,3"/>')
                parts.append(f'<line x1="{cx + 3:.2f}" y1="{cy - w_px/2:.2f}" x2="{cx + 3:.2f}" y2="{cy + w_px/2:.2f}" stroke="{arc_col}" stroke-width="1.1" stroke-dasharray="4,3"/>')
            if show_tags:
                parts.append(
                    f'<text x="{cx:.2f}" y="{cy + 3:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="#0369A1" text-anchor="middle">O</text>'
                )

        else:  # window / ventilator
            if op.orientation == "H":
                parts.append(f'<rect x="{cx - w_px/2:.2f}" y="{cy - 5:.2f}" width="{w_px:.2f}" height="10" fill="#E0F2FE" stroke="{win_col}" stroke-width="1.2"/>')
                parts.append(f'<line x1="{cx - w_px/2:.2f}" y1="{cy:.2f}" x2="{cx + w_px/2:.2f}" y2="{cy:.2f}" stroke="{win_col}" stroke-width="1"/>')
                if show_tags:
                    ty = cy - 9 if op.y < tr.outer_l / 2.0 else cy + 16
                    parts.append(
                        f'<text x="{cx:.2f}" y="{ty:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="#0369A1" text-anchor="middle">{escape(op.mark)}</text>'
                    )
            else:
                parts.append(f'<rect x="{cx - 5:.2f}" y="{cy - w_px/2:.2f}" width="10" height="{w_px:.2f}" fill="#E0F2FE" stroke="{win_col}" stroke-width="1.2"/>')
                parts.append(f'<line x1="{cx:.2f}" y1="{cy - w_px/2:.2f}" x2="{cx:.2f}" y2="{cy + w_px/2:.2f}" stroke="{win_col}" stroke-width="1"/>')
                if show_tags:
                    tx = cx - 12 if op.x < tr.outer_w / 2.0 else cx + 14
                    parts.append(
                        f'<text x="{tx:.2f}" y="{cy + 3:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="#0369A1" text-anchor="middle">{escape(op.mark)}</text>'
                    )


def draw_dimension_chains(
    parts: List[str],
    tr: CADTransform,
    chains: List[DimensionChain],
) -> None:
    """Draw technical crimson outer dimension lines (individual segment chain + total dimension)."""
    dim_col = "#991B1B"
    x0 = tr.px(0)
    x1 = tr.px(tr.outer_w)
    y0 = tr.py(0)
    y1 = tr.py(tr.outer_l)

    for ch in chains:
        if ch.side in ("top", "bottom"):
            is_top = ch.side == "top"
            y_seg = y0 - 24 if is_top else y1 + 24
            y_tot = y0 - 48 if is_top else y1 + 48
            # Extension ticks
            parts.append(f'<line x1="{x0:.2f}" y1="{y0 if is_top else y1:.2f}" x2="{x0:.2f}" y2="{y_tot - 4 if is_top else y_tot + 4:.2f}" stroke="{dim_col}" stroke-width="0.7" stroke-dasharray="2,2"/>')
            parts.append(f'<line x1="{x1:.2f}" y1="{y0 if is_top else y1:.2f}" x2="{x1:.2f}" y2="{y_tot - 4 if is_top else y_tot + 4:.2f}" stroke="{dim_col}" stroke-width="0.7" stroke-dasharray="2,2"/>')
            # Segment chain
            parts.append(f'<line x1="{x0:.2f}" y1="{y_seg:.2f}" x2="{x1:.2f}" y2="{y_seg:.2f}" stroke="{dim_col}" stroke-width="1.0" stroke-dasharray="5,3"/>')
            for seg in ch.segments:
                sx1 = tr.px(seg.start)
                sx2 = tr.px(seg.end)
                parts.append(f'<line x1="{sx2:.2f}" y1="{y_seg - 4:.2f}" x2="{sx2:.2f}" y2="{y_seg + 4:.2f}" stroke="{dim_col}" stroke-width="1.0"/>')
                if sx2 - sx1 >= 18:
                    mx = (sx1 + sx2) / 2.0
                    parts.append(
                        f'<text x="{mx:.2f}" y="{y_seg - 4 if is_top else y_seg + 12:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="{dim_col}" text-anchor="middle">{escape(seg.label)}</text>'
                    )
            # Total chain
            parts.append(f'<line x1="{x0:.2f}" y1="{y_tot:.2f}" x2="{x1:.2f}" y2="{y_tot:.2f}" stroke="{dim_col}" stroke-width="1.2"/>')
            parts.append(
                f'<text x="{(x0 + x1)/2:.2f}" y="{y_tot - 5 if is_top else y_tot + 13:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="{dim_col}" text-anchor="middle">{escape(ch.total_label)}</text>'
            )
        else:
            is_left = ch.side == "left"
            x_seg = x0 - 24 if is_left else x1 + 24
            x_tot = x0 - 52 if is_left else x1 + 52
            parts.append(f'<line x1="{x0 if is_left else x1:.2f}" y1="{y0:.2f}" x2="{x_tot - 4 if is_left else x_tot + 4:.2f}" y2="{y0:.2f}" stroke="{dim_col}" stroke-width="0.7" stroke-dasharray="2,2"/>')
            parts.append(f'<line x1="{x0 if is_left else x1:.2f}" y1="{y1:.2f}" x2="{x_tot - 4 if is_left else x_tot + 4:.2f}" y2="{y1:.2f}" stroke="{dim_col}" stroke-width="0.7" stroke-dasharray="2,2"/>')
            parts.append(f'<line x1="{x_seg:.2f}" y1="{y0:.2f}" x2="{x_seg:.2f}" y2="{y1:.2f}" stroke="{dim_col}" stroke-width="1.0" stroke-dasharray="5,3"/>')
            for seg in ch.segments:
                sy1 = tr.py(seg.start)
                sy2 = tr.py(seg.end)
                parts.append(f'<line x1="{x_seg - 4:.2f}" y1="{sy2:.2f}" x2="{x_seg + 4:.2f}" y2="{sy2:.2f}" stroke="{dim_col}" stroke-width="1.0"/>')
                if sy2 - sy1 >= 18:
                    my = (sy1 + sy2) / 2.0
                    lx = x_seg - 6 if is_left else x_seg + 6
                    parts.append(
                        f'<text x="{lx:.2f}" y="{my:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="{dim_col}" text-anchor="middle" transform="rotate(-90 {lx:.2f} {my:.2f})">{escape(seg.label)}</text>'
                    )
            parts.append(f'<line x1="{x_tot:.2f}" y1="{y0:.2f}" x2="{x_tot:.2f}" y2="{y1:.2f}" stroke="{dim_col}" stroke-width="1.2"/>')
            my_tot = (y0 + y1) / 2.0
            tx_tot = x_tot - 7 if is_left else x_tot + 11
            parts.append(
                f'<text x="{tx_tot:.2f}" y="{my_tot:.2f}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="{dim_col}" text-anchor="middle" transform="rotate(-90 {tx_tot:.2f} {my_tot:.2f})">{escape(ch.total_label)}</text>'
            )


def draw_compass(parts: List[str], cx: float, cy: float, r: float, facing: FacingType) -> None:
    """Draw rotated architectural North Compass matching Plot Facing at Bottom/Road side."""
    # North arrow rotation degrees clockwise from UP (0=North at top):
    rot_map: Dict[FacingType, int] = {
        "South": 0,    # Front=Bottom=South -> North is UP
        "East": 90,    # Front=Bottom=East -> North is RIGHT
        "North": 180,  # Front=Bottom=North -> North is DOWN
        "West": 270,   # Front=Bottom=West -> North is LEFT
    }
    rot = rot_map[facing]
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#F8FAFC" stroke="#0F172A" stroke-width="1.5"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r - 4}" fill="none" stroke="#CBD5E1" stroke-width="0.8"/>')
    # Rotated needle pointing North
    parts.append(f'<g transform="rotate({rot} {cx} {cy})">')
    parts.append(f'<polygon points="{cx},{cy - r + 8} {cx - 7},{cy + 4} {cx},{cy}" fill="#DC2626"/>')
    parts.append(f'<polygon points="{cx},{cy - r + 8} {cx + 7},{cy + 4} {cx},{cy}" fill="#0F172A"/>')
    parts.append(f'<polygon points="{cx},{cy + r - 8} {cx - 5},{cy} {cx + 5},{cy}" fill="#94A3B8"/>')
    parts.append("</g>")
    # Cardinal labels placed at exact compass angles
    for lbl, base_deg in [("N", 0), ("E", 90), ("S", 180), ("W", 270)]:
        ang = math.radians(base_deg + rot - 90)
        lx = cx + (r + 12) * math.cos(ang)
        ly = cy + (r + 12) * math.sin(ang) + 3.5
        col = "#DC2626" if lbl == "N" else "#334155"
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="{col}" text-anchor="middle">{lbl}</text>'
        )


def draw_sidebar_shell(
    parts: List[str],
    project: ProjectInput,
    wall_plan: WallPlanOption,
    sheet_title: str,
    sheet_code: str,
    option_subtitle: str,
) -> float:
    """Render right-hand Architectural Sidebar frame, Compass, and bottom Title Block. Returns Y cursor below Compass."""
    sx = SIDEBAR_X
    sw = SIDEBAR_W
    parts.append(f'<rect x="{sx}" y="28" width="{sw}" height="{SHEET_H - 56}" fill="#F8FAFC" stroke="#0F172A" stroke-width="1.5"/>')

    # Header banner (authoritative architectural studio block — credited to user/architect)
    arch_label = (project.architect_name or "Principal Architect").strip().upper()
    parts.append(f'<rect x="{sx}" y="28" width="{sw}" height="52" fill="#18181B"/>')
    parts.append(f'<text x="{sx + 16}" y="52" font-family="Helvetica, Arial, sans-serif" font-size="14" font-weight="bold" fill="#F5F4F0">{escape(arch_label[:26])}</text>')
    parts.append(f'<text x="{sx + 16}" y="70" font-family="Helvetica, Arial, sans-serif" font-size="9.5" fill="#D4D4D8">{escape(sheet_title)} • {escape(sheet_code)}</text>')
    parts.append(f'<text x="{sx + sw - 14}" y="58" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="#D97706" text-anchor="end">SCALE 1:100</text>')

    # Compass + Key Summary row
    draw_compass(parts, sx + 64, 140, 34, wall_plan.facing)
    parts.append(f'<text x="{sx + 128}" y="114" font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#18181B">ROAD / PLOT FACING: {escape(wall_plan.facing.upper())}</text>')
    parts.append(f'<text x="{sx + 128}" y="131" font-family="Helvetica, Arial, sans-serif" font-size="9.5" fill="#3F3F46">BUILT-UP: {wall_plan.builtup_sqft:.1f} SQ. FT. ({wall_plan.bhk} BHK)</text>')
    parts.append(f'<text x="{sx + 128}" y="147" font-family="Helvetica, Arial, sans-serif" font-size="9.5" fill="#3F3F46">CARPET: {wall_plan.carpet_sqft:.1f} SQ. FT. ({wall_plan.carpet_ratio_pct:.1f}%)</text>')
    parts.append(f'<text x="{sx + 128}" y="163" font-family="Helvetica, Arial, sans-serif" font-size="9.5" fill="#3F3F46">PLOT: {wall_plan.outer_width:.2f}\' × {wall_plan.outer_length:.2f}\'</text>')
    parts.append(f'<line x1="{sx}" y1="194" x2="{sx + sw}" y2="194" stroke="#94A3B8" stroke-width="1"/>')

    # Bottom Title Block (y = 878..1022)
    ty = 878.0
    parts.append(f'<rect x="{sx}" y="{ty}" width="{sw}" height="{SHEET_H - 28 - ty}" fill="#FFFFFF" stroke="#18181B" stroke-width="1.2"/>')
    parts.append(f'<line x1="{sx}" y1="{ty + 34}" x2="{sx + sw}" y2="{ty + 34}" stroke="#D4D4D8" stroke-width="1"/>')
    parts.append(f'<line x1="{sx}" y1="{ty + 68}" x2="{sx + sw}" y2="{ty + 68}" stroke="#D4D4D8" stroke-width="1"/>')
    parts.append(f'<line x1="{sx}" y1="{ty + 102}" x2="{sx + sw}" y2="{ty + 102}" stroke="#D4D4D8" stroke-width="1"/>')

    today = datetime.date.today().strftime("%d-%b-%Y")
    parts.append(f'<text x="{sx + 12}" y="{ty + 21}" font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#18181B">CLIENT: {escape(project.client_name.upper())}</text>')
    parts.append(f'<text x="{sx + 12}" y="{ty + 54}" font-family="Helvetica, Arial, sans-serif" font-size="9.5" font-weight="bold" fill="#0F4C5C">DESIGNED BY: {escape(arch_label[:34])}</text>')
    parts.append(f'<text x="{sx + 12}" y="{ty + 88}" font-family="Helvetica, Arial, sans-serif" font-size="9.2" fill="#3F3F46">SCHEME: {escape(option_subtitle[:40])} • REV #{project.variation_seed + 1}</text>')
    parts.append(f'<text x="{sx + 12}" y="{ty + 124}" font-family="Helvetica, Arial, sans-serif" font-size="9.5" font-weight="bold" fill="#18181B">DATE: {today}   |   DWG NO: {escape(sheet_code)}   |   UNITS: FT-IN</text>')

    return 204.0
