from __future__ import annotations

from typing import Dict, List, Tuple
from xml.sax.saxutils import escape

from .models import (
    ElectricalPlanOption,
    FurniturePlanOption,
    ProjectInput,
    WallPlanOption,
)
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
from .svg_furniture import draw_furniture_items


CODE_METADATA: Dict[str, Tuple[str, str]] = {
    "SB": ("Main Switchboard (Modular)", "@ HT 4'6\""),
    "CF": ("Ceiling Fan (Dia.=3' / 1200mm)", "CEILING"),
    "TL": ("LED Tube Light (20W / 4')", "@ HT 7'6\""),
    "WB": ("Wall Bracket / Mirror Light", "@ HT 7'0\""),
    "LED": ("Recessed LED / Cove Spot", "CEILING"),
    "P5": ("5A / 6A Utility & TV Socket", "@ HT 2'0\"-4'6\""),
    "P16": ("16A Heavy Power (Fridge/WM/MW)", "@ HT 4'6\""),
    "CHIMNEY": ("16A Kitchen Chimney Point", "@ HT 7'6\""),
    "GEYSER": ("16A Bath Geyser Point", "@ HT 6'6\""),
    "EXHAUST": ("Exhaust Fan Point", "@ HT 7'6\""),
    "AC_IN": ("Split AC Indoor Power (20A/16A)", "@ HT 7'6\""),
    "AC_OUT": ("AC Outdoor Condenser Unit", "EXT WALL"),
    "MB": ("3-Phase / 1-Phase Meter Board", "@ HT 5'6\""),
    "BELL": ("Calling Bell Push Switch", "@ HT 4'6\""),
    "BUZZER": ("Calling Bell Buzzer", "@ HT 8'0\""),
    "UPS": ("Inverter / UPS Backup Cluster", "@ HT 2'6\"-4'6\""),
    "WIFI": ("Wi-Fi Router / Fiber Point", "@ HT 7'0\""),
    "CCTV": ("CCTV IP Camera Point", "@ HT 8'6\""),
    "USB5A": ("Dual Bedside / Desk USB+5A", "@ HT 2'0\"-2'6\""),
}


def render_electrical_svg(
    project: ProjectInput,
    wall_plan: WallPlanOption,
    furniture_plan: FurniturePlanOption,
    electrical_plan: ElectricalPlanOption,
) -> str:
    """Render 2D CAD Electrical Layout SVG with muted wall/furniture underlay, Bezier wiring, and Material Schedule."""
    tr = CADTransform(wall_plan.outer_width, wall_plan.outer_length)
    parts = svg_header(f"CivilAI Electrical Layout - {electrical_plan.option_name}")

    parts.append(
        f'<text x="48" y="48" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#0F172A">'
        f'ELECTRICAL &amp; WIRING LAYOUT — {escape(electrical_plan.option_name.upper())}</text>'
    )
    parts.append(
        f'<text x="{tr.px(wall_plan.outer_width / 2.0)}" y="{tr.py(wall_plan.outer_length) + 74:.1f}" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#64748B" text-anchor="middle">'
        f'▲ FRONT ROAD ({escape(wall_plan.facing.upper())} FACING) ▲</text>'
    )

    # Muted architectural & furniture underlay so electrical pops
    draw_walls_and_columns(parts, tr, wall_plan, muted=True)
    draw_openings(parts, tr, wall_plan.openings, show_tags=False, muted=True)
    draw_furniture_items(parts, tr, furniture_plan.items, muted=True)
    draw_dimension_chains(parts, tr, wall_plan.dimension_chains)

    # Subtle room names in muted grey
    for room in wall_plan.rooms:
        rx, ry = tr.px(room.x), tr.py(room.y)
        rw = tr.ps(room.width)
        parts.append(
            f'<text x="{rx + rw / 2:.1f}" y="{ry + 12:.1f}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="7.5" font-weight="bold" fill="#94A3B8" text-anchor="middle">{escape(room.name.upper())}</text>'
        )

    # Dashed Bezier Wiring Arcs
    for wire in electrical_plan.wires:
        x1, y1 = tr.px(wire.x1), tr.py(wire.y1)
        cx, cy = tr.px(wire.cx), tr.py(wire.cy)
        x2, y2 = tr.px(wire.x2), tr.py(wire.y2)
        parts.append(
            f'<path d="M {x1:.1f} {y1:.1f} Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" '
            f'fill="none" stroke="{wire.color}" stroke-width="1.35" stroke-dasharray="5,3" opacity="0.88"/>'
        )

    # Crisp Electrical Symbols
    for pt in electrical_plan.points:
        px, py = tr.px(pt.x), tr.py(pt.y)
        c = pt.code

        if c == "SB":
            parts.append(f'<rect x="{px - 6:.1f}" y="{py - 4:.1f}" width="12" height="8" fill="#0F172A" stroke="#DC2626" stroke-width="1.2"/>')
            parts.append(f'<text x="{px:.1f}" y="{py - 7:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.8" font-weight="bold" fill="#DC2626" text-anchor="middle">SB</text>')

        elif c == "CF":
            r = 12.0
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#DC2626"/>')
            for dx, dy in [(-r, -3), (r, -3), (0, r)]:
                parts.append(f'<ellipse cx="{px + dx * 0.55:.1f}" cy="{py + dy * 0.55:.1f}" rx="5" ry="2.5" fill="none" stroke="#DC2626" stroke-width="1.2"/>')
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="none" stroke="#DC2626" stroke-width="0.7" stroke-dasharray="2,2"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 21:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.5" font-weight="bold" fill="#B91C1C" text-anchor="middle">CF (Dia=3\')</text>')

        elif c == "TL":
            parts.append(f'<rect x="{px - 11:.1f}" y="{py - 2.5:.1f}" width="22" height="5" fill="#FEF08A" stroke="#DC2626" stroke-width="1.1"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 10:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.2" font-weight="bold" fill="#B91C1C" text-anchor="middle">TL</text>')

        elif c == "WB":
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#FEF9C3" stroke="#DC2626" stroke-width="1.2"/>')
            parts.append(f'<line x1="{px - 4:.1f}" y1="{py - 4:.1f}" x2="{px + 4:.1f}" y2="{py + 4:.1f}" stroke="#DC2626" stroke-width="1"/>')
            parts.append(f'<line x1="{px + 4:.1f}" y1="{py - 4:.1f}" x2="{px - 4:.1f}" y2="{py + 4:.1f}" stroke="#DC2626" stroke-width="1"/>')

        elif c == "LED":
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="#FEF08A" stroke="#EA580C" stroke-width="1.2"/>')
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2" fill="#EA580C"/>')

        elif c in ("P16", "CHIMNEY", "GEYSER"):
            parts.append(f'<polygon points="{px:.1f},{py - 7:.1f} {px - 6.5:.1f},{py + 5:.1f} {px + 6.5:.1f},{py + 5:.1f}" fill="#DCFCE7" stroke="#15803D" stroke-width="1.3"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 14:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.2" font-weight="bold" fill="#15803D" text-anchor="middle">{escape(c)}</text>')

        elif c in ("P5", "USB5A"):
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="#DCFCE7" stroke="#16A34A" stroke-width="1.2"/>')
            parts.append(f'<line x1="{px:.1f}" y1="{py - 5:.1f}" x2="{px:.1f}" y2="{py + 5:.1f}" stroke="#16A34A" stroke-width="1"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 13:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.0" font-weight="bold" fill="#16A34A" text-anchor="middle">{escape(c)}</text>')

        elif c in ("AC_IN", "AC_OUT"):
            fill_ac = "#FEF3C7" if c == "AC_IN" else "#FFEDD5"
            parts.append(f'<rect x="{px - 10:.1f}" y="{py - 4:.1f}" width="20" height="8" rx="1.5" fill="{fill_ac}" stroke="#CA8A04" stroke-width="1.2"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 12:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.0" font-weight="bold" fill="#A16207" text-anchor="middle">{escape(c)}</text>')

        elif c in ("MB", "UPS"):
            parts.append(f'<rect x="{px - 8:.1f}" y="{py - 6:.1f}" width="16" height="12" fill="#E0F2FE" stroke="#0369A1" stroke-width="1.3"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 3:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.2" font-weight="bold" fill="#0369A1" text-anchor="middle">{escape(c)}</text>')

        else:  # BELL, BUZZER, EXHAUST, WIFI, CCTV
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="#FEF9C3" stroke="#CA8A04" stroke-width="1.2"/>')
            parts.append(f'<text x="{px:.1f}" y="{py + 13:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.0" font-weight="bold" fill="#A16207" text-anchor="middle">{escape(c)}</text>')

    # Sidebar
    sy = draw_sidebar_shell(
        parts,
        project,
        wall_plan,
        "ELECTRICAL & WIRING PLAN",
        "EL-03",
        f"{wall_plan.option_name} + {electrical_plan.option_name}",
    )

    sx = SIDEBAR_X + 14
    sw = SIDEBAR_W - 28

    # Circuit legend
    parts.append(f'<text x="{sx}" y="{sy + 13}" font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#0F172A">WIRING CIRCUIT LEGEND</text>')
    ly = sy + 24
    for col, lbl in [
        ("#DC2626", "Lighting Circuit (Fans, Tubes, LEDs, Wall Brackets)"),
        ("#16A34A", "Power Circuit (5A / 16A Sockets, Fridge, WM, Geyser)"),
        ("#CA8A04", "AC / UPS / Comm Circuit (Split AC, Bell, Wi-Fi, CCTV)"),
    ]:
        parts.append(f'<line x1="{sx}" y1="{ly}" x2="{sx + 28}" y2="{ly}" stroke="{col}" stroke-width="2" stroke-dasharray="5,3"/>')
        parts.append(f'<text x="{sx + 36}" y="{ly + 3}" font-family="Helvetica, Arial, sans-serif" font-size="8" fill="#334155">{escape(lbl)}</text>')
        ly += 16

    ly += 8
    parts.append(f'<line x1="{SIDEBAR_X}" y1="{ly}" x2="{SIDEBAR_X + SIDEBAR_W}" y2="{ly}" stroke="#94A3B8" stroke-width="1"/>')
    ly += 16

    # Material Schedule Table
    parts.append(f'<text x="{sx}" y="{ly}" font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#0F172A">ELECTRICAL CODE &amp; MATERIAL SCHEDULE</text>')
    ly += 10
    cols_x = [sx, sx + 64, sx + 286, sx + 372]
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="21" fill="#E2E8F0" stroke="#475569" stroke-width="0.8"/>')
    for hx, htxt in zip(cols_x, ["CODE", "DESCRIPTION", "MOUNT HT", "QTY"]):
        parts.append(f'<text x="{hx + 4}" y="{ly + 14}" font-family="Helvetica, Arial, sans-serif" font-size="8" font-weight="bold" fill="#0F172A">{htxt}</text>')
    ly += 21

    for code, qty in sorted(electrical_plan.counts_by_code.items()):
        if ly > 790:
            break
        desc, ht = CODE_METADATA.get(code, (code, "-"))
        parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="19" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.7"/>')
        parts.append(f'<text x="{cols_x[0] + 4}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="8" font-weight="bold" fill="#B91C1C">{escape(code)}</text>')
        parts.append(f'<text x="{cols_x[1] + 4}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="7.8" fill="#334155">{escape(desc)}</text>')
        parts.append(f'<text x="{cols_x[2] + 4}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="7.6" fill="#475569">{escape(ht)}</text>')
        parts.append(f'<text x="{cols_x[3] + 18}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" font-weight="bold" fill="#0F172A" text-anchor="end">{qty}</text>')
        ly += 19

    ly += 10
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="36" rx="4" fill="#FEF3C7" stroke="#F59E0B" stroke-width="0.9"/>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 15}" font-family="Helvetica, Arial, sans-serif" font-size="8.5" font-weight="bold" fill="#92400E">TOTAL ELECTRICAL POINTS: {electrical_plan.total_points}   |   EST. CONNECTED LOAD: {electrical_plan.estimated_load_kw:.2f} kW</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 29}" font-family="Helvetica, Arial, sans-serif" font-size="7.8" fill="#B45309">• All conduits concealed PVC; ELCB/RCCB 30mA + MCB DB recommended.</text>')

    parts.append("</svg>")
    return "\n".join(parts)
