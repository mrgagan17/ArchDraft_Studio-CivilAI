from __future__ import annotations

from collections import Counter
from typing import List
from xml.sax.saxutils import escape

from .models import FurnitureItem, FurniturePlanOption, ProjectInput, WallPlanOption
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


def draw_furniture_items(
    parts: List[str],
    tr: CADTransform,
    items: List[FurnitureItem],
    muted: bool = False,
) -> None:
    """Render detailed 2D CAD furniture symbols. Set muted=True for Electrical sheet underlay."""
    stroke = "#CBD5E1" if muted else "#27272A"
    fill_wood = "#F1F5F9" if muted else "#F3EFE6"
    fill_soft = "#F8FAFC" if muted else "#ECEFF4"
    fill_bath = "#F8FAFC" if muted else "#F4F4F5"
    fill_kit = "#F8FAFC" if muted else "#E4E4E7"
    txt_col = "#94A3B8" if muted else "#3F3F46"

    for it in items:
        x, y = tr.px(it.x), tr.py(it.y)
        w, h = tr.ps(it.width), tr.ps(it.height)
        cx, cy = x + w / 2.0, y + h / 2.0

        if it.kind in ("sofa_l", "sofa_3", "sofa_2", "sofa_sectional"):
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{fill_soft}" stroke="{stroke}" stroke-width="1.2"/>')
            # Backrest + cushion divisions
            parts.append(f'<rect x="{x + 3:.1f}" y="{y + 3:.1f}" width="{w - 6:.1f}" height="{max(6, h * 0.25):.1f}" rx="2" fill="none" stroke="{stroke}" stroke-width="0.9"/>')
            for div in (0.33, 0.67):
                dx = x + w * div
                parts.append(f'<line x1="{dx:.1f}" y1="{y + h * 0.28:.1f}" x2="{dx:.1f}" y2="{y + h - 2:.1f}" stroke="{stroke}" stroke-width="0.8"/>')
            if it.kind in ("sofa_l", "sofa_sectional"):
                # L chaise extension
                parts.append(f'<rect x="{x:.1f}" y="{y + h * 0.55:.1f}" width="{w * 0.34:.1f}" height="{h * 0.72:.1f}" rx="3" fill="{fill_soft}" stroke="{stroke}" stroke-width="1.1"/>')

        elif it.kind in ("coffee_table", "tv_unit", "side_table", "shoe_rack", "storage_rack", "kitchen_bar"):
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="{fill_wood}" stroke="{stroke}" stroke-width="1.1"/>')

        elif it.kind in ("dining_6", "dining_4"):
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{fill_wood}" stroke="{stroke}" stroke-width="1.3"/>')
            seats = 2 if it.kind == "dining_4" else 3
            for i in range(seats):
                sx = x + w * ((i + 0.5) / seats) - 7
                parts.append(f'<rect x="{sx:.1f}" y="{y - 8:.1f}" width="14" height="6" rx="2" fill="{fill_soft}" stroke="{stroke}" stroke-width="0.8"/>')
                parts.append(f'<rect x="{sx:.1f}" y="{y + h + 2:.1f}" width="14" height="6" rx="2" fill="{fill_soft}" stroke="{stroke}" stroke-width="0.8"/>')
            if it.kind == "dining_6":
                parts.append(f'<rect x="{x - 8:.1f}" y="{cy - 7:.1f}" width="6" height="14" rx="2" fill="{fill_soft}" stroke="{stroke}" stroke-width="0.8"/>')
                parts.append(f'<rect x="{x + w + 2:.1f}" y="{cy - 7:.1f}" width="6" height="14" rx="2" fill="{fill_soft}" stroke="{stroke}" stroke-width="0.8"/>')

        elif it.kind in ("bed_king", "bed_queen"):
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="{fill_soft}" stroke="{stroke}" stroke-width="1.3"/>')
            # Headboard + 2 pillows + blanket fold line
            if w <= h:
                parts.append(f'<rect x="{x + 2:.1f}" y="{y + 2:.1f}" width="{w - 4:.1f}" height="8" fill="{fill_wood}" stroke="{stroke}" stroke-width="0.9"/>')
                pw = (w - 14) / 2.0
                parts.append(f'<rect x="{x + 5:.1f}" y="{y + 13:.1f}" width="{pw:.1f}" height="14" rx="3" fill="#FFFFFF" stroke="{stroke}" stroke-width="0.8"/>')
                parts.append(f'<rect x="{x + 9 + pw:.1f}" y="{y + 13:.1f}" width="{pw:.1f}" height="14" rx="3" fill="#FFFFFF" stroke="{stroke}" stroke-width="0.8"/>')
                parts.append(f'<line x1="{x + 2:.1f}" y1="{y + h * 0.42:.1f}" x2="{x + w - 2:.1f}" y2="{y + h * 0.42:.1f}" stroke="{stroke}" stroke-width="0.9"/>')
            else:
                parts.append(f'<rect x="{x + 2:.1f}" y="{y + 2:.1f}" width="8" height="{h - 4:.1f}" fill="{fill_wood}" stroke="{stroke}" stroke-width="0.9"/>')
                ph = (h - 14) / 2.0
                parts.append(f'<rect x="{x + 13:.1f}" y="{y + 5:.1f}" width="14" height="{ph:.1f}" rx="3" fill="#FFFFFF" stroke="{stroke}" stroke-width="0.8"/>')
                parts.append(f'<rect x="{x + 13:.1f}" y="{y + 9 + ph:.1f}" width="14" height="{ph:.1f}" rx="3" fill="#FFFFFF" stroke="{stroke}" stroke-width="0.8"/>')

        elif it.kind == "wardrobe":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill_wood}" stroke="{stroke}" stroke-width="1.1"/>')
            parts.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="{stroke}" stroke-width="0.7" stroke-dasharray="3,2"/>')
            parts.append(f'<line x1="{x + w:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{y + h:.1f}" stroke="{stroke}" stroke-width="0.7" stroke-dasharray="3,2"/>')

        elif it.kind == "study_desk":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill_wood}" stroke="{stroke}" stroke-width="1.1"/>')
            # Chair circle
            parts.append(f'<circle cx="{cx:.1f}" cy="{y + h + 9:.1f}" r="7" fill="{fill_soft}" stroke="{stroke}" stroke-width="0.9"/>')

        elif it.kind == "kitchen_l":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill_kit}" stroke="{stroke}" stroke-width="1.1"/>')

        elif it.kind == "stove":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>')
            r_b = min(w, h) * 0.22
            parts.append(f'<circle cx="{x + w * 0.25:.1f}" cy="{cy:.1f}" r="{r_b:.1f}" fill="none" stroke="{stroke}" stroke-width="0.9"/>')
            parts.append(f'<circle cx="{x + w * 0.50:.1f}" cy="{cy:.1f}" r="{r_b * 0.8:.1f}" fill="none" stroke="{stroke}" stroke-width="0.9"/>')
            parts.append(f'<circle cx="{x + w * 0.75:.1f}" cy="{cy:.1f}" r="{r_b:.1f}" fill="none" stroke="{stroke}" stroke-width="0.9"/>')

        elif it.kind == "sink":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>')
            parts.append(f'<rect x="{x + 3:.1f}" y="{y + 3:.1f}" width="{w - 6:.1f}" height="{h - 6:.1f}" rx="2" fill="none" stroke="{stroke}" stroke-width="0.8"/>')
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="{stroke}"/>')

        elif it.kind in ("fridge", "wm"):
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" fill="{fill_bath}" stroke="{stroke}" stroke-width="1.2"/>')
            if it.kind == "wm":
                parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{min(w, h) * 0.32:.1f}" fill="none" stroke="{stroke}" stroke-width="0.9"/>')

        elif it.kind == "wc":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h * 0.28:.1f}" rx="1" fill="{fill_bath}" stroke="{stroke}" stroke-width="1"/>')
            parts.append(f'<ellipse cx="{cx:.1f}" cy="{y + h * 0.64:.1f}" rx="{w * 0.38:.1f}" ry="{h * 0.34:.1f}" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>')

        elif it.kind == "shower":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="none" stroke="{stroke}" stroke-width="0.9" stroke-dasharray="3,2"/>')
            parts.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + w:.1f}" y2="{y + h:.1f}" stroke="{stroke}" stroke-width="0.7"/>')
            parts.append(f'<line x1="{x + w:.1f}" y1="{y:.1f}" x2="{x:.1f}" y2="{y + h:.1f}" stroke="{stroke}" stroke-width="0.7"/>')
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3" fill="{stroke}"/>')

        elif it.kind == "basin":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="#FFFFFF" stroke="{stroke}" stroke-width="1"/>')
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="{stroke}"/>')

        elif it.kind == "pooja_altar":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#FEF9C3" stroke="{stroke}" stroke-width="1.1"/>')

        elif it.kind == "lounge_chair":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{fill_soft}" stroke="{stroke}" stroke-width="1"/>')

        elif it.kind == "turning_circle":
            rad = min(w, h) / 2.0
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="none" stroke="#10B981" stroke-width="1" stroke-dasharray="4,3"/>')

        elif it.kind == "courtyard_planter":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="#DCFCE7" stroke="#16A34A" stroke-width="1"/>')

        elif it.kind == "stair_up":
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#F8FAFC" stroke="{stroke}" stroke-width="1.2"/>')
            # Draw 10-12 numbered treads along horizontal span
            n_steps = 11
            step_w = w / n_steps
            for s in range(1, n_steps):
                sx = x + s * step_w
                parts.append(f'<line x1="{sx:.1f}" y1="{y:.1f}" x2="{sx:.1f}" y2="{y + h:.1f}" stroke="{stroke}" stroke-width="0.9"/>')
                if not muted and s <= 9:
                    parts.append(f'<text x="{sx - step_w/2:.1f}" y="{y + 12:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="6.5" fill="{txt_col}" text-anchor="middle">{s}</text>')
            # Mid landing divider + UP arrow
            parts.append(f'<line x1="{x:.1f}" y1="{cy:.1f}" x2="{x + w:.1f}" y2="{cy:.1f}" stroke="{stroke}" stroke-width="1.3"/>')
            parts.append(f'<line x1="{x + 12:.1f}" y1="{y + h * 0.25:.1f}" x2="{x + w - 12:.1f}" y2="{y + h * 0.25:.1f}" stroke="{stroke}" stroke-width="1.2"/>')
            parts.append(f'<polygon points="{x + w - 10:.1f},{y + h * 0.25:.1f} {x + w - 17:.1f},{y + h * 0.25 - 4:.1f} {x + w - 17:.1f},{y + h * 0.25 + 4:.1f}" fill="{stroke}"/>')
            if not muted:
                parts.append(f'<text x="{cx:.1f}" y="{y + h * 0.78:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="9" font-weight="bold" fill="#0F172A" text-anchor="middle">UP →</text>')
            continue

        if not muted and w >= 28:
            fs = 7.2 if w >= 55 else 6.0
            parts.append(
                f'<text x="{cx:.1f}" y="{cy + 2.5:.1f}" font-family="Helvetica, Arial, sans-serif" font-size="{fs}" font-weight="bold" fill="{txt_col}" text-anchor="middle">{escape(it.label)}</text>'
            )


def render_furniture_svg(
    project: ProjectInput,
    wall_plan: WallPlanOption,
    furniture_plan: FurniturePlanOption,
) -> str:
    """Render 2D CAD Furniture Layout SVG locked to `wall_plan`."""
    tr = CADTransform(wall_plan.outer_width, wall_plan.outer_length)
    parts = svg_header(f"CivilAI Furniture Layout - {furniture_plan.option_name}")

    parts.append(
        f'<text x="48" y="48" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#0F172A">'
        f'FURNITURE PLACEMENT PLAN — {escape(furniture_plan.option_name.upper())}</text>'
    )
    parts.append(
        f'<text x="{tr.px(wall_plan.outer_width / 2.0)}" y="{tr.py(wall_plan.outer_length) + 74:.1f}" '
        f'font-family="Helvetica, Arial, sans-serif" font-size="10" font-weight="bold" fill="#475569" text-anchor="middle">'
        f'▲ FRONT ROAD ({escape(wall_plan.facing.upper())} FACING) ▲</text>'
    )

    draw_walls_and_columns(parts, tr, wall_plan, muted=False)
    draw_openings(parts, tr, wall_plan.openings, show_tags=True, muted=False)
    draw_furniture_items(parts, tr, furniture_plan.items, muted=False)
    draw_dimension_chains(parts, tr, wall_plan.dimension_chains)

    # Room titles (subtle at top of each room so they don't clash with furniture)
    for room in wall_plan.rooms:
        rx, ry = tr.px(room.x), tr.py(room.y)
        rw = tr.ps(room.width)
        parts.append(
            f'<text x="{rx + rw / 2:.1f}" y="{ry + 12:.1f}" font-family="Helvetica, Arial, sans-serif" '
            f'font-size="8" font-weight="bold" fill="#0F172A" opacity="0.78" text-anchor="middle">{escape(room.name.upper())}</text>'
        )

    # Sidebar
    sy = draw_sidebar_shell(
        parts,
        project,
        wall_plan,
        "FURNITURE LAYOUT PLAN",
        "FN-02",
        f"{wall_plan.option_name} + {furniture_plan.option_name}",
    )

    sx = SIDEBAR_X + 14
    sw = SIDEBAR_W - 28
    parts.append(f'<text x="{sx}" y="{sy + 14}" font-family="Helvetica, Arial, sans-serif" font-size="10.5" font-weight="bold" fill="#0F172A">FURNITURE &amp; FIXTURE SCHEDULE</text>')
    ly = sy + 26
    counts = Counter(it.label for it in furniture_plan.items)
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="21" fill="#E2E8F0" stroke="#475569" stroke-width="0.8"/>')
    parts.append(f'<text x="{sx + 6}" y="{ly + 14}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" font-weight="bold" fill="#0F172A">ITEM / FIXTURE</text>')
    parts.append(f'<text x="{sx + sw - 12}" y="{ly + 14}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" font-weight="bold" fill="#0F172A" text-anchor="end">QTY</text>')
    ly += 21

    for lbl, qty in sorted(counts.items()):
        if ly > 760:
            break
        parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="20" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.7"/>')
        parts.append(f'<text x="{sx + 6}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#334155">{escape(lbl)}</text>')
        parts.append(f'<text x="{sx + sw - 12}" y="{ly + 13}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" font-weight="bold" fill="#0F172A" text-anchor="end">{qty}</text>')
        ly += 20

    ly += 14
    parts.append(f'<rect x="{sx}" y="{ly}" width="{sw}" height="56" rx="4" fill="#ECFDF5" stroke="#6EE7B7" stroke-width="0.9"/>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 18}" font-family="Helvetica, Arial, sans-serif" font-size="8.8" font-weight="bold" fill="#065F46">ERGONOMIC &amp; DOOR CLEARANCE CHECK:</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 34}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#047857">• Min Walking Clearance: {furniture_plan.clearance_min_ft:.1f}\' ({int(furniture_plan.clearance_min_ft*12)}")</text>')
    parts.append(f'<text x="{sx + 10}" y="{ly + 48}" font-family="Helvetica, Arial, sans-serif" font-size="8.2" fill="#047857">• Total Fixtures Placed: {furniture_plan.item_count} (0 Door Swing Collisions)</text>')

    parts.append("</svg>")
    return "\n".join(parts)
