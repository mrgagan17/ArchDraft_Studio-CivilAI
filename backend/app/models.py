from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


FacingType = Literal["North", "East", "South", "West"]
WallType = Literal["outer_9", "internal_6", "partition_4"]
OpeningKind = Literal["door", "archway", "window", "ventilator"]


class ProjectInput(BaseModel):
    target_sqft: float = Field(..., ge=400, le=10000, description="Target built-up area in sq. ft.")
    bhk: int = Field(..., ge=1, le=5, description="Number of bedrooms (1 to 5 BHK)")
    facing: FacingType = Field(default="East", description="Plot road facing direction")
    client_name: str = Field(default="Mr. Rajesh Sharma", min_length=1, max_length=120)
    architect_name: str = Field(default="Principal Architect", min_length=1, max_length=120)
    exterior_style: str = Field(default="Indian Residential CAD", min_length=1, max_length=120)
    custom_width_ft: Optional[float] = Field(default=None, ge=15, le=150)
    custom_length_ft: Optional[float] = Field(default=None, ge=15, le=150)
    variation_seed: int = Field(default=0, ge=0, le=1000000, description="Seed incremented on each Generate click for fresh layouts")


class Point2D(BaseModel):
    x: float
    y: float


class Room(BaseModel):
    id: str
    name: str
    category: str  # hall, dining, kitchen, master_bedroom, bedroom, bath, pooja, utility, verandah, staircase, corridor, store, courtyard
    x: float  # clear interior min-x in feet
    y: float  # clear interior min-y in feet
    width: float  # clear interior width in feet
    height: float  # clear interior height in feet
    area_sqft: float
    label_dim: str  # e.g. 16'0" X 13'6"
    is_open_to_sky: bool = False


class WallSegment(BaseModel):
    id: str
    x1: float
    y1: float
    x2: float
    y2: float
    thickness: float  # 0.75, 0.50, or 0.33 ft
    wall_type: WallType
    orientation: Literal["H", "V"]


class Opening(BaseModel):
    id: str
    mark: str  # MD, D, D1, d, D2, O, W, W2, V
    kind: OpeningKind
    wall_id: str
    x: float  # center x on wall centerline (or start depending on orientation)
    y: float  # center y on wall centerline
    width_ft: float
    height_ft: float
    sill_ft: float
    lintel_ft: float
    orientation: Literal["H", "V"]
    swing_dir: Literal["N", "S", "E", "W", "NONE"] = "NONE"
    hinge_side: Literal["start", "end", "none"] = "none"
    room_a: str
    room_b: str  # room id or "EXTERIOR"
    description: str


class Column(BaseModel):
    id: str
    x: float  # center x
    y: float  # center y
    width: float = 0.75
    height: float = 1.0


class DimensionSegment(BaseModel):
    label: str
    start: float
    end: float
    value_ft: float


class DimensionChain(BaseModel):
    side: Literal["top", "bottom", "left", "right"]
    total_ft: float
    total_label: str
    segments: List[DimensionSegment]


class ValidationSummary(BaseModel):
    area_diff_pct: float
    within_1_percent: bool
    overlap_count: int
    unconnected_rooms: List[str]
    dim_chains_exact: bool
    notes: List[str] = Field(default_factory=list)


class WallPlanOption(BaseModel):
    option_id: str
    option_name: str
    tagline: str
    outer_width: float
    outer_length: float
    builtup_sqft: float
    carpet_sqft: float
    carpet_ratio_pct: float
    aspect_ratio: float
    facing: FacingType
    bhk: int
    rooms: List[Room]
    walls: List[WallSegment]
    openings: List[Opening]
    columns: List[Column]
    dimension_chains: List[DimensionChain]
    validation: ValidationSummary
    svg: str


class GenerateWallOptionsResponse(BaseModel):
    project: ProjectInput
    options: List[WallPlanOption]


class FurnitureItem(BaseModel):
    id: str
    room_id: str
    kind: str  # sofa_l, sofa_3, sofa_2, coffee_table, tv_unit, dining_6, dining_4, bed_king, bed_queen, side_table, wardrobe, kitchen_l, kitchen_bar, stove, sink, fridge, wm, wc, shower, basin, pooja_altar, shoe_rack, stair_up, study_desk, chair, lounge_chair, grab_rail, turning_circle
    label: str
    x: float  # top-left in feet
    y: float
    width: float
    height: float
    rotation: int = 0  # 0, 90, 180, 270
    meta: Dict[str, str] = Field(default_factory=dict)


class GenerateFurnitureRequest(BaseModel):
    project: ProjectInput
    wall_plan: WallPlanOption


class FurniturePlanOption(BaseModel):
    option_id: str
    option_name: str
    tagline: str
    items: List[FurnitureItem]
    clearance_min_ft: float
    item_count: int
    svg: str


class GenerateFurnitureOptionsResponse(BaseModel):
    wall_option_id: str
    options: List[FurniturePlanOption]


class ElectricalPoint(BaseModel):
    id: str
    room_id: str
    code: str  # SB, CF, TL, WB, LED, P16, P5, AC_IN, AC_OUT, GEYSER, CHIMNEY, EXHAUST, MB, BELL, BUZZER, UPS, WIFI, CCTV, USB5A
    symbol_type: str
    label: str
    x: float
    y: float
    height_label: str = ""
    circuit_type: Literal["light", "power", "ac_ups", "comm"] = "light"
    switchboard_id: Optional[str] = None


class WireRun(BaseModel):
    id: str
    from_id: str
    to_id: str
    x1: float
    y1: float
    x2: float
    y2: float
    cx: float
    cy: float
    color: str  # red, green, yellow
    circuit_type: Literal["light", "power", "ac_ups", "comm"]


class ElectricalPlanOption(BaseModel):
    option_id: str
    option_name: str
    tagline: str
    points: List[ElectricalPoint]
    wires: List[WireRun]
    counts_by_code: Dict[str, int]
    total_points: int
    estimated_load_kw: float
    svg: str


class GenerateElectricalRequest(BaseModel):
    project: ProjectInput
    wall_plan: WallPlanOption
    furniture_plan: FurniturePlanOption


class GenerateElectricalOptionsResponse(BaseModel):
    wall_option_id: str
    furniture_option_id: str
    options: List[ElectricalPlanOption]


class ExportRequest(BaseModel):
    project: ProjectInput
    wall_plan: WallPlanOption
    furniture_plan: FurniturePlanOption
    electrical_plan: ElectricalPlanOption
    sheet: Optional[Literal["wall", "furniture", "electrical"]] = None
    format: Optional[Literal["svg", "png"]] = "png"
