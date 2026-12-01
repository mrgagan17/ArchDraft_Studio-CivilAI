from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, Header, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .auth import (
    AuthResponse,
    LoginRequest,
    SaveDesignRequest,
    SavedDesignSummary,
    SignupRequest,
    UserOut,
    delete_user_design,
    get_current_user,
    get_user_design,
    init_db,
    list_user_designs,
    login_user,
    logout_token,
    save_user_design,
    signup_user,
)
from .electrical_solver import generate_electrical_options
from .export_service import (
    export_complete_image,
    export_complete_pdf,
    export_individual_sheet,
)
from .floorplan_solver import generate_wall_options
from .furniture_solver import generate_furniture_options
from .models import (
    ExportRequest,
    GenerateElectricalOptionsResponse,
    GenerateElectricalRequest,
    GenerateFurnitureOptionsResponse,
    GenerateFurnitureRequest,
    GenerateWallOptionsResponse,
    ProjectInput,
)
from .svg_electrical import render_electrical_svg
from .svg_furniture import render_furniture_svg
from .svg_wall import render_wall_svg


app = FastAPI(
    title="CivilAI Architect API",
    description="Mathematical Indian Residential CAD Floor Plan, Furniture, Electrical & Export Engine",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "service": "CivilAI Architect"}


# ---------------- PUBLIC AUTH ROUTES ----------------


@app.post("/api/auth/signup", response_model=AuthResponse)
def api_signup(req: SignupRequest) -> AuthResponse:
    return signup_user(req)


@app.post("/api/auth/login", response_model=AuthResponse)
def api_login(req: LoginRequest) -> AuthResponse:
    return login_user(req)


@app.get("/api/auth/me", response_model=UserOut)
def api_me(current_user: UserOut = Depends(get_current_user)) -> UserOut:
    return current_user


@app.post("/api/auth/logout")
def api_logout(authorization: Optional[str] = Header(default=None)) -> dict:
    if authorization and authorization.lower().startswith("bearer "):
        logout_token(authorization.split(" ", 1)[1].strip())
    return {"status": "logged_out"}


# ---------------- PROTECTED CAD DESIGN ROUTES ----------------


@app.post("/api/generate-wall-options", response_model=GenerateWallOptionsResponse)
def api_generate_wall_options(
    project: ProjectInput,
    current_user: UserOut = Depends(get_current_user),
) -> GenerateWallOptionsResponse:
    options = generate_wall_options(project)
    for opt in options:
        opt.svg = render_wall_svg(project, opt)
    return GenerateWallOptionsResponse(project=project, options=options)


@app.post("/api/generate-furniture-options", response_model=GenerateFurnitureOptionsResponse)
def api_generate_furniture_options(
    req: GenerateFurnitureRequest,
    current_user: UserOut = Depends(get_current_user),
) -> GenerateFurnitureOptionsResponse:
    options = generate_furniture_options(req.project, req.wall_plan)
    for opt in options:
        opt.svg = render_furniture_svg(req.project, req.wall_plan, opt)
    return GenerateFurnitureOptionsResponse(wall_option_id=req.wall_plan.option_id, options=options)


@app.post("/api/generate-electrical-options", response_model=GenerateElectricalOptionsResponse)
def api_generate_electrical_options(
    req: GenerateElectricalRequest,
    current_user: UserOut = Depends(get_current_user),
) -> GenerateElectricalOptionsResponse:
    options = generate_electrical_options(req.project, req.wall_plan, req.furniture_plan)
    for opt in options:
        opt.svg = render_electrical_svg(req.project, req.wall_plan, req.furniture_plan, opt)
    return GenerateElectricalOptionsResponse(
        wall_option_id=req.wall_plan.option_id,
        furniture_option_id=req.furniture_plan.option_id,
        options=options,
    )


@app.post("/api/export/pdf")
def api_export_pdf(
    req: ExportRequest,
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    pdf_bytes = export_complete_pdf(req)
    sqft = int(round(req.project.target_sqft))
    filename = f"ArchPlan_{sqft}sqft_{req.project.bhk}BHK_Complete_Design.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/export/image")
def api_export_image(
    req: ExportRequest,
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    png_bytes = export_complete_image(req)
    sqft = int(round(req.project.target_sqft))
    filename = f"ArchPlan_{sqft}sqft_{req.project.bhk}BHK_Complete_Design.png"
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/export/sheet")
def api_export_sheet(
    req: ExportRequest,
    current_user: UserOut = Depends(get_current_user),
) -> Response:
    data, media_type, filename = export_individual_sheet(req)
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------- SAVED DESIGN HISTORY (PER USER) ----------------


@app.get("/api/designs", response_model=List[SavedDesignSummary])
def api_list_designs(current_user: UserOut = Depends(get_current_user)) -> List[SavedDesignSummary]:
    return list_user_designs(current_user.id)


@app.post("/api/designs", response_model=SavedDesignSummary)
def api_save_design(
    req: SaveDesignRequest,
    current_user: UserOut = Depends(get_current_user),
) -> SavedDesignSummary:
    return save_user_design(current_user.id, req)


@app.get("/api/designs/{design_id}")
def api_get_design(
    design_id: str,
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    return get_user_design(current_user.id, design_id)


@app.delete("/api/designs/{design_id}")
def api_delete_design(
    design_id: str,
    current_user: UserOut = Depends(get_current_user),
) -> dict:
    delete_user_design(current_user.id, design_id)
    return {"status": "deleted"}


# ---------------- PRODUCTION SPA HOSTING (frontend/dist) ----------------

_DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST_DIR.exists():
    _ASSETS_DIR = _DIST_DIR / "assets"
    if _ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        candidate = _DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_DIST_DIR / "index.html"))
