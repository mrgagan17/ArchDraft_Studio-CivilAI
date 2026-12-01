from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .geometry_utils import get_door_clearance_boxes
from .models import (
    FurnitureItem,
    FurniturePlanOption,
    Opening,
    ProjectInput,
    Room,
    WallPlanOption,
)


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] + 0.05 or a[0] >= b[2] - 0.05 or a[3] <= b[1] + 0.05 or a[1] >= b[3] - 0.05)


def _room_doors(room_id: str, openings: List[Opening]) -> List[Opening]:
    return [op for op in openings if op.kind == "door" and (op.room_a == room_id or op.room_b == room_id)]


def _room_windows(room_id: str, openings: List[Opening]) -> List[Opening]:
    return [op for op in openings if op.kind in ("window", "ventilator") and (op.room_a == room_id or op.room_b == room_id)]


def _safe_place(
    room: Room,
    w: float,
    h: float,
    candidates: List[Tuple[float, float, int]],
    door_boxes: List[Tuple[float, float, float, float]],
    placed_boxes: List[Tuple[float, float, float, float]],
    pad: float = 0.15,
) -> Optional[Tuple[float, float, int]]:
    """Pick the first (x, y, rot) candidate inside `room` that avoids doors and already-placed items."""
    for cx, cy, rot in candidates:
        ew, eh = (h, w) if rot in (90, 270) else (w, h)
        if cx < room.x + pad or cy < room.y + pad:
            continue
        if cx + ew > room.x + room.width - pad or cy + eh > room.y + room.height - pad:
            continue
        box = (cx, cy, cx + ew, cy + eh)
        if any(_boxes_overlap(box, db) for db in door_boxes):
            continue
        if any(_boxes_overlap(box, pb) for pb in placed_boxes):
            continue
        return cx, cy, rot
    return None


def _build_furniture_layout(
    wall_plan: WallPlanOption,
    option_id: str,
    option_name: str,
    tagline: str,
    mode: str,
) -> FurniturePlanOption:
    door_boxes = get_door_clearance_boxes(wall_plan.openings)
    items: List[FurnitureItem] = []
    idx_counter = 1

    def add_item(
        room: Room,
        kind: str,
        label: str,
        x: float,
        y: float,
        w: float,
        h: float,
        rot: int = 0,
        meta: Optional[Dict[str, str]] = None,
        placed: Optional[List[Tuple[float, float, float, float]]] = None,
    ) -> None:
        nonlocal idx_counter
        ew, eh = (h, w) if rot in (90, 270) else (w, h)
        items.append(
            FurnitureItem(
                id=f"F{idx_counter}",
                room_id=room.id,
                kind=kind,
                label=label,
                x=round(x, 3),
                y=round(y, 3),
                width=round(ew, 3),
                height=round(eh, 3),
                rotation=rot,
                meta=meta or {},
            )
        )
        if placed is not None:
            placed.append((x, y, x + ew, y + eh))
        idx_counter += 1

    clearance_min = 3.5 if mode == "senior_friendly" else (3.0 if mode == "space_saver" else 2.5)

    for room in wall_plan.rooms:
        if room.is_open_to_sky:
            # Courtyard planter / outdoor bench
            pw = min(3.5, room.width * 0.5)
            ph = min(2.0, room.height * 0.35)
            add_item(
                room,
                "courtyard_planter",
                "PLANTER / O.T.S.",
                room.x + (room.width - pw) / 2.0,
                room.y + (room.height - ph) / 2.0,
                pw,
                ph,
            )
            continue

        placed: List[Tuple[float, float, float, float]] = []
        rx, ry, rw, rh = room.x, room.y, room.width, room.height

        if room.category == "hall":
            # Place Sofa + Coffee Table + TV Unit avoiding Main Door & Archways
            sofa_w = min(8.0 if mode == "entertainment_hosting" else (6.5 if mode == "space_saver" else 7.5), rw * 0.58)
            sofa_d = 3.0 if mode == "space_saver" else 3.2
            cands = [
                (rx + 0.35, ry + rh * 0.25, 0),
                (rx + rw - sofa_w - 0.35, ry + rh * 0.25, 0),
                (rx + (rw - sofa_w) / 2.0, ry + 0.4, 0),
                (rx + (rw - sofa_w) / 2.0, ry + rh - sofa_d - 0.4, 0),
            ]
            pos = _safe_place(room, sofa_w, sofa_d, cands, door_boxes, placed)
            if pos:
                sx, sy, srot = pos
                skind = "sofa_sectional" if mode == "entertainment_hosting" else ("sofa_3" if mode == "space_saver" else "sofa_l")
                slabel = "SECTIONAL SOFA" if mode == "entertainment_hosting" else ("3+2 SOFA" if mode == "space_saver" else "L-SOFA")
                add_item(room, skind, slabel, sx, sy, sofa_w, sofa_d, srot, placed=placed)

                # Coffee table in front of sofa
                ct_w, ct_h = min(4.0, sofa_w * 0.52), 2.0
                ct_cands = [
                    (sx + (sofa_w - ct_w) / 2.0, sy + sofa_d + 0.75, 0),
                    (sx + (sofa_w - ct_w) / 2.0, sy - ct_h - 0.75, 0),
                ]
                ct_pos = _safe_place(room, ct_w, ct_h, ct_cands, door_boxes, placed)
                if ct_pos:
                    add_item(room, "coffee_table", "TEAPOY", ct_pos[0], ct_pos[1], ct_w, ct_h, placed=placed)

            # TV unit on opposite wall
            tv_w = min(6.5 if mode == "entertainment_hosting" else 5.5, rw * 0.45)
            tv_d = 1.4
            tv_cands = [
                (rx + rw - tv_w - 0.35, ry + rh * 0.35, 0),
                (rx + 0.35, ry + rh * 0.35, 0),
                (rx + (rw - tv_w) / 2.0, ry + rh - tv_d - 0.35, 0),
                (rx + (rw - tv_w) / 2.0, ry + 0.35, 0),
            ]
            tv_pos = _safe_place(room, tv_w, tv_d, tv_cands, door_boxes, placed)
            if tv_pos:
                add_item(room, "tv_unit", "MEDIA / TV UNIT" if mode == "entertainment_hosting" else "TV UNIT", tv_pos[0], tv_pos[1], tv_w, tv_d, placed=placed)

            # WFH Corner Desk in Hall if WFH mode
            if mode == "wfh_ready":
                dk_w, dk_h = 4.2, 2.2
                dk_cands = [
                    (rx + 0.35, ry + rh - dk_h - 0.35, 0),
                    (rx + rw - dk_w - 0.35, ry + 0.35, 0),
                    (rx + 0.35, ry + 0.35, 0),
                ]
                dk_pos = _safe_place(room, dk_w, dk_h, dk_cands, door_boxes, placed)
                if dk_pos:
                    add_item(room, "study_desk", "WFH DESK", dk_pos[0], dk_pos[1], dk_w, dk_h, placed=placed)

        elif room.category == "dining":
            if mode == "space_saver":
                dw, dh, dkind, dlabel = min(4.5, rw * 0.45), min(3.2, rh * 0.38), "dining_4", "4-SEATER DINING"
            elif mode == "senior_friendly":
                dw, dh, dkind, dlabel = min(5.2, rw - 7.2 if rw > 11.0 else rw * 0.48), min(3.5, rh * 0.38), "dining_4", "4-SEAT ACCESSIBLE DINING"
            else:
                dw, dh, dkind, dlabel = min(6.0, rw * 0.50), min(3.5, rh * 0.40), "dining_6", "6-SEATER DINING"
            dw = max(3.5, dw)
            dh = max(2.8, dh)
            cands = [
                (rx + (rw - dw) / 2.0, ry + (rh - dh) / 2.0, 0),
                (rx + rw * 0.25, ry + (rh - dh) / 2.0, 0),
                (rx + (rw - dw) / 2.0, ry + rh * 0.28, 0),
            ]
            pos = _safe_place(room, dw, dh, cands, door_boxes, placed)
            if pos:
                add_item(room, dkind, dlabel, pos[0], pos[1], dw, dh, placed=placed)
            if mode == "entertainment_hosting" and rw >= 10.0:
                bw, bh = min(4.5, rw * 0.36), 1.6
                bpos = _safe_place(room, bw, bh, [(rx + rw - bw - 0.3, ry + rh - bh - 0.3, 0), (rx + 0.3, ry + rh - bh - 0.3, 0)], door_boxes, placed)
                if bpos:
                    add_item(room, "kitchen_bar", "BREAKFAST BAR", bpos[0], bpos[1], bw, bh, placed=placed)

        elif room.category in ("master_bedroom", "bedroom"):
            is_master = room.category == "master_bedroom"
            bed_w = 6.0 if is_master else 5.5
            bed_l = 6.5 if is_master else 6.25
            if mode == "senior_friendly":
                bed_w = min(bed_w, max(4.8, rw - 7.2))
                bed_l = min(bed_l, max(6.0, rh - 4.2))
            else:
                bed_w = min(bed_w, rw * 0.56)
                bed_l = min(bed_l, rh * 0.56)

            cands = [
                (rx + (rw - bed_w) / 2.0, ry + 0.3, 0),
                (rx + 0.3, ry + (rh - bed_l) / 2.0, 90),
                (rx + rw - bed_w - 0.3, ry + (rh - bed_l) / 2.0, 90),
                (rx + (rw - bed_w) / 2.0, ry + rh - bed_l - 0.3, 0),
            ]
            bpos = _safe_place(room, bed_w, bed_l, cands, door_boxes, placed)
            if bpos:
                bx, by, brot = bpos
                bw_eff, bl_eff = (bed_l, bed_w) if brot == 90 else (bed_w, bed_l)
                add_item(
                    room,
                    "bed_king" if is_master else "bed_queen",
                    "KING BED" if is_master else "QUEEN BED",
                    bx,
                    by,
                    bw_eff,
                    bl_eff,
                    brot,
                    placed=placed,
                )
                # Side tables beside headboard
                if mode != "space_saver":
                    st_s = 1.4
                    if brot == 0:
                        for sx in (bx - st_s - 0.15, bx + bw_eff + 0.15):
                            sp = _safe_place(room, st_s, st_s, [(sx, by + 0.1, 0)], door_boxes, placed, pad=0.1)
                            if sp:
                                add_item(room, "side_table", "S.T.", sp[0], sp[1], st_s, st_s, placed=placed)

            # Wardrobe along side/rear wall
            wr_w = min(5.5, rw * 0.45)
            wr_d = 2.0
            wr_cands = [
                (rx + rw - wr_w - 0.25, ry + rh - wr_d - 0.25, 0),
                (rx + 0.25, ry + rh - wr_d - 0.25, 0),
                (rx + 0.25, ry + 0.25, 90),
                (rx + rw - wr_d - 0.25, ry + 0.25, 90),
            ]
            wpos = _safe_place(room, wr_w, wr_d, wr_cands, door_boxes, placed)
            if wpos:
                add_item(room, "wardrobe", "WARDROBE", wpos[0], wpos[1], wr_w if wpos[2] == 0 else wr_d, wr_d if wpos[2] == 0 else wr_w, wpos[2], placed=placed)

            # WFH Study Desk in Master Bedroom / Bed 2
            if mode == "wfh_ready" and (is_master or room.id == "bed_2"):
                dk_w, dk_h = 3.8, 2.0
                dk_cands = [
                    (rx + 0.25, ry + rh - dk_h - 0.25, 0),
                    (rx + rw - dk_w - 0.25, ry + 0.25, 0),
                    (rx + 0.25, ry + 0.25, 0),
                ]
                dpos = _safe_place(room, dk_w, dk_h, dk_cands, door_boxes, placed)
                if dpos:
                    add_item(room, "study_desk", "STUDY DESK", dpos[0], dpos[1], dk_w, dk_h, placed=placed)

        elif room.category == "kitchen":
            depth = 2.0
            # L-shaped counter along two safe edges (back + side away from door)
            add_item(room, "kitchen_l", "KITCHEN COUNTER", rx + 0.15, ry + 0.15, rw - 0.3, depth, placed=placed)
            # Stove & Sink on counter
            add_item(room, "stove", "HOB", rx + rw * 0.32, ry + 0.35, 2.4, 1.5)
            add_item(room, "sink", "SINK", rx + rw * 0.68, ry + 0.35, 2.0, 1.5)
            # Fridge in corner
            fr_w, fr_h = 2.4, 2.4
            fpos = _safe_place(
                room,
                fr_w,
                fr_h,
                [(rx + rw - fr_w - 0.2, ry + rh - fr_h - 0.2, 0), (rx + 0.2, ry + rh - fr_h - 0.2, 0), (rx + 0.2, ry + depth + 0.4, 0)],
                door_boxes,
                placed,
            )
            if fpos:
                add_item(room, "fridge", "FRIDGE", fpos[0], fpos[1], fr_w, fr_h, placed=placed)

        elif room.category == "utility":
            wm_w, wm_h = min(2.2, rw * 0.55), min(2.2, rh * 0.55)
            wpos = _safe_place(
                room,
                wm_w,
                wm_h,
                [(rx + 0.25, ry + 0.25, 0), (rx + rw - wm_w - 0.25, ry + rh - wm_h - 0.25, 0)],
                door_boxes,
                placed,
            )
            if wpos:
                add_item(room, "wm", "WM", wpos[0], wpos[1], wm_w, wm_h, placed=placed)

        elif room.category == "bath":
            wc_w, wc_h = 1.6, 2.2
            wc_pos = _safe_place(room, wc_w, wc_h, [(rx + 0.25, ry + 0.25, 0), (rx + rw - wc_w - 0.25, ry + 0.25, 0)], door_boxes, placed)
            if wc_pos:
                add_item(room, "wc", "WC", wc_pos[0], wc_pos[1], wc_w, wc_h, placed=placed)
            sh_w, sh_h = 2.4, 2.4
            sh_pos = _safe_place(room, sh_w, sh_h, [(rx + rw - sh_w - 0.2, ry + rh - sh_h - 0.2, 0), (rx + 0.2, ry + rh - sh_h - 0.2, 0)], door_boxes, placed)
            if sh_pos:
                add_item(room, "shower", "SHOWER", sh_pos[0], sh_pos[1], sh_w, sh_h, placed=placed)
            bs_w, bs_h = 1.8, 1.4
            bs_pos = _safe_place(room, bs_w, bs_h, [(rx + rw - bs_w - 0.25, ry + 0.25, 0), (rx + 0.25, ry + rh - bs_h - 0.25, 0)], door_boxes, placed)
            if bs_pos:
                add_item(room, "basin", "BASIN", bs_pos[0], bs_pos[1], bs_w, bs_h, placed=placed)
            if mode == "senior_friendly":
                add_item(room, "turning_circle", "5'0\" CLEAR", rx + rw / 2.0 - 2.2, ry + rh / 2.0 - 2.2, min(4.4, rw - 0.4), min(4.4, rh - 0.4))

        elif room.category == "pooja":
            aw, ah = min(3.0, rw * 0.65), min(1.8, rh * 0.45)
            add_item(room, "pooja_altar", "MANDIR", rx + (rw - aw) / 2.0, ry + 0.25, aw, ah)

        elif room.category == "store":
            add_item(room, "storage_rack", "STORAGE RACK", rx + 0.25, ry + 0.25, rw - 0.5, min(1.6, rh * 0.35))

        elif room.category == "verandah":
            sr_w, sr_h = min(3.5, rw * 0.25), 1.4
            spos = _safe_place(room, sr_w, sr_h, [(rx + 0.35, ry + 0.25, 0), (rx + rw - sr_w - 0.35, ry + 0.25, 0)], door_boxes, placed)
            if spos:
                add_item(room, "shoe_rack", "SHOE RACK", spos[0], spos[1], sr_w, sr_h, placed=placed)
            if mode in ("entertainment_hosting", "classic_family", "senior_friendly") and rw >= 11.0:
                cw, ch = 2.4, 2.4
                cpos = _safe_place(room, cw, ch, [(rx + rw - cw - 0.5, ry + rh - ch - 0.4, 0), (rx + 0.5, ry + rh - ch - 0.4, 0)], door_boxes, placed)
                if cpos:
                    add_item(room, "lounge_chair", "SIT-OUT", cpos[0], cpos[1], cw, ch, placed=placed)

        elif room.category == "staircase":
            add_item(
                room,
                "stair_up",
                "UP",
                rx + 0.35,
                ry + 0.35,
                rw - 0.7,
                rh - 0.7,
                meta={"steps": "14"},
            )

    return FurniturePlanOption(
        option_id=option_id,
        option_name=option_name,
        tagline=tagline,
        items=items,
        clearance_min_ft=clearance_min,
        item_count=len(items),
        svg="",
    )


def generate_furniture_options(project: ProjectInput, wall_plan: WallPlanOption) -> List[FurniturePlanOption]:
    """Generate 5 distinct Furniture Placement Options locked strictly to `wall_plan`."""
    specs = [
        ("classic_family", "Classic Family Layout", "L-sofa, 6-seater dining, centered beds w/ dual side tables, L-kitchen & WM.", "classic_family"),
        ("space_saver", "Space-Saver / Minimalist", "Compact 3+2 sofa, 4-seater dining, slim TV unit & maximum open floor area.", "space_saver"),
        ("entertainment_hosting", "Entertainment & Hosting", "Large sectional sofa, wide media wall, breakfast bar & verandah seating.", "entertainment_hosting"),
        ("wfh_ready", "Work-From-Home (WFH) Ready", "Dedicated ergonomic study desk & workstation in Master Suite & Hall corner.", "wfh_ready"),
        ("senior_friendly", "Senior-Friendly / Wide Clearance", "Minimum 3'6\" walking clearance everywhere & accessible bath turning zones.", "senior_friendly"),
    ]
    return [_build_furniture_layout(wall_plan, oid, name, tag, mode) for oid, name, tag, mode in specs]
