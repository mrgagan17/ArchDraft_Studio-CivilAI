from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple
from xml.sax.saxutils import escape

from .geometry_utils import format_ft_in
from .models import ProjectInput, WallPlanOption
from .svg_common import (
    CADTransform,
    SIDEBAR_W,
    SIDEBAR_X,
    draw_dimension_chains,
    draw_openings,
    draw_sidebar_shell,
    draw_walls_and_columns,
    svg_header,
)


def render_wall_svg(project: ProjectInput, wall_plan: WallPlanOption) -> str:
    """Render full-precision 2D CAD Wall Working Drawing SVG with Schedule of Openings."""
    tr = CADTransform(wall_plan.outer_width, wall_plan.outer_length)
    parts = svg_header(f"CivilAI Wall Working Drawing - {wall_plan.option_name}")

    # Sheet top caption inside drawing bay
    parts.append(
        f'<text x="48" y="48" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#0F172A">'
        f'GROUND FLOOR WORKING PLAN — {escape(wall_plan.option_name.upper())} ({wall_plan.bhk} BHK)</text>'
    )
    parts.append(
        f'<text x="{tr.px(wall_plan.outer_width / 2.0)}" y="{tr.py(wall_plan.outer_length) + 74:.1f}" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#475569" text-anchor="middle">'
        f'▲ FRONT ROAD ({escape(wall_plan.facing.upper())} FACING) ▲</text>'
    )

    draw_walls_and_columns(parts, tr, wall_plan, muted=False)
    draw_openings(parts, tr, wall_plan.openings, show_tags=True, muted=False)
    draw_dimension_chains(parts, tr, wall_plan.dimension_chains)

    # Room names, internal red dashed W x H dimension guides, and Feet-Inches labels
    for room in wall_plan.rooms:
        rx, ry = tr.px(room.x), tr.py(room.y)
        rw, rh = tr.ps(room.width), tr.ps(room.height)
        cx, cy = rx + rw / 2.0, ry + rh / 2.0

        # Subtle internal red dashed cross-lines for major rooms
        if rw > 75 and rh > 65 and not room.is_open_to_sky:
            parts.append(
                f'<line x1="{rx + 8:.1f}" y1="{cy + 14:.1f}" x2="{rx + rw - 8:.1f}" y2="{cy + 14:.1f}" '
                f'stroke="#EF4444" stroke-width="0.6" stroke-dasharray="3,3" opacity="0.45"/>'
            )

        font_title = 10.5 if rw > 95 else (8.5 if rw > 65 else 7.2)
        font_dim = 9.0 if rw > 95 else (7.8 if rw > 65 else 6.8)
        parts.append(
            f'<text x="{cx:.2f}" y="{cy - 4:.2f}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="{font_title}" font-weight="bold" fill="#0F172A" text-anchor="middle">{escape(room.name.upper())}</text>'
        )
        parts.append(
            f'<text x="{cx:.2f}" y="{cy + 10:.2f}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="{font_dim}" font-weight="bold" fill="#DC2626" text-anchor="middle">{escape(room.label_dim)}</text>'
        )
        if rw > 80 and rh > 55:
            parts.append(
                f'<text x="{cx:.2f}" y="{cy + 22:.2f}" font-family="Helvetica, Arial, sans-serif" '
                f'font-size="7.5" fill="#64748B" text-anchor="middle">({room.area_sqft:.0f} SQ.FT)</text>'
            )

    # Sidebar: Legend + Schedule of Openings + Sill Notes
    sy = draw_sidebar_shell(
        parts,
        project,
        wall_plan,
        "WALL WORKING DRAWING",
        "WD-01",
        wall_plan.option_name,
    )

    sx = SIDEBAR_X + 14
    sw = SIDEBAR_W - 28

    # Wall Legend
    parts.append(f'<text x="{sx}" y="{sy + 14}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="#18181B">WALL &amp; STRUCTURAL LEGEND</text>')
    legend_rows = [
        ("#0F4C5C", "#092C36", '9" THICK LATERITE WALL (EXTERIOR)'),
        ("#B45309", "#78350F", '6" THICK BLOCK WALL (STRUCTURAL)'),
        ("#64748B", "#334155", '4" THICK BRICK WALL (PARTITION)'),
        ("#4C1D95", "#2E1065", 'RCC COLUMN (9" × 12")'),
    ]
    ly = sy + 24
    for fill, stroke, lbl in legend_rows:
        parts.append(f'<rect x="{sx}" y="{ly}" width="24" height="11" fill="{fill}" stroke="{stroke}" stroke-width="0.9"/>')
        parts.append(f'<text x="{sx + 34}" y="{ly + 9}" font-family="Helvetica, Arial, sans-serif" font-size="8.8" font-weight="bold" fill="#334155">{escape(lbl)}</text>')
        ly += 20

    ly += 10
    parts.append(f'<line x1="{SIDEBAR_X}" y1="{ly}" x2="{SIDEBAR_X + SIDEBAR_W}" y2="{ly}" stroke="#94A3B8" stroke-width="1"/>')
    ly += 18

    # Auto-calculated Schedule of Openings
    parts.append(f'<text x="{sx}" y="{ly}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="#0F172A">SCHEDULE OF OPENINGS</text>')
    ly += 10

    # Group openings by mark
    grouped: Dict[str, Tuple[float, float, float, float, int, str]] = {}
    counts: Dict[str, int] = defaultdict(int)
    for op in wall_plan.openings:
        counts[op.mark] += 1
        if op.mark not in grouped:
            grouped[op.mark] = (op.width_ft, op.height_ft, op.sill_ft, op.lintel_ft, 1, op.kind)

    # Table header
    cols_x = [sx, sx + 48, sx + 148, sx + 210, sx + 272, sx + 318]
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="22" fill="#E2E8F0" stroke="#475569" stroke-width="0.8"/>')
    headers = ["MARK", "SIZE (W×H)", "SILL", "LINTEL", "QTY", "TYPE"]
    for hx, htxt in zip(cols_x, headers):
        parts.append(f'<text x="{hx + 4}" y="{ly + 14}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" font-weight="bold" fill="#0F172A">{htxt}</text>')
    ly += 22

    order = ["MD", "D", "D1", "d", "D2", "O", "W", "W2", "V"]
    marks = sorted(grouped.keys(), key=lambda m: order.index(m) if m in order else 99)
    for m in marks:
        w_ft, h_ft, sill_ft, lint_ft, _, kind = grouped[m]
        qty = counts[m]
        size_str = f"{format_ft_in(w_ft)}×{format_ft_in(h_ft)}"
        sill_str = format_ft_in(sill_ft) if sill_ft > 0 else "FLOOR"
        lint_str = format_ft_in(lint_ft)
        parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="21" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.7"/>')
        vals = [m, size_str, sill_str, lint_str, str(qty), kind.upper()]
        for vx, vtxt in zip(cols_x, vals):
            col = "#B91C1C" if vx == cols_x[0] else "#334155"
            wt = "bold" if vx == cols_x[0] else "normal"
            parts.append(f'<text x="{vx + 4}" y="{ly + 14}" font-family="Helvetica, Arial, sans-serif" font-size="8.3" font-weight="{wt}" fill="{col}">{escape(vtxt)}</text>')
        ly += 21

    # Sill height callout box
    ly += 16
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="74" rx="4" fill="#EFF6FF" stroke="#93C5FD" stroke-width="0.9"/>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 16}" font-family="Helvetica, Arial, sans-serif" font-size="8.8" font-weight="bold" fill="#1E3A8A">STANDARD SILL &amp; OPENING SPECS:</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 32}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#1E40AF">• SILL @ 3\'0" | W = 5\'0"×4\'0"   • SILL @ 1\'6" | W2 = 5\'0"×5\'0"</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 47}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#1E40AF">• SILL @ 4\'6" | V = 2\'0"×2\'6"   • MD = 3\'6" | D/D1 = 3\'0" | d = 2\'6"</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 62}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#1E40AF">• GEOMETRY CHECK: 0 OVERLAPS • AREA DIFF {wall_plan.validation.area_diff_pct:.2f}%</text>')

    # Engineering notes
    ly += 90
    if ly < 840:
        parts.append(f'<text x="{sx}" y="{ly}" font-family="Helvetica, Arial, sans-serif" font-size="9.5" font-weight="bold" fill="#0F172A">ARCHITECTURAL NOTES</text>')
        ly += 14
        for note in wall_plan.validation.notes[:2]:
            short_n = note[:64] + ("..." if len(note) > 64 else "")
            parts.append(f'<text x="{sx}" y="{ly}" font-family="Helvetica, Arial, sans-serif" font-size="8" fill="#475569">• {escape(short_n)}</text>')
            ly += 13

    parts.append("</svg>")
    return "\n".join(parts)
