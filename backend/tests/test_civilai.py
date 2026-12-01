from __future__ import annotations

import io
import sys
import uuid
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.floorplan_solver import generate_wall_options
from app.main import app
from app.models import ProjectInput
from app.svg_wall import render_wall_svg


client = TestClient(app)


def _auth_headers() -> dict:
    email = f"engineer_{uuid.uuid4().hex[:8]}@civilai.test"
    res = client.post(
        "/api/auth/signup",
        json={"full_name": "Er. Aarav Verma", "email": email, "password": "securepassword123"},
    )
    assert res.status_code == 200
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("bhk", [3, 2])
@pytest.mark.parametrize("facing", ["East", "North"])
def test_1500_sqft_all_5_wall_options(bhk: int, facing: str) -> None:
    project = ProjectInput(
        target_sqft=1500,
        bhk=bhk,
        facing=facing,  # type: ignore[arg-type]
        client_name="Test Client",
    )
    options = generate_wall_options(project)
    assert len(options) == 5

    option_ids = {o.option_id for o in options}
    assert option_ids == {
        "vastu_balanced",
        "open_modern",
        "privacy_wing",
        "courtyard_vent",
        "compact_luxury",
    }

    for opt in options:
        assert abs((opt.outer_width * opt.outer_length) - 1500.0) <= 1500.0 * 0.01
        assert opt.validation.within_1_percent is True
        assert opt.validation.overlap_count == 0
        polys = [box(r.x, r.y, r.x + r.width, r.y + r.height) for r in opt.rooms]
        for i in range(len(polys)):
            for j in range(i + 1, len(polys)):
                assert not polys[i].intersects(polys[j]), f"Overlap in {opt.option_id}"
        assert opt.validation.unconnected_rooms == []
        assert opt.validation.dim_chains_exact is True
        for ch in opt.dimension_chains:
            expected = opt.outer_width if ch.side in ("top", "bottom") else opt.outer_length
            assert abs(sum(s.value_ft for s in ch.segments) - expected) < 1e-2

        rooms_by_cat = {r.category: r for r in opt.rooms}
        assert "hall" in rooms_by_cat
        assert "kitchen" in rooms_by_cat
        assert "dining" in rooms_by_cat
        assert "master_bedroom" in rooms_by_cat
        mb = rooms_by_cat["master_bedroom"]
        assert min(mb.width, mb.height) >= 10.5 and max(mb.width, mb.height) >= 11.5

        svg = render_wall_svg(project, opt)
        assert "<svg" in svg
        assert "SCHEDULE OF OPENINGS" in svg


def test_auth_protection_variation_seeds_and_exports() -> None:
    project = ProjectInput(
        target_sqft=1500,
        bhk=3,
        facing="East",
        client_name="Mr. Aarav Verma",
        architect_name="Er. Mahesh Kumar",
        variation_seed=0,
    )

    # Unauthenticated access must fail with 401
    unauth = client.post("/api/generate-wall-options", json=project.model_dump())
    assert unauth.status_code == 401

    headers = _auth_headers()
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Er. Aarav Verma"

    # Seed 0 vs Seed 1 produces different designs
    r1_s0 = client.post("/api/generate-wall-options", json=project.model_dump(), headers=headers)
    assert r1_s0.status_code == 200
    opts_s0 = r1_s0.json()["options"]

    r1_s1 = client.post(
        "/api/generate-wall-options",
        json={**project.model_dump(), "variation_seed": 1},
        headers=headers,
    )
    assert r1_s1.status_code == 200
    opts_s1 = r1_s1.json()["options"]

    sig0 = [(o["outer_width"], o["outer_length"], o["rooms"][0]["x"]) for o in opts_s0]
    sig1 = [(o["outer_width"], o["outer_length"], o["rooms"][0]["x"]) for o in opts_s1]
    assert sig0 != sig1

    chosen_wall = opts_s0[0]

    # Step 2: Furniture
    r2 = client.post(
        "/api/generate-furniture-options",
        json={"project": project.model_dump(), "wall_plan": chosen_wall},
        headers=headers,
    )
    assert r2.status_code == 200
    furn_opts = r2.json()["options"]
    assert len(furn_opts) == 5
    chosen_furn = furn_opts[0]

    # Step 3: Electrical
    r3 = client.post(
        "/api/generate-electrical-options",
        json={"project": project.model_dump(), "wall_plan": chosen_wall, "furniture_plan": chosen_furn},
        headers=headers,
    )
    assert r3.status_code == 200
    elec_opts = r3.json()["options"]
    assert len(elec_opts) == 5
    chosen_elec = elec_opts[1]

    # Step 4: Export 4-page PDF (Cover Summary + 3 CAD sheets, no 3D exterior)
    export_payload = {
        "project": project.model_dump(),
        "wall_plan": chosen_wall,
        "furniture_plan": chosen_furn,
        "electrical_plan": chosen_elec,
    }
    r_pdf = client.post("/api/export/pdf", json=export_payload, headers=headers)
    assert r_pdf.status_code == 200
    assert "ArchPlan_1500sqft_3BHK_Complete_Design.pdf" in r_pdf.headers["content-disposition"]
    doc = fitz.open(stream=r_pdf.content, filetype="pdf")
    assert doc.page_count == 4
    page1_text = doc[0].get_text()
    assert "ER. MAHESH KUMAR" in page1_text.upper()
    assert "AARAV VERMA" in page1_text.upper()
    doc.close()

    # Step 4: Export 4K PNG
    r_img = client.post("/api/export/image", json=export_payload, headers=headers)
    assert r_img.status_code == 200
    img = Image.open(io.BytesIO(r_img.content))
    assert img.size == (3840, 2160)

    # Individual sheet SVG & PNG
    r_sheet = client.post("/api/export/sheet", json={**export_payload, "sheet": "wall", "format": "svg"}, headers=headers)
    assert r_sheet.status_code == 200
    assert b"<svg" in r_sheet.content

    # Saved Design History CRUD (per-user persistence)
    save_res = client.post(
        "/api/designs",
        json={
            "title": "1500 Sq.Ft. 3 BHK • Classic Vastu Balanced",
            "target_sqft": 1500,
            "bhk": 3,
            "facing": "East",
            "client_name": "Mr. Aarav Verma",
            "architect_name": "Er. Mahesh Kumar",
            "step": 4,
            "state": {
                "designId": None,
                "project": project.model_dump(),
                "useCustomDims": False,
                "step": 4,
                "wallOptions": opts_s0,
                "selectedWallId": chosen_wall["option_id"],
                "furnitureOptions": furn_opts,
                "selectedFurnId": chosen_furn["option_id"],
                "electricalOptions": elec_opts,
                "selectedElecId": chosen_elec["option_id"],
                "layerView": "electrical",
            },
        },
        headers=headers,
    )
    assert save_res.status_code == 200
    saved_id = save_res.json()["id"]

    list_res = client.get("/api/designs", headers=headers)
    assert list_res.status_code == 200
    assert any(d["id"] == saved_id for d in list_res.json())

    load_res = client.get(f"/api/designs/{saved_id}", headers=headers)
    assert load_res.status_code == 200
    assert load_res.json()["step"] == 4

    del_res = client.delete(f"/api/designs/{saved_id}", headers=headers)
    assert del_res.status_code == 200
