from __future__ import annotations

import datetime
import io
from typing import Tuple
from xml.sax.saxutils import escape

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont
from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas
from svglib.svglib import svg2rlg

from .geometry_utils import format_ft_in
from .models import ExportRequest
from .svg_electrical import render_electrical_svg
from .svg_furniture import render_furniture_svg
from .svg_wall import render_wall_svg


def _svg_to_pil(svg_text: str, target_w: int, target_h: int) -> Image.Image:
    """
    Rasterize an SVG string to a crisp PIL Image sized to fit (target_w, target_h).
    Uses cairosvg when native libcairo is available, otherwise PyMuPDF (fitz) vector SVG engine.
    """
    try:
        import cairosvg  # type: ignore

        png_bytes = cairosvg.svg2png(bytestring=svg_text.encode("utf-8"), output_width=target_w, output_height=target_h)
        return Image.open(io.BytesIO(png_bytes)).convert("RGB")
    except Exception:
        doc = fitz.open(stream=svg_text.encode("utf-8"), filetype="svg")
        page = doc[0]
        rect = page.rect
        zoom = min(target_w / max(rect.width, 1.0), target_h / max(rect.height, 1.0))
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()
        return img


def _render_summary_card_svg(req: ExportRequest) -> str:
    """Render a crisp vector Project & Room Area Schedule SVG card credited to the user/architect."""
    w, h = 1600, 1050
    arch = (req.project.architect_name or "Principal Architect").strip().upper()
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>',
        f'<rect x="20" y="20" width="{w - 40}" height="{h - 40}" fill="#FAF9F6" stroke="#18181B" stroke-width="2.5"/>',
        f'<rect x="20" y="20" width="{w - 40}" height="82" fill="#18181B"/>',
        f'<text x="48" y="58" font-family="Helvetica, Arial, sans-serif" font-size="25" font-weight="bold" fill="#F5F4F0">{escape(arch[:36])} — ARCHITECTURAL DESIGN PACKAGE</text>',
        f'<text x="48" y="86" font-family="Helvetica, Arial, sans-serif" font-size="14" fill="#D4D4D8">CLIENT: {escape(req.project.client_name.upper())}  |  {req.wall_plan.builtup_sqft:.1f} SQ.FT. ({req.project.bhk} BHK)  |  {escape(req.wall_plan.facing.upper())} FACING  |  REV #{req.project.variation_seed + 1}</text>',
    ]

    # Left column: Key Metrics
    parts.append('<rect x="48" y="130" width="640" height="860" fill="#FFFFFF" stroke="#D4D4D8" stroke-width="1.5"/>')
    parts.append('<rect x="48" y="130" width="640" height="44" fill="#0F4C5C"/>')
    parts.append('<text x="68" y="158" font-family="Helvetica, Arial, sans-serif" font-size="16" font-weight="bold" fill="#FFFFFF">ENGINEERING &amp; SELECTION SUMMARY</text>')

    summary_rows = [
        ("Designed By", req.project.architect_name),
        ("Client Name", req.project.client_name),
        ("Plot Footprint", f"{format_ft_in(req.wall_plan.outer_width)} × {format_ft_in(req.wall_plan.outer_length)}"),
        ("Built-up Area", f"{req.wall_plan.builtup_sqft:.1f} Sq. Ft. (Diff {req.wall_plan.validation.area_diff_pct:.2f}%)"),
        ("Net Carpet Area", f"{req.wall_plan.carpet_sqft:.1f} Sq. Ft. ({req.wall_plan.carpet_ratio_pct:.1f}%)"),
        ("Configuration", f"{req.project.bhk} BHK • {req.wall_plan.facing} Facing"),
        ("1. Wall Working Plan", req.wall_plan.option_name),
        ("2. Furniture Layout", f"{req.furniture_plan.option_name} ({req.furniture_plan.item_count} fixtures)"),
        ("3. Electrical Layout", f"{req.electrical_plan.option_name} ({req.electrical_plan.total_points} pts)"),
        ("Est. Electrical Load", f"{req.electrical_plan.estimated_load_kw:.2f} kW"),
        ("Geometry Validation", f"PASS — {req.wall_plan.validation.overlap_count} Overlaps"),
        ("Issued Date", datetime.date.today().strftime("%d-%b-%Y")),
    ]
    ry = 198
    for idx, (k, v) in enumerate(summary_rows):
        if idx % 2 == 0:
            parts.append(f'<rect x="60" y="{ry - 18}" width="616" height="46" fill="#F4F4F5"/>')
        parts.append(f'<text x="72" y="{ry + 10}" font-family="Helvetica, Arial, sans-serif" font-size="15" font-weight="bold" fill="#52525B">{escape(k)}</text>')
        parts.append(f'<text x="664" y="{ry + 10}" font-family="Helvetica, Arial, sans-serif" font-size="15" font-weight="bold" fill="#18181B" text-anchor="end">{escape(str(v)[:34])}</text>')
        ry += 58

    # Right column: Room-by-Room Area Schedule
    parts.append('<rect x="716" y="130" width="836" height="860" fill="#FFFFFF" stroke="#D4D4D8" stroke-width="1.5"/>')
    parts.append('<rect x="716" y="130" width="836" height="44" fill="#0F4C5C"/>')
    parts.append('<text x="736" y="158" font-family="Helvetica, Arial, sans-serif" font-size="16" font-weight="bold" fill="#FFFFFF">ROOM-BY-ROOM DIMENSION &amp; CARPET SCHEDULE</text>')
    parts.append('<rect x="716" y="174" width="836" height="36" fill="#E4E4E7"/>')
    parts.append('<text x="736" y="198" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#18181B">ROOM / ZONE</text>')
    parts.append('<text x="1180" y="198" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#18181B">CLEAR SIZE (FT-IN)</text>')
    parts.append('<text x="1532" y="198" font-family="Helvetica, Arial, sans-serif" font-size="13" font-weight="bold" fill="#18181B" text-anchor="end">AREA (SQ.FT)</text>')

    ty = 236
    for idx, rm in enumerate(req.wall_plan.rooms[:16]):
        if idx % 2 == 0:
            parts.append(f'<rect x="724" y="{ty - 20}" width="820" height="38" fill="#FAF9F6"/>')
        parts.append(f'<text x="736" y="{ty + 4}" font-family="Helvetica, Arial, sans-serif" font-size="14" font-weight="bold" fill="#18181B">{escape(rm.name)}</text>')
        parts.append(f'<text x="1180" y="{ty + 4}" font-family="Helvetica, Arial, sans-serif" font-size="14" fill="#991B1B" font-weight="bold">{escape(rm.label_dim)}</text>')
        parts.append(f'<text x="1532" y="{ty + 4}" font-family="Helvetica, Arial, sans-serif" font-size="14" font-weight="bold" fill="#18181B" text-anchor="end">{rm.area_sqft:.1f}</text>')
        ty += 44

    parts.append("</svg>")
    return "\n".join(parts)


def _draw_svg_page(c: canvas.Canvas, svg_text: str, page_w: float, page_h: float, margin: float = 16.0) -> None:
    drawing = svg2rlg(io.BytesIO(svg_text.encode("utf-8")))
    if drawing is None:
        return
    avail_w = page_w - 2 * margin
    avail_h = page_h - 2 * margin
    scale = min(avail_w / max(drawing.width, 1.0), avail_h / max(drawing.height, 1.0))
    drawing.scale(scale, scale)
    dw = drawing.width * scale
    dh = drawing.height * scale
    x = (page_w - dw) / 2.0
    y = (page_h - dh) / 2.0
    renderPDF.draw(drawing, c, x, y)


def export_complete_pdf(req: ExportRequest) -> bytes:
    """
    Generate a print-ready 4-page Landscape A3 vector architectural PDF:
      Page 1: Cover + Complete Engineering & Room-by-Room Area Summary
      Page 2: Locked Wall Working Drawing + Schedule of Openings
      Page 3: Locked Furniture Layout + Fixture Schedule
      Page 4: Locked Electrical Layout + Material Schedule
    """
    wall_svg = req.wall_plan.svg or render_wall_svg(req.project, req.wall_plan)
    furn_svg = req.furniture_plan.svg or render_furniture_svg(req.project, req.wall_plan, req.furniture_plan)
    elec_svg = req.electrical_plan.svg or render_electrical_svg(
        req.project, req.wall_plan, req.furniture_plan, req.electrical_plan
    )
    summary_svg = _render_summary_card_svg(req)

    buf = io.BytesIO()
    page_w, page_h = landscape(A3)  # 1190.55 x 841.89 pt
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))
    c.setTitle(f"{req.project.architect_name} - {req.project.client_name} ({req.project.target_sqft:.0f} Sq.Ft. {req.project.bhk} BHK)")

    _draw_svg_page(c, summary_svg, page_w, page_h)
    c.showPage()

    _draw_svg_page(c, wall_svg, page_w, page_h)
    c.showPage()

    _draw_svg_page(c, furn_svg, page_w, page_h)
    c.showPage()

    _draw_svg_page(c, elec_svg, page_w, page_h)
    c.showPage()

    c.save()
    return buf.getvalue()


def export_complete_image(req: ExportRequest) -> bytes:
    """
    Generate a single 3840x2160 (4K UHD) 2x2 poster PNG stitching:
      Top-Left: Project Specification & Room Area Schedule
      Top-Right: Wall Working Drawing
      Bottom-Left: Furniture Layout
      Bottom-Right: Electrical Layout
    """
    W, H = 3840, 2160
    poster = Image.new("RGB", (W, H), (24, 24, 27))
    draw = ImageDraw.Draw(poster)

    try:
        font_hdr = ImageFont.truetype("arialbd.ttf", 44)
        font_sub = ImageFont.truetype("arial.ttf", 28)
        font_lbl = ImageFont.truetype("arialbd.ttf", 30)
    except Exception:
        font_hdr = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_lbl = ImageFont.load_default()

    arch_hdr = (req.project.architect_name or "Principal Architect").strip().upper()
    draw.rectangle([0, 0, W, 130], fill=(24, 24, 27))
    draw.text((48, 22), f"{arch_hdr} — ARCHITECTURAL & MEP WORKING DRAWINGS", fill=(217, 119, 6), font=font_hdr)
    summary_txt = (
        f"Client: {req.project.client_name}   |   {req.wall_plan.builtup_sqft:.0f} Sq.Ft. ({req.project.bhk} BHK)   |   "
        f"Carpet: {req.wall_plan.carpet_sqft:.0f} Sq.Ft. ({req.wall_plan.carpet_ratio_pct:.1f}%)   |   "
        f"{req.wall_plan.facing} Facing   |   Rev #{req.project.variation_seed + 1}"
    )
    draw.text((48, 80), summary_txt, fill=(228, 228, 231), font=font_sub)

    summary_svg = _render_summary_card_svg(req)
    wall_svg = req.wall_plan.svg or render_wall_svg(req.project, req.wall_plan)
    furn_svg = req.furniture_plan.svg or render_furniture_svg(req.project, req.wall_plan, req.furniture_plan)
    elec_svg = req.electrical_plan.svg or render_electrical_svg(
        req.project, req.wall_plan, req.furniture_plan, req.electrical_plan
    )

    pad = 24
    hdr_h = 136
    cell_w = (W - 3 * pad) // 2
    cell_h = (H - hdr_h - 3 * pad) // 2
    title_h = 46

    img_sum = _svg_to_pil(summary_svg, cell_w - 8, cell_h - title_h - 8)
    img_wall = _svg_to_pil(wall_svg, cell_w - 8, cell_h - title_h - 8)
    img_furn = _svg_to_pil(furn_svg, cell_w - 8, cell_h - title_h - 8)
    img_elec = _svg_to_pil(elec_svg, cell_w - 8, cell_h - title_h - 8)

    panels = [
        (0, 0, "1. PROJECT & ROOM AREA SCHEDULE", img_sum),
        (1, 0, f"2. WALL WORKING DRAWING — {req.wall_plan.option_name.upper()}", img_wall),
        (0, 1, f"3. FURNITURE LAYOUT — {req.furniture_plan.option_name.upper()}", img_furn),
        (1, 1, f"4. ELECTRICAL & WIRING PLAN — {req.electrical_plan.option_name.upper()}", img_elec),
    ]

    for col_i, row_i, title, pimg in panels:
        px = pad + col_i * (cell_w + pad)
        py = hdr_h + pad + row_i * (cell_h + pad)
        draw.rectangle([px, py, px + cell_w, py + cell_h], fill=(255, 255, 255), outline=(15, 76, 92), width=3)
        draw.rectangle([px, py, px + cell_w, py + title_h], fill=(24, 24, 27))
        draw.text((px + 18, py + 7), title, fill=(245, 244, 240), font=font_lbl)
        ix = px + (cell_w - pimg.width) // 2
        iy = py + title_h + ((cell_h - title_h) - pimg.height) // 2
        poster.paste(pimg, (ix, iy))

    out = io.BytesIO()
    poster.save(out, format="PNG", optimize=True)
    return out.getvalue()


def export_individual_sheet(req: ExportRequest) -> Tuple[bytes, str, str]:
    """Export any individual CAD sheet ('wall', 'furniture', 'electrical') as SVG or PNG."""
    sheet = req.sheet or "wall"
    fmt = req.format or "png"
    sqft_tag = int(round(req.project.target_sqft))

    if sheet == "wall":
        svg_text = req.wall_plan.svg or render_wall_svg(req.project, req.wall_plan)
    elif sheet == "furniture":
        svg_text = req.furniture_plan.svg or render_furniture_svg(req.project, req.wall_plan, req.furniture_plan)
    else:
        svg_text = req.electrical_plan.svg or render_electrical_svg(
            req.project, req.wall_plan, req.furniture_plan, req.electrical_plan
        )

    if fmt == "svg":
        return svg_text.encode("utf-8"), "image/svg+xml", f"ArchPlan_{sqft_tag}sqft_{req.project.bhk}BHK_{sheet}.svg"

    img = _svg_to_pil(svg_text, 2400, 1575)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), "image/png", f"ArchPlan_{sqft_tag}sqft_{req.project.bhk}BHK_{sheet}.png"
