export type FacingType = "North" | "East" | "South" | "West";

export type AppRoute = "/" | "/about" | "/privacy" | "/login" | "/signup" | "/studio";

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: UserProfile;
}

export interface ProjectInput {
  target_sqft: number;
  bhk: number;
  facing: FacingType;
  client_name: string;
  architect_name: string;
  custom_width_ft?: number | null;
  custom_length_ft?: number | null;
  variation_seed: number;
}

export interface Room {
  id: string;
  name: string;
  category: string;
  x: number;
  y: number;
  width: number;
  height: number;
  area_sqft: number;
  label_dim: string;
  is_open_to_sky: boolean;
}

export interface WallSegment {
  id: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  thickness: number;
  wall_type: "outer_9" | "internal_6" | "partition_4";
  orientation: "H" | "V";
}

export interface Opening {
  id: string;
  mark: string;
  kind: "door" | "archway" | "window" | "ventilator";
  wall_id: string;
  x: number;
  y: number;
  width_ft: number;
  height_ft: number;
  sill_ft: number;
  lintel_ft: number;
  orientation: "H" | "V";
  swing_dir: string;
  hinge_side: string;
  room_a: string;
  room_b: string;
  description: string;
}

export interface ValidationSummary {
  area_diff_pct: number;
  within_1_percent: boolean;
  overlap_count: number;
  unconnected_rooms: string[];
  dim_chains_exact: boolean;
  notes: string[];
}

export interface WallPlanOption {
  option_id: string;
  option_name: string;
  tagline: string;
  outer_width: number;
  outer_length: number;
  builtup_sqft: number;
  carpet_sqft: number;
  carpet_ratio_pct: number;
  aspect_ratio: number;
  facing: FacingType;
  bhk: number;
  rooms: Room[];
  walls: WallSegment[];
  openings: Opening[];
  columns: Array<{ id: string; x: number; y: number; width: number; height: number }>;
  dimension_chains: Array<{
    side: string;
    total_ft: number;
    total_label: string;
    segments: Array<{ label: string; start: number; end: number; value_ft: number }>;
  }>;
  validation: ValidationSummary;
  svg: string;
}

export interface FurnitureItem {
  id: string;
  room_id: string;
  kind: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
  rotation: number;
  meta: Record<string, string>;
}

export interface FurniturePlanOption {
  option_id: string;
  option_name: string;
  tagline: string;
  items: FurnitureItem[];
  clearance_min_ft: number;
  item_count: number;
  svg: string;
}

export interface ElectricalPoint {
  id: string;
  room_id: string;
  code: string;
  symbol_type: string;
  label: string;
  x: number;
  y: number;
  height_label: string;
  circuit_type: "light" | "power" | "ac_ups" | "comm";
  switchboard_id?: string | null;
}

export interface WireRun {
  id: string;
  from_id: string;
  to_id: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  cx: number;
  cy: number;
  color: string;
  circuit_type: "light" | "power" | "ac_ups" | "comm";
}

export interface ElectricalPlanOption {
  option_id: string;
  option_name: string;
  tagline: string;
  points: ElectricalPoint[];
  wires: WireRun[];
  counts_by_code: Record<string, number>;
  total_points: number;
  estimated_load_kw: number;
  svg: string;
}

export type WizardStep = 1 | 2 | 3 | 4;

export interface SavedDesignSummary {
  id: string;
  title: string;
  target_sqft: number;
  bhk: number;
  facing: string;
  client_name: string;
  architect_name: string;
  step: number;
  updated_at: string;
}

export interface StudioWorkspaceState {
  designId: string | null;
  project: ProjectInput;
  useCustomDims: boolean;
  step: WizardStep;
  wallOptions: WallPlanOption[];
  selectedWallId: string | null;
  furnitureOptions: FurniturePlanOption[];
  selectedFurnId: string | null;
  electricalOptions: ElectricalPlanOption[];
  selectedElecId: string | null;
  layerView: "wall" | "furniture" | "electrical";
}
