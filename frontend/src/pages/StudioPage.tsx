import React, { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  BookmarkCheck,
  CheckCircle2,
  FileText,
  FolderOpen,
  History,
  Home,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Ruler,
  ShieldCheck,
  Sliders,
  Sofa,
  Trash2,
  Zap,
} from "lucide-react";
import {
  deleteDesignApi,
  downloadBlobPost,
  generateElectricalOptions,
  generateFurnitureOptions,
  generateWallOptions,
  listDesignsApi,
  loadDesignApi,
  saveDesignApi,
} from "../api";
import { CadViewport } from "../components/CadViewport";
import { OptionCardItem, OptionCards } from "../components/OptionCards";
import { ReviewExportView } from "../components/ReviewExportView";
import { useAuth } from "../context/AuthContext";
import {
  ElectricalPlanOption,
  FacingType,
  FurniturePlanOption,
  ProjectInput,
  SavedDesignSummary,
  StudioWorkspaceState,
  WallPlanOption,
  WizardStep,
} from "../types";

const SQFT_PRESETS = [1000, 1200, 1500, 2000, 2400];

function workspaceStorageKey(userId: number): string {
  return `archdraft_workspace_v2_${userId}`;
}

function readCachedWorkspace(userId: number): StudioWorkspaceState | null {
  try {
    const raw = localStorage.getItem(workspaceStorageKey(userId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as StudioWorkspaceState;
    if (parsed && Array.isArray(parsed.wallOptions) && parsed.project) {
      return parsed;
    }
  } catch {
    // ignore malformed storage
  }
  return null;
}

export const StudioPage: React.FC = () => {
  const { user, token } = useAuth();
  const userId = user?.id ?? 0;
  const cached = userId ? readCachedWorkspace(userId) : null;

  const seedRef = useRef<number>(cached?.project.variation_seed ?? 0);

  const [designId, setDesignId] = useState<string | null>(cached?.designId ?? null);
  const [project, setProject] = useState<ProjectInput>(
    cached?.project ?? {
      target_sqft: 1500,
      bhk: 3,
      facing: "East",
      client_name: "Mr. Rajesh Sharma",
      architect_name: user?.full_name || "Principal Architect",
      custom_width_ft: null,
      custom_length_ft: null,
      variation_seed: 0,
    }
  );
  const [useCustomDims, setUseCustomDims] = useState<boolean>(cached?.useCustomDims ?? false);

  const [step, setStep] = useState<WizardStep>(cached?.step ?? 1);
  const [wallOptions, setWallOptions] = useState<WallPlanOption[]>(cached?.wallOptions ?? []);
  const [selectedWallId, setSelectedWallId] = useState<string | null>(cached?.selectedWallId ?? null);

  const [furnitureOptions, setFurnitureOptions] = useState<FurniturePlanOption[]>(
    cached?.furnitureOptions ?? []
  );
  const [selectedFurnId, setSelectedFurnId] = useState<string | null>(cached?.selectedFurnId ?? null);

  const [electricalOptions, setElectricalOptions] = useState<ElectricalPlanOption[]>(
    cached?.electricalOptions ?? []
  );
  const [selectedElecId, setSelectedElecId] = useState<string | null>(cached?.selectedElecId ?? null);
  const [layerView, setLayerView] = useState<"wall" | "furniture" | "electrical">(
    cached?.layerView ?? "wall"
  );

  const [savedDesigns, setSavedDesigns] = useState<SavedDesignSummary[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);

  const [loadingStep, setLoadingStep] = useState<string | null>(null);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "err" } | null>(null);

  const selectedWall = wallOptions.find((o) => o.option_id === selectedWallId) || null;
  const selectedFurn = furnitureOptions.find((o) => o.option_id === selectedFurnId) || null;
  const selectedElec = electricalOptions.find((o) => o.option_id === selectedElecId) || null;

  const showToast = (msg: string, type: "ok" | "err" = "ok") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 4200);
  };

  // Persist current workspace locally on every change so switching tabs/pages never loses progress
  useEffect(() => {
    if (!userId || wallOptions.length === 0) return;
    const snapshot: StudioWorkspaceState = {
      designId,
      project,
      useCustomDims,
      step,
      wallOptions,
      selectedWallId,
      furnitureOptions,
      selectedFurnId,
      electricalOptions,
      selectedElecId,
      layerView,
    };
    try {
      localStorage.setItem(workspaceStorageKey(userId), JSON.stringify(snapshot));
    } catch {
      // ignore quota exceeded
    }
  }, [
    userId,
    designId,
    project,
    useCustomDims,
    step,
    wallOptions,
    selectedWallId,
    furnitureOptions,
    selectedFurnId,
    electricalOptions,
    selectedElecId,
    layerView,
  ]);

  // Fetch saved design history from backend
  const refreshHistory = async () => {
    if (!token) return;
    try {
      const list = await listDesignsApi(token);
      setSavedDesigns(list);
    } catch {
      // non-fatal
    }
  };

  useEffect(() => {
    if (token) {
      void refreshHistory();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const persistToHistory = async (override: Partial<StudioWorkspaceState> = {}, notify = false) => {
    if (!token) return;
    const state: StudioWorkspaceState = {
      designId: override.designId !== undefined ? override.designId : designId,
      project: override.project ?? project,
      useCustomDims: override.useCustomDims ?? useCustomDims,
      step: override.step ?? step,
      wallOptions: override.wallOptions ?? wallOptions,
      selectedWallId: override.selectedWallId !== undefined ? override.selectedWallId : selectedWallId,
      furnitureOptions: override.furnitureOptions ?? furnitureOptions,
      selectedFurnId: override.selectedFurnId !== undefined ? override.selectedFurnId : selectedFurnId,
      electricalOptions: override.electricalOptions ?? electricalOptions,
      selectedElecId: override.selectedElecId !== undefined ? override.selectedElecId : selectedElecId,
      layerView: override.layerView ?? layerView,
    };
    if (state.wallOptions.length === 0) return;

    const chosenWall = state.wallOptions.find((w) => w.option_id === state.selectedWallId);
    const title = `${Math.round(state.project.target_sqft)} Sq.Ft. ${state.project.bhk} BHK • ${
      chosenWall?.option_name || state.project.facing
    }`;
    try {
      const saved = await saveDesignApi(token, {
        id: state.designId,
        title,
        target_sqft: state.project.target_sqft,
        bhk: state.project.bhk,
        facing: state.project.facing,
        client_name: state.project.client_name,
        architect_name: state.project.architect_name,
        step: state.step,
        state,
      });
      setDesignId(saved.id);
      await refreshHistory();
      if (notify) {
        showToast("Design saved to your account history.");
      }
    } catch {
      // silent autosave failure shouldn't disrupt drafting
    }
  };

  const handleGenerateWalls = async (incrementSeed: boolean, forceNewProject = false) => {
    if (!token) return;
    const nextSeed = incrementSeed ? seedRef.current + 1 : seedRef.current;
    seedRef.current = nextSeed;

    const activeProj: ProjectInput = {
      ...project,
      custom_width_ft: useCustomDims ? project.custom_width_ft : null,
      custom_length_ft: useCustomDims ? project.custom_length_ft : null,
      variation_seed: nextSeed,
    };
    setProject(activeProj);

    setLoadingStep(`Drafting Revision #${nextSeed + 1} (5 verified Wall Working Drawings)...`);
    try {
      const opts = await generateWallOptions(activeProj, token);
      const firstId = opts[0]?.option_id || null;
      const targetId = forceNewProject ? null : designId;
      setDesignId(targetId);
      setWallOptions(opts);
      setSelectedWallId(firstId);
      setFurnitureOptions([]);
      setSelectedFurnId(null);
      setElectricalOptions([]);
      setSelectedElecId(null);
      setStep(1);
      setLayerView("wall");

      await persistToHistory({
        designId: targetId,
        project: activeProj,
        step: 1,
        wallOptions: opts,
        selectedWallId: firstId,
        furnitureOptions: [],
        selectedFurnId: null,
        electricalOptions: [],
        selectedElecId: null,
        layerView: "wall",
      });

      showToast(
        `Drafted Revision #${nextSeed + 1}: 5 Wall Plans for ${activeProj.target_sqft} Sq. Ft. (${activeProj.bhk} BHK).`
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to generate wall options", "err");
    } finally {
      setLoadingStep(null);
    }
  };

  // Only auto-generate on very first visit if nothing was cached or saved yet
  useEffect(() => {
    if (!token || wallOptions.length > 0) return;
    let active = true;
    const bootstrap = async () => {
      try {
        const list = await listDesignsApi(token);
        if (!active) return;
        setSavedDesigns(list);
        if (list.length > 0) {
          const latest = await loadDesignApi(token, list[0].id);
          if (!active) return;
          applyLoadedState(latest.id, latest.state);
          return;
        }
      } catch {
        // fallback to fresh generation
      }
      if (active) {
        void handleGenerateWalls(false, true);
      }
    };
    void bootstrap();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const applyLoadedState = (id: string, st: StudioWorkspaceState) => {
    seedRef.current = st.project.variation_seed ?? 0;
    setDesignId(id);
    setProject(st.project);
    setUseCustomDims(Boolean(st.useCustomDims));
    setWallOptions(st.wallOptions || []);
    setSelectedWallId(st.selectedWallId || null);
    setFurnitureOptions(st.furnitureOptions || []);
    setSelectedFurnId(st.selectedFurnId || null);
    setElectricalOptions(st.electricalOptions || []);
    setSelectedElecId(st.selectedElecId || null);
    setStep(st.step || 1);
    setLayerView(st.layerView || "wall");
  };

  const handleLoadFromHistory = async (id: string) => {
    if (!token) return;
    setLoadingStep("Loading saved design from your history...");
    try {
      const loaded = await loadDesignApi(token, id);
      applyLoadedState(loaded.id, loaded.state);
      setHistoryOpen(false);
      showToast(`Loaded "${loaded.title}" (Step ${loaded.step}/4).`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load design", "err");
    } finally {
      setLoadingStep(null);
    }
  };

  const handleDeleteHistory = async (id: string) => {
    if (!token) return;
    try {
      await deleteDesignApi(token, id);
      if (designId === id) {
        setDesignId(null);
      }
      await refreshHistory();
      showToast("Removed design from history.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed", "err");
    }
  };

  const handleStartNewProject = () => {
    setDesignId(null);
    void handleGenerateWalls(true, true);
  };

  const handleProceedToStep2 = async () => {
    if (!selectedWall || !token) return;
    if (furnitureOptions.length > 0 && selectedFurnId) {
      setStep(2);
      setLayerView("furniture");
      void persistToHistory({ step: 2, layerView: "furniture" });
      return;
    }
    setLoadingStep("Drafting 5 door-safe Furniture Layouts locked to Wall Plan...");
    try {
      const opts = await generateFurnitureOptions(project, selectedWall, token);
      const firstId = opts[0]?.option_id || null;
      setFurnitureOptions(opts);
      setSelectedFurnId(firstId);
      setElectricalOptions([]);
      setSelectedElecId(null);
      setStep(2);
      setLayerView("furniture");
      void persistToHistory({
        step: 2,
        furnitureOptions: opts,
        selectedFurnId: firstId,
        electricalOptions: [],
        selectedElecId: null,
        layerView: "furniture",
      });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to generate furniture options", "err");
    } finally {
      setLoadingStep(null);
    }
  };

  const handleSelectWall = (id: string) => {
    if (id !== selectedWallId) {
      setSelectedWallId(id);
      setFurnitureOptions([]);
      setSelectedFurnId(null);
      setElectricalOptions([]);
      setSelectedElecId(null);
    }
  };

  const handleSelectFurn = (id: string) => {
    if (id !== selectedFurnId) {
      setSelectedFurnId(id);
      setElectricalOptions([]);
      setSelectedElecId(null);
    }
  };

  const handleProceedToStep3 = async () => {
    if (!selectedWall || !selectedFurn || !token) return;
    if (electricalOptions.length > 0 && selectedElecId) {
      setStep(3);
      setLayerView("electrical");
      void persistToHistory({ step: 3, layerView: "electrical" });
      return;
    }
    setLoadingStep("Drafting 5 Electrical & Conduit Wiring Layouts...");
    try {
      const opts = await generateElectricalOptions(project, selectedWall, selectedFurn, token);
      const defaultElecId = opts[1]?.option_id || opts[0]?.option_id || null;
      setElectricalOptions(opts);
      setSelectedElecId(defaultElecId);
      setStep(3);
      setLayerView("electrical");
      void persistToHistory({
        step: 3,
        electricalOptions: opts,
        selectedElecId: defaultElecId,
        layerView: "electrical",
      });
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to generate electrical options", "err");
    } finally {
      setLoadingStep(null);
    }
  };

  const handleProceedToStep4 = () => {
    if (!selectedWall || !selectedFurn || !selectedElec) return;
    setStep(4);
    void persistToHistory({ step: 4 });
  };

  const buildExportPayload = () => ({
    project,
    wall_plan: selectedWall,
    furniture_plan: selectedFurn,
    electrical_plan: selectedElec,
  });

  const handleDownloadPdf = async () => {
    if (!selectedWall || !selectedFurn || !selectedElec || !token) return;
    setDownloadingKey("pdf");
    try {
      const fname = await downloadBlobPost(
        "/api/export/pdf",
        buildExportPayload(),
        `ArchPlan_${Math.round(project.target_sqft)}sqft_${project.bhk}BHK_Complete_Design.pdf`,
        token
      );
      showToast(`Downloaded ${fname}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "PDF export failed", "err");
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleDownloadCompleteImage = async () => {
    if (!selectedWall || !selectedFurn || !selectedElec || !token) return;
    setDownloadingKey("poster");
    try {
      const fname = await downloadBlobPost(
        "/api/export/image",
        buildExportPayload(),
        `ArchPlan_${Math.round(project.target_sqft)}sqft_${project.bhk}BHK_Complete_Design.png`,
        token
      );
      showToast(`Downloaded 4K Sheet ${fname}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Image export failed", "err");
    } finally {
      setDownloadingKey(null);
    }
  };

  const handleDownloadSheet = async (
    sheet: "wall" | "furniture" | "electrical",
    format: "svg" | "png"
  ) => {
    if (!selectedWall || !token) return;
    const dummyFurn = selectedFurn || {
      option_id: "none",
      option_name: "None",
      tagline: "",
      items: [],
      clearance_min_ft: 2.5,
      item_count: 0,
      svg: "",
    };
    const dummyElec = selectedElec || {
      option_id: "none",
      option_name: "None",
      tagline: "",
      points: [],
      wires: [],
      counts_by_code: {},
      total_points: 0,
      estimated_load_kw: 0,
      svg: "",
    };
    setDownloadingKey(`${sheet}-${format}`);
    try {
      const fname = await downloadBlobPost(
        "/api/export/sheet",
        {
          project,
          wall_plan: selectedWall,
          furniture_plan: dummyFurn,
          electrical_plan: dummyElec,
          sheet,
          format,
        },
        `ArchPlan_${Math.round(project.target_sqft)}sqft_${project.bhk}BHK_${sheet}.${format}`,
        token
      );
      showToast(`Downloaded ${fname}`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Sheet download failed", "err");
    } finally {
      setDownloadingKey(null);
    }
  };

  const activeSvg =
    layerView === "electrical" && selectedElec
      ? selectedElec.svg
      : layerView === "furniture" && selectedFurn
      ? selectedFurn.svg
      : selectedWall?.svg || "";

  const activeLayerTitle =
    layerView === "electrical" && selectedElec
      ? `Electrical: ${selectedElec.option_name}`
      : layerView === "furniture" && selectedFurn
      ? `Furniture: ${selectedFurn.option_name}`
      : selectedWall
      ? `Wall Plan: ${selectedWall.option_name}`
      : "CAD Viewport";

  const wallCardItems: OptionCardItem[] = wallOptions.map((o) => ({
    id: o.option_id,
    title: o.option_name,
    tagline: o.tagline,
    badgePrimary: `${o.outer_width.toFixed(1)}' × ${o.outer_length.toFixed(1)}'`,
    badgeSecondary: `Carpet ${o.carpet_ratio_pct}%`,
    svg: o.svg,
  }));

  const furnCardItems: OptionCardItem[] = furnitureOptions.map((o) => ({
    id: o.option_id,
    title: o.option_name,
    tagline: o.tagline,
    badgePrimary: `${o.item_count} Fixtures`,
    badgeSecondary: `Min ${o.clearance_min_ft}' Clear`,
    svg: o.svg,
  }));

  const elecCardItems: OptionCardItem[] = electricalOptions.map((o) => ({
    id: o.option_id,
    title: o.option_name,
    tagline: o.tagline,
    badgePrimary: `${o.total_points} Points`,
    badgeSecondary: `${o.estimated_load_kw} kW`,
    svg: o.svg,
  }));

  const stepsMeta = [
    { num: 1 as WizardStep, label: "1. Wall Plan (5 Options)", icon: Ruler, unlocked: wallOptions.length > 0 },
    { num: 2 as WizardStep, label: "2. Furniture (5 Options)", icon: Sofa, unlocked: furnitureOptions.length > 0 },
    { num: 3 as WizardStep, label: "3. Electrical (5 Options)", icon: Zap, unlocked: electricalOptions.length > 0 },
    { num: 4 as WizardStep, label: "4. Review & Download", icon: FileText, unlocked: Boolean(selectedWall && selectedFurn && selectedElec) },
  ];

  return (
    <div className="flex-1 flex flex-col">
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 flex items-center gap-2 px-4 py-3 rounded-xl border shadow-lg text-xs font-semibold ${
            toast.type === "ok"
              ? "bg-white border-emerald-400 text-emerald-800"
              : "bg-red-50 border-red-300 text-red-800"
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          {toast.msg}
        </div>
      )}

      {/* 4-Step Studio Sub-bar + Design History Controls */}
      <div className="border-b border-stone-300 bg-stone-100/90 px-4 lg:px-6 py-2.5">
        <div className="max-w-[1920px] mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-700">
            <span className="font-semibold text-zinc-500">Designed By:</span>
            <span className="text-[#0F4C5C] font-bold">{project.architect_name}</span>
            <span className="px-2 py-0.5 rounded bg-white text-zinc-800 font-mono text-[11px] border border-stone-300 font-semibold">
              Rev #{project.variation_seed + 1}
            </span>

            <button
              type="button"
              onClick={() => setHistoryOpen((o) => !o)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs font-semibold transition ${
                historyOpen
                  ? "bg-[#18181B] border-[#18181B] text-white"
                  : "bg-white border-stone-300 text-zinc-700 hover:bg-stone-50"
              }`}
            >
              <History className="w-3.5 h-3.5" />
              Saved History ({savedDesigns.length})
            </button>

            <button
              type="button"
              onClick={() => void persistToHistory({}, true)}
              disabled={wallOptions.length === 0}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white hover:bg-stone-50 border border-stone-300 text-xs font-semibold text-[#0F4C5C] transition disabled:opacity-50"
            >
              <BookmarkCheck className="w-3.5 h-3.5" />
              Save
            </button>

            <button
              type="button"
              onClick={handleStartNewProject}
              disabled={loadingStep !== null}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white hover:bg-stone-50 border border-stone-300 text-xs font-semibold text-zinc-700 transition disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" />
              New Project
            </button>
          </div>

          <nav className="flex flex-wrap items-center gap-1.5">
            {stepsMeta.map((s, idx) => {
              const Icon = s.icon;
              const isActive = step === s.num;
              const isDone = step > s.num && s.unlocked;
              return (
                <React.Fragment key={s.num}>
                  <button
                    type="button"
                    disabled={!s.unlocked}
                    onClick={() => {
                      if (!s.unlocked) return;
                      setStep(s.num);
                      if (s.num === 1) setLayerView("wall");
                      if (s.num === 2) setLayerView("furniture");
                      if (s.num === 3) setLayerView("electrical");
                      void persistToHistory({ step: s.num });
                    }}
                    className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                      isActive
                        ? "bg-[#18181B] border-[#18181B] text-white shadow-sm"
                        : isDone
                        ? "bg-white border-emerald-500/50 text-emerald-800 hover:bg-stone-50"
                        : s.unlocked
                        ? "bg-white border-stone-300 text-zinc-700 hover:bg-stone-50"
                        : "bg-stone-200/50 border-stone-300 text-zinc-400 cursor-not-allowed"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    <span>{s.label}</span>
                  </button>
                  {idx < stepsMeta.length - 1 && (
                    <ArrowRight className="w-3.5 h-3.5 text-zinc-400 hidden sm:block" />
                  )}
                </React.Fragment>
              );
            })}
          </nav>
        </div>

        {/* Collapsible Saved Design History Panel */}
        {historyOpen && (
          <div className="max-w-[1920px] mx-auto mt-3 p-3 rounded-xl bg-white border border-stone-300 shadow-md">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-700 flex items-center gap-1.5">
                <FolderOpen className="w-3.5 h-3.5 text-[#0F4C5C]" />
                Your Saved Design History
              </h3>
              <button
                type="button"
                onClick={() => setHistoryOpen(false)}
                className="text-xs text-zinc-500 hover:text-zinc-900"
              >
                Close
              </button>
            </div>
            {savedDesigns.length === 0 ? (
              <div className="text-xs text-zinc-500 py-2">No saved designs yet.</div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 max-h-52 overflow-y-auto">
                {savedDesigns.map((d) => {
                  const isCurrent = d.id === designId;
                  return (
                    <div
                      key={d.id}
                      className={`p-2.5 rounded-lg border flex items-center justify-between gap-2 ${
                        isCurrent
                          ? "border-[#0F4C5C] bg-stone-50"
                          : "border-stone-200 bg-white hover:border-stone-400"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => void handleLoadFromHistory(d.id)}
                        className="text-left flex-1 min-w-0"
                      >
                        <div className="text-xs font-bold text-zinc-900 truncate">{d.title}</div>
                        <div className="text-[11px] text-zinc-500 truncate">
                          Client: {d.client_name} • Step {d.step}/4
                        </div>
                        <div className="text-[10px] font-mono text-zinc-400">
                          {new Date(d.updated_at).toLocaleString()}
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDeleteHistory(d.id)}
                        className="p-1.5 text-zinc-400 hover:text-red-600 transition"
                        title="Delete from history"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Main Studio Grid */}
      <div className="flex-1 max-w-[1920px] w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-4 p-4">
        <aside className="lg:col-span-3 xl:col-span-2 rounded-xl border border-stone-300 bg-white p-4 flex flex-col gap-4 h-fit shadow-sm">
          <div className="flex items-center gap-2 pb-2 border-b border-stone-200">
            <Sliders className="w-4 h-4 text-[#0F4C5C]" />
            <h2 className="text-xs font-bold uppercase tracking-wider text-zinc-800">
              Project Parameters
            </h2>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 flex justify-between">
              <span>Total Built-Up (Sq. Ft.)</span>
              <span className="font-mono font-bold text-[#0F4C5C]">{project.target_sqft} ft²</span>
            </label>
            <input
              type="number"
              min={400}
              max={10000}
              step={50}
              value={project.target_sqft}
              onChange={(e) =>
                setProject((p) => ({
                  ...p,
                  target_sqft: Math.max(400, Number(e.target.value) || 1500),
                }))
              }
              className="w-full px-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-sm font-mono text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
            />
            <div className="flex flex-wrap gap-1">
              {SQFT_PRESETS.map((sq) => (
                <button
                  key={sq}
                  type="button"
                  onClick={() => setProject((p) => ({ ...p, target_sqft: sq }))}
                  className={`px-2 py-0.5 rounded text-[11px] font-mono border transition ${
                    project.target_sqft === sq
                      ? "bg-[#0F4C5C] border-[#0F4C5C] text-white font-semibold"
                      : "bg-stone-50 border-stone-300 text-zinc-600 hover:text-zinc-900"
                  }`}
                >
                  {sq}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="flex items-center gap-2 text-xs text-zinc-700 cursor-pointer">
              <input
                type="checkbox"
                checked={useCustomDims}
                onChange={(e) => setUseCustomDims(e.target.checked)}
                className="rounded border-stone-300 text-[#0F4C5C]"
              />
              <span>Custom Plot Width × Length</span>
            </label>
            {useCustomDims && (
              <div className="grid grid-cols-2 gap-2 pt-1">
                <input
                  type="number"
                  placeholder="Width (ft)"
                  value={project.custom_width_ft ?? 30}
                  onChange={(e) =>
                    setProject((p) => ({ ...p, custom_width_ft: Number(e.target.value) || 30 }))
                  }
                  className="px-2.5 py-1.5 rounded bg-stone-50 border border-stone-300 text-xs font-mono text-zinc-900"
                />
                <input
                  type="number"
                  placeholder="Length (ft)"
                  value={project.custom_length_ft ?? 50}
                  onChange={(e) =>
                    setProject((p) => ({ ...p, custom_length_ft: Number(e.target.value) || 50 }))
                  }
                  className="px-2.5 py-1.5 rounded bg-stone-50 border border-stone-300 text-xs font-mono text-zinc-900"
                />
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">Configuration (BHK)</label>
            <div className="grid grid-cols-4 gap-1.5">
              {[1, 2, 3, 4].map((b) => (
                <button
                  key={b}
                  type="button"
                  onClick={() => setProject((p) => ({ ...p, bhk: b }))}
                  className={`py-1.5 rounded-lg text-xs font-bold border transition ${
                    project.bhk === b
                      ? "bg-[#18181B] border-[#18181B] text-white"
                      : "bg-stone-50 border-stone-300 text-zinc-600 hover:text-zinc-900"
                  }`}
                >
                  {b} BHK
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">Plot Road Facing</label>
            <div className="grid grid-cols-2 gap-1.5">
              {(["North", "East", "South", "West"] as FacingType[]).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setProject((p) => ({ ...p, facing: f }))}
                  className={`py-1.5 rounded-lg text-xs font-semibold border transition ${
                    project.facing === f
                      ? "bg-[#18181B] border-[#18181B] text-white"
                      : "bg-stone-50 border-stone-300 text-zinc-600 hover:text-zinc-900"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">
              Designed By (Architect / Studio)
            </label>
            <input
              type="text"
              value={project.architect_name}
              onChange={(e) => setProject((p) => ({ ...p, architect_name: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-xs font-semibold text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700">Client Name</label>
            <input
              type="text"
              value={project.client_name}
              onChange={(e) => setProject((p) => ({ ...p, client_name: e.target.value }))}
              className="w-full px-3 py-2 rounded-lg bg-stone-50 border border-stone-300 text-xs text-zinc-900 focus:outline-none focus:border-[#0F4C5C]"
            />
          </div>

          <button
            type="button"
            disabled={loadingStep !== null}
            onClick={() => void handleGenerateWalls(true, false)}
            className="w-full py-2.5 px-4 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-xs font-bold shadow-sm flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            {loadingStep ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <RefreshCw className="w-4 h-4" />
            )}
            Generate New Designs
          </button>

          <div className="p-3 rounded-lg bg-stone-50 border border-stone-200 space-y-1.5 text-[11px] text-zinc-600">
            <div className="font-bold text-zinc-800 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-700" />
              Drafting Specifications
            </div>
            <div>• 9&quot; Laterite / 6&quot; Block / 4&quot; Brick</div>
            <div>• Auto-saved to your account history</div>
            <div>• Zero-Overlap Geometry Verified</div>
            <div>• Signed Title Block on all sheets</div>
          </div>
        </aside>

        {/* Right CAD Workspace */}
        <main className="lg:col-span-9 xl:col-span-10 flex flex-col gap-4">
          {selectedWall && (
            <div className="rounded-xl border border-stone-300 bg-white px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 shadow-sm">
              <div className="flex flex-wrap items-center gap-4 text-xs">
                <div className="flex items-center gap-1.5">
                  <Home className="w-3.5 h-3.5 text-[#0F4C5C]" />
                  <span className="text-zinc-500">Built-up:</span>
                  <span className="font-mono font-bold text-zinc-900">
                    {selectedWall.builtup_sqft.toFixed(1)} Sq.Ft.
                  </span>
                  <span className="text-[10px] font-mono font-semibold text-emerald-700">
                    (±{selectedWall.validation.area_diff_pct.toFixed(2)}%)
                  </span>
                </div>

                <div className="flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5 text-[#B45309]" />
                  <span className="text-zinc-500">Net Carpet:</span>
                  <span className="font-mono font-bold text-zinc-900">
                    {selectedWall.carpet_sqft.toFixed(1)} Sq.Ft. ({selectedWall.carpet_ratio_pct}%)
                  </span>
                </div>

                <div className="flex items-center gap-1.5">
                  <Ruler className="w-3.5 h-3.5 text-[#991B1B]" />
                  <span className="text-zinc-500">Plot:</span>
                  <span className="font-mono font-bold text-zinc-900">
                    {selectedWall.outer_width.toFixed(2)}&apos; × {selectedWall.outer_length.toFixed(2)}&apos;
                  </span>
                </div>

                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-mono font-semibold">
                  <CheckCircle2 className="w-3 h-3" />
                  Verified: {selectedWall.validation.overlap_count} Overlaps
                </span>
              </div>

              <div className="flex items-center gap-2">
                {step === 1 && (
                  <button
                    type="button"
                    disabled={!selectedWall || loadingStep !== null}
                    onClick={() => void handleProceedToStep2()}
                    className="inline-flex items-center gap-2 px-4 py-1.5 rounded-lg bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-xs font-bold shadow-sm transition disabled:opacity-50"
                  >
                    Lock Wall Plan &amp; Step 2: Furniture
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
                {step === 2 && (
                  <button
                    type="button"
                    disabled={!selectedFurn || loadingStep !== null}
                    onClick={() => void handleProceedToStep3()}
                    className="inline-flex items-center gap-2 px-4 py-1.5 rounded-lg bg-[#B45309] hover:bg-[#92400E] text-white text-xs font-bold shadow-sm transition disabled:opacity-50"
                  >
                    Lock Furniture &amp; Step 3: Electrical
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
                {step === 3 && (
                  <button
                    type="button"
                    disabled={!selectedElec || loadingStep !== null}
                    onClick={handleProceedToStep4}
                    className="inline-flex items-center gap-2 px-4 py-1.5 rounded-lg bg-[#18181B] hover:bg-zinc-800 text-white text-xs font-bold shadow-sm transition disabled:opacity-50"
                  >
                    Lock Electrical &amp; Step 4: Review &amp; Export
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          )}

          {loadingStep && (
            <div className="flex items-center gap-3 px-4 py-3 rounded-xl bg-white border border-[#0F4C5C]/30 text-[#0F4C5C] text-xs font-semibold shadow-sm">
              <Loader2 className="w-4 h-4 animate-spin" />
              {loadingStep}
            </div>
          )}

          {step === 1 && wallOptions.length > 0 && (
            <>
              <OptionCards
                stepLabel={`Step 1: Wall Working Drawings (Rev #${project.variation_seed + 1})`}
                items={wallCardItems}
                selectedId={selectedWallId}
                onSelect={handleSelectWall}
              />
              <div className="flex-1 min-h-[540px]">
                <CadViewport
                  svgMarkup={activeSvg}
                  title={activeLayerTitle}
                  activeSheet={layerView}
                  canShowFurniture={Boolean(selectedFurn)}
                  canShowElectrical={Boolean(selectedElec)}
                  onSelectSheetView={setLayerView}
                  onDownloadSheet={(sheet, fmt) => void handleDownloadSheet(sheet, fmt)}
                  downloadingKey={downloadingKey}
                />
              </div>
            </>
          )}

          {step === 2 && furnitureOptions.length > 0 && (
            <>
              <OptionCards
                stepLabel="Step 2: Furniture Placement Schemes"
                items={furnCardItems}
                selectedId={selectedFurnId}
                onSelect={handleSelectFurn}
              />
              <div className="flex-1 min-h-[540px]">
                <CadViewport
                  svgMarkup={activeSvg}
                  title={activeLayerTitle}
                  activeSheet={layerView}
                  canShowFurniture={Boolean(selectedFurn)}
                  canShowElectrical={Boolean(selectedElec)}
                  onSelectSheetView={setLayerView}
                  onDownloadSheet={(sheet, fmt) => void handleDownloadSheet(sheet, fmt)}
                  downloadingKey={downloadingKey}
                />
              </div>
            </>
          )}

          {step === 3 && electricalOptions.length > 0 && (
            <>
              <OptionCards
                stepLabel="Step 3: Electrical & Wiring Schemes"
                items={elecCardItems}
                selectedId={selectedElecId}
                onSelect={setSelectedElecId}
              />
              <div className="flex-1 min-h-[540px]">
                <CadViewport
                  svgMarkup={activeSvg}
                  title={activeLayerTitle}
                  activeSheet={layerView}
                  canShowFurniture={Boolean(selectedFurn)}
                  canShowElectrical={Boolean(selectedElec)}
                  onSelectSheetView={setLayerView}
                  onDownloadSheet={(sheet, fmt) => void handleDownloadSheet(sheet, fmt)}
                  downloadingKey={downloadingKey}
                />
              </div>
            </>
          )}

          {step === 4 && selectedWall && selectedFurn && selectedElec && (
            <div className="flex flex-col gap-4">
              <ReviewExportView
                project={project}
                wallPlan={selectedWall}
                furniturePlan={selectedFurn}
                electricalPlan={selectedElec}
                onDownloadPdf={() => void handleDownloadPdf()}
                onDownloadCompleteImage={() => void handleDownloadCompleteImage()}
                onDownloadSheet={(sheet, fmt) => void handleDownloadSheet(sheet, fmt)}
                downloadingKey={downloadingKey}
              />
              <div className="min-h-[520px]">
                <CadViewport
                  svgMarkup={activeSvg}
                  title={`Sheet Preview — ${activeLayerTitle}`}
                  activeSheet={layerView}
                  canShowFurniture={Boolean(selectedFurn)}
                  canShowElectrical={Boolean(selectedElec)}
                  onSelectSheetView={setLayerView}
                  onDownloadSheet={(sheet, fmt) => void handleDownloadSheet(sheet, fmt)}
                  downloadingKey={downloadingKey}
                />
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};
