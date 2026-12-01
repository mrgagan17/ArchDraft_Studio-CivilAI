from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional

from .models import (
    ElectricalPlanOption,
    ElectricalPoint,
    FurnitureItem,
    FurniturePlanOption,
    ProjectInput,
    Room,
    WallPlanOption,
    WireRun,
)


def _find_door_sb_pos(room: Room, wall_plan: WallPlanOption) -> tuple[float, float]:
    """Place primary Switchboard (@ HT 4'6\") beside the room's entry door latch."""
    doors = [
        op
        for op in wall_plan.openings
        if op.kind == "door" and (op.room_a == room.id or op.room_b == room.id)
    ]
    if doors:
        d = doors[0]
        if d.orientation == "H":
            sx = min(room.x + room.width - 0.5, max(room.x + 0.5, d.x + d.width_ft / 2.0 + 0.6))
            sy = room.y + 0.35 if abs(d.y - room.y) < 1.0 else room.y + room.height - 0.35
            return round(sx, 3), round(sy, 3)
        else:
            sx = room.x + 0.35 if abs(d.x - room.x) < 1.0 else room.x + room.width - 0.35
            sy = min(room.y + room.height - 0.5, max(room.y + 0.5, d.y + d.width_ft / 2.0 + 0.6))
            return round(sx, 3), round(sy, 3)
    return round(room.x + 0.45, 3), round(room.y + 0.45, 3)


def _bezier_ctrl(x1: float, y1: float, x2: float, y2: float, bow: float = 0.18) -> tuple[float, float]:
    mx = (x1 + x2) / 2.0
    my = (y1 + y2) / 2.0
    dx = x2 - x1
    dy = y2 - y1
    return round(mx - dy * bow, 3), round(my + dx * bow, 3)


def _build_electrical_option(
    wall_plan: WallPlanOption,
    furniture_plan: FurniturePlanOption,
    option_id: str,
    option_name: str,
    tagline: str,
    mode: str,
) -> ElectricalPlanOption:
    points: List[ElectricalPoint] = []
    wires: List[WireRun] = []
    p_seq = 1
    w_seq = 1

    furn_by_room: Dict[str, List[FurnitureItem]] = {}
    for fi in furniture_plan.items:
        furn_by_room.setdefault(fi.room_id, []).append(fi)

    def add_pt(
        room_id: str,
        code: str,
        symbol_type: str,
        label: str,
        x: float,
        y: float,
        height_label: str = "",
        circuit_type: str = "light",
        sb_id: Optional[str] = None,
    ) -> ElectricalPoint:
        nonlocal p_seq
        pt = ElectricalPoint(
            id=f"E{p_seq}",
            room_id=room_id,
            code=code,
            symbol_type=symbol_type,
            label=label,
            x=round(x, 3),
            y=round(y, 3),
            height_label=height_label,
            circuit_type=circuit_type,  # type: ignore[arg-type]
            switchboard_id=sb_id,
        )
        points.append(pt)
        p_seq += 1
        return pt

    def connect(src: ElectricalPoint, dst: ElectricalPoint, color: str, circuit_type: str, bow: float = 0.16) -> None:
        nonlocal w_seq
        cx, cy = _bezier_ctrl(src.x, src.y, dst.x, dst.y, bow)
        wires.append(
            WireRun(
                id=f"W{w_seq}",
                from_id=src.id,
                to_id=dst.id,
                x1=src.x,
                y1=src.y,
                x2=dst.x,
                y2=dst.y,
                cx=cx,
                cy=cy,
                color=color,
                circuit_type=circuit_type,  # type: ignore[arg-type]
            )
        )
        w_seq += 1

    for room in wall_plan.rooms:
        if room.is_open_to_sky:
            continue
        rx, ry, rw, rh = room.x, room.y, room.width, room.height
        cx, cy = rx + rw / 2.0, ry + rh / 2.0
        ritems = furn_by_room.get(room.id, [])

        # Skip dedicated SB inside tiny store/corridor if not needed, else put SB in every room
        sbx, sby = _find_door_sb_pos(room, wall_plan)
        sb = add_pt(room.id, "SB", "switchboard", "SB @ HT 4'6\"", sbx, sby, "@ HT 4'6\"", "light")

        if room.category == "verandah":
            mb = add_pt(room.id, "MB", "meter_board", "METER BOARD", rx + 0.5, ry + 0.5, "@ HT 5'6\"", "power", sb.id)
            bell = add_pt(room.id, "BELL", "bell_push", "BELL PUSH", rx + rw * 0.55, ry + 0.35, "@ HT 4'6\"", "comm", sb.id)
            wb = add_pt(room.id, "WB", "wall_bracket", "PORCH LIGHT", cx, ry + 0.35, "@ HT 7'0\"", "light", sb.id)
            connect(sb, wb, "#DC2626", "light")
            connect(sb, bell, "#CA8A04", "comm")
            if mode in ("heavy_smart", "wfh_tech"):
                cctv = add_pt(room.id, "CCTV", "cctv", "CCTV CAM", rx + rw - 0.5, ry + rh - 0.4, "@ HT 8'6\"", "comm", sb.id)
                connect(sb, cctv, "#CA8A04", "comm")
            continue

        if room.category == "staircase":
            tl = add_pt(room.id, "TL", "tube_light", "STAIR LIGHT", cx, ry + 0.45, "@ HT 7'6\"", "light", sb.id)
            connect(sb, tl, "#DC2626", "light")
            if mode in ("standard_indian", "false_ceiling_ambient", "heavy_smart", "wfh_tech"):
                wb = add_pt(room.id, "WB", "wall_bracket", "2-WAY LANDING", cx, ry + rh - 0.45, "@ HT 7'0\"", "light", sb.id)
                connect(sb, wb, "#DC2626", "light", -0.18)
            continue

        if room.category == "hall":
            cf = add_pt(room.id, "CF", "ceiling_fan", "CF (Dia.=3')", cx, cy, "CEILING", "light", sb.id)
            tl = add_pt(room.id, "TL", "tube_light", "TUBE LIGHT", cx, ry + 0.4, "@ HT 7'6\"", "light", sb.id)
            buzzer = add_pt(room.id, "BUZZER", "buzzer", "BUZZER @ HT 8'0\"", rx + 0.6, ry + 0.5, "@ HT 8'0\"", "comm", sb.id)
            connect(sb, cf, "#DC2626", "light")
            connect(sb, tl, "#DC2626", "light", -0.2)
            connect(sb, buzzer, "#CA8A04", "comm")

            # TV Point near TV Unit if present
            tv = next((it for it in ritems if it.kind == "tv_unit"), None)
            tvx = (tv.x + tv.width / 2.0) if tv else (rx + rw - 0.5)
            tvy = (tv.y + 0.35) if tv else cy
            p5_tv = add_pt(room.id, "P5", "socket_5a", "TV 5A @ HT 2'6\" & 4'6\"", tvx, tvy, "@ HT 2'6\"/4'6\"", "power", sb.id)
            connect(sb, p5_tv, "#16A34A", "power")

            if mode != "budget_essential":
                wb1 = add_pt(room.id, "WB", "wall_bracket", "WALL BRACKET", rx + 0.35, cy, "@ HT 7'0\"", "light", sb.id)
                wb2 = add_pt(room.id, "WB", "wall_bracket", "WALL BRACKET", rx + rw - 0.35, cy, "@ HT 7'0\"", "light", sb.id)
                connect(sb, wb1, "#DC2626", "light")
                connect(sb, wb2, "#DC2626", "light", -0.15)
                p5_sofa = add_pt(room.id, "P5", "socket_5a", "5A CHARGING", rx + 0.5, ry + rh - 0.5, "@ HT 2'0\"", "power", sb.id)
                connect(sb, p5_sofa, "#16A34A", "power")

            if mode == "false_ceiling_ambient":
                for sx, sy in [(rx + rw * 0.25, ry + rh * 0.25), (rx + rw * 0.75, ry + rh * 0.25), (rx + rw * 0.25, ry + rh * 0.75), (rx + rw * 0.75, ry + rh * 0.75)]:
                    led = add_pt(room.id, "LED", "led_spot", "COVE / LED SPOT", sx, sy, "FALSE CEILING", "light", sb.id)
                    connect(sb, led, "#DC2626", "light", 0.12)

            if mode in ("heavy_smart", "wfh_tech"):
                ac_in = add_pt(room.id, "AC_IN", "ac_indoor", "SPLIT AC 16A", rx + rw * 0.75, ry + 0.4, "@ HT 7'6\"", "ac_ups", sb.id)
                ac_out = add_pt(room.id, "AC_OUT", "ac_outdoor", "AC OUTDOOR", rx + rw - 0.2, ry + 0.2, "EXT WALL", "ac_ups", sb.id)
                wifi = add_pt(room.id, "WIFI", "wifi_router", "WI-FI ROUTER", rx + 0.6, ry + rh * 0.7, "@ HT 7'0\"", "comm", sb.id)
                ups = add_pt(room.id, "UPS", "ups_point", "INVERTER / UPS", rx + 0.5, ry + rh - 0.4, "@ HT 4'6\"", "ac_ups", sb.id)
                connect(sb, ac_in, "#CA8A04", "ac_ups")
                connect(ac_in, ac_out, "#CA8A04", "ac_ups", 0.1)
                connect(sb, wifi, "#CA8A04", "comm")
                connect(sb, ups, "#16A34A", "ac_ups")

            if mode == "wfh_tech":
                desk = next((it for it in ritems if it.kind == "study_desk"), None)
                dx = (desk.x + desk.width / 2.0) if desk else (rx + 1.5)
                dy = (desk.y + desk.height / 2.0) if desk else (ry + rh - 1.0)
                ups_desk = add_pt(room.id, "USB5A", "usb_cluster", "DESK UPS + USB 5A", dx, dy, "@ HT 2'6\"", "ac_ups", sb.id)
                ht = add_pt(room.id, "P5", "socket_5a", "HOME THEATER 5A", tvx + 0.9, tvy, "@ HT 2'0\"", "power", sb.id)
                connect(sb, ups_desk, "#CA8A04", "ac_ups")
                connect(sb, ht, "#16A34A", "power")

        elif room.category == "dining":
            cf = add_pt(room.id, "CF", "ceiling_fan", "CF (Dia.=3')", cx, cy, "CEILING", "light", sb.id)
            tl = add_pt(room.id, "TL", "tube_light", "TUBE LIGHT", cx, ry + 0.4, "@ HT 7'6\"", "light", sb.id)
            connect(sb, cf, "#DC2626", "light")
            connect(sb, tl, "#DC2626", "light", -0.18)
            if mode != "budget_essential":
                wb = add_pt(room.id, "WB", "wall_bracket", "DINING SCONCE", rx + rw - 0.4, cy, "@ HT 7'0\"", "light", sb.id)
                p5 = add_pt(room.id, "P5", "socket_5a", "5A POINT", rx + rw - 0.4, ry + rh - 0.4, "@ HT 4'6\"", "power", sb.id)
                connect(sb, wb, "#DC2626", "light")
                connect(sb, p5, "#16A34A", "power")
            if mode == "false_ceiling_ambient":
                for sx in (rx + rw * 0.28, rx + rw * 0.72):
                    led = add_pt(room.id, "LED", "led_spot", "RECESSED LED", sx, cy, "FALSE CEILING", "light", sb.id)
                    connect(sb, led, "#DC2626", "light", 0.14)

        elif room.category in ("master_bedroom", "bedroom"):
            cf = add_pt(room.id, "CF", "ceiling_fan", "CF (Dia.=3')", cx, cy, "CEILING", "light", sb.id)
            tl = add_pt(room.id, "TL", "tube_light", "TUBE LIGHT", cx, ry + 0.4, "@ HT 7'6\"", "light", sb.id)
            connect(sb, cf, "#DC2626", "light")
            connect(sb, tl, "#DC2626", "light", -0.2)

            bed = next((it for it in ritems if it.kind in ("bed_king", "bed_queen")), None)
            bx = (bed.x + bed.width / 2.0) if bed else cx
            by = (bed.y + 0.4) if bed else (ry + 0.6)
            p5_b1 = add_pt(room.id, "P5", "socket_5a", "BEDSIDE 5A", max(rx + 0.4, bx - 2.6), by, "@ HT 2'0\"", "power", sb.id)
            connect(sb, p5_b1, "#16A34A", "power")

            if mode != "budget_essential":
                wb = add_pt(room.id, "WB", "wall_bracket", "WALL BRACKET", rx + rw - 0.4, cy, "@ HT 7'0\"", "light", sb.id)
                connect(sb, wb, "#DC2626", "light")
                if room.category == "master_bedroom" or mode in ("heavy_smart", "wfh_tech", "false_ceiling_ambient"):
                    ac_in = add_pt(room.id, "AC_IN", "ac_indoor", "AC INDOOR 16A", rx + rw * 0.75, ry + 0.4, "@ HT 7'6\"", "ac_ups", sb.id)
                    ac_out = add_pt(room.id, "AC_OUT", "ac_outdoor", "AC OUTDOOR", rx + rw - 0.25, ry + 0.25, "EXT WALL", "ac_ups", sb.id)
                    connect(sb, ac_in, "#CA8A04", "ac_ups")
                    connect(ac_in, ac_out, "#CA8A04", "ac_ups", 0.1)

            if mode == "false_ceiling_ambient":
                sb2 = add_pt(room.id, "SB", "switchboard_2way", "2-WAY BEDSIDE SB", min(rx + rw - 0.4, bx + 2.6), by, "@ HT 2'0\"", "light", sb.id)
                led1 = add_pt(room.id, "LED", "led_spot", "LED COVE", rx + rw * 0.25, ry + rh * 0.25, "FALSE CEILING", "light", sb.id)
                led2 = add_pt(room.id, "LED", "led_spot", "LED COVE", rx + rw * 0.75, ry + rh * 0.75, "FALSE CEILING", "light", sb.id)
                connect(sb, sb2, "#DC2626", "light", 0.15)
                connect(sb, led1, "#DC2626", "light")
                connect(sb, led2, "#DC2626", "light")

            if mode == "wfh_tech":
                p5_b2 = add_pt(room.id, "USB5A", "usb_cluster", "DUAL BEDSIDE USB/5A", min(rx + rw - 0.4, bx + 2.6), by, "@ HT 2'0\"", "ac_ups", sb.id)
                connect(sb, p5_b2, "#CA8A04", "ac_ups")
                desk = next((it for it in ritems if it.kind == "study_desk"), None)
                dx = (desk.x + desk.width / 2.0) if desk else (rx + 1.0)
                dy = (desk.y + desk.height / 2.0) if desk else (ry + rh - 0.6)
                ups_d = add_pt(room.id, "UPS", "ups_point", "DESK UPS CLUSTER", dx, dy, "@ HT 2'6\"", "ac_ups", sb.id)
                connect(sb, ups_d, "#CA8A04", "ac_ups")

        elif room.category == "kitchen":
            tl = add_pt(room.id, "TL", "tube_light", "KITCHEN TUBE", cx, cy, "@ HT 7'6\"", "light", sb.id)
            chim = add_pt(room.id, "CHIMNEY", "socket_16a", "CHIMNEY @ HT 7'6\"", rx + rw * 0.35, ry + 0.45, "@ HT 7'6\"", "power", sb.id)
            fr = next((it for it in ritems if it.kind == "fridge"), None)
            fx = (fr.x + fr.width / 2.0) if fr else (rx + rw - 0.6)
            fy = (fr.y + 0.4) if fr else (ry + rh - 0.6)
            p16_fr = add_pt(room.id, "P16", "socket_16a", "FRIDGE 16A", fx, fy, "@ HT 4'6\"", "power", sb.id)
            p5_mix = add_pt(room.id, "P5", "socket_5a", "MIXER / AQUAGUARD 5A", rx + rw * 0.65, ry + 0.45, "@ HT 4'6\"", "power", sb.id)
            connect(sb, tl, "#DC2626", "light")
            connect(sb, chim, "#16A34A", "power")
            connect(sb, p16_fr, "#16A34A", "power", -0.15)
            connect(sb, p5_mix, "#16A34A", "power")
            if mode != "budget_essential":
                exh = add_pt(room.id, "EXHAUST", "exhaust_fan", "EXHAUST FAN", rx + rw - 0.45, ry + 0.45, "@ HT 7'6\"", "light", sb.id)
                p5_flt = add_pt(room.id, "P5", "socket_5a", "WATER FILTER 5A", rx + rw * 0.78, ry + 0.45, "@ HT 5'6\"", "power", sb.id)
                connect(sb, exh, "#DC2626", "light")
                connect(sb, p5_flt, "#16A34A", "power")
            if mode in ("heavy_smart", "wfh_tech"):
                mw = add_pt(room.id, "P16", "socket_16a", "OVEN / DISHWASHER 16A", rx + 0.5, ry + 0.45, "@ HT 4'6\"", "power", sb.id)
                connect(sb, mw, "#16A34A", "power")

        elif room.category == "utility":
            tl = add_pt(room.id, "TL", "tube_light", "UTILITY LIGHT", cx, ry + 0.4, "@ HT 7'6\"", "light", sb.id)
            wm = add_pt(room.id, "P16", "socket_16a", "WASHING MACHINE 16A", cx, cy, "@ HT 4'6\"", "power", sb.id)
            connect(sb, tl, "#DC2626", "light")
            connect(sb, wm, "#16A34A", "power")

        elif room.category == "bath":
            wb = add_pt(room.id, "WB", "wall_bracket", "BATH BULB / MIRROR", cx, ry + 0.35, "@ HT 7'0\"", "light", sb.id)
            exh = add_pt(room.id, "EXHAUST", "exhaust_fan", "EXHAUST FAN", rx + rw - 0.4, ry + 0.4, "@ HT 7'6\"", "light", sb.id)
            gey = add_pt(room.id, "GEYSER", "socket_16a", "GEYSER 16A", rx + 0.45, ry + rh - 0.45, "@ HT 6'6\"", "power", sb.id)
            connect(sb, wb, "#DC2626", "light")
            connect(sb, exh, "#DC2626", "light", -0.15)
            connect(sb, gey, "#16A34A", "power")

        elif room.category in ("pooja", "store", "corridor"):
            wb = add_pt(room.id, "WB", "wall_bracket", f"{room.name.upper()} LIGHT", cx, cy, "@ HT 7'0\"", "light", sb.id)
            connect(sb, wb, "#DC2626", "light")

    counts = dict(Counter(p.code for p in points))
    kw_map = {
        "CF": 0.075,
        "TL": 0.04,
        "WB": 0.02,
        "LED": 0.015,
        "P5": 0.2,
        "USB5A": 0.2,
        "P16": 1.5,
        "CHIMNEY": 0.3,
        "GEYSER": 2.0,
        "AC_IN": 1.8,
        "UPS": 0.8,
        "EXHAUST": 0.05,
        "WIFI": 0.02,
        "CCTV": 0.03,
    }
    est_kw = round(sum(kw_map.get(p.code, 0.05) for p in points), 2)

    return ElectricalPlanOption(
        option_id=option_id,
        option_name=option_name,
        tagline=tagline,
        points=points,
        wires=wires,
        counts_by_code=counts,
        total_points=len(points),
        estimated_load_kw=est_kw,
        svg="",
    )


def generate_electrical_options(
    project: ProjectInput,
    wall_plan: WallPlanOption,
    furniture_plan: FurniturePlanOption,
) -> List[ElectricalPlanOption]:
    """Generate 5 distinct Electrical Layout Options locked to Wall + Furniture plans."""
    specs = [
        ("budget_essential", "Budget / Essential", "1 fan + 1 tube light per room, essential 5A/16A points, lowest wiring cost.", "budget_essential"),
        ("standard_indian", "Standard Indian Residential", "Balanced fans (Dia.=3'), SBs @ 4'6\", Chimney @ 7'6\", Geyser, Fridge, WM, TV & Bell/Buzzer.", "standard_indian"),
        ("false_ceiling_ambient", "False Ceiling / Ambient Lighting", "Recessed LED spotlights/cove points in Hall & Dining, sconces & 2-way bedroom switches.", "false_ceiling_ambient"),
        ("heavy_smart", "Heavy Appliance & Smart Home", "AC points in Hall + all Bedrooms, Dishwasher/Oven 16A, Inverter/UPS, Wi-Fi & CCTV.", "heavy_smart"),
        ("wfh_tech", "WFH & Tech-Optimized", "Dedicated desk UPS socket clusters, dual bedside USB/5A points & home-theater wiring.", "wfh_tech"),
    ]
    return [_build_electrical_option(wall_plan, furniture_plan, oid, name, tag, mode) for oid, name, tag, mode in specs]
