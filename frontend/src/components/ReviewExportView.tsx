import React from "react";
import {
  CheckCircle2,
  Download,
  FileImage,
  FileText,
  Layers,
  Loader2,
  Ruler,
} from "lucide-react";
import {
  ElectricalPlanOption,
  FurniturePlanOption,
  ProjectInput,
  WallPlanOption,
} from "../types";

interface ReviewExportViewProps {
  project: ProjectInput;
  wallPlan: WallPlanOption;
  furniturePlan: FurniturePlanOption;
  electricalPlan: ElectricalPlanOption;
  onDownloadPdf: () => void;
  onDownloadCompleteImage: () => void;
  onDownloadSheet: (sheet: "wall" | "furniture" | "electrical", format: "svg" | "png") => void;
  downloadingKey: string | null;
}

export const ReviewExportView: React.FC<ReviewExportViewProps> = ({
  project,
  wallPlan,
  furniturePlan,
  electricalPlan,
  onDownloadPdf,
  onDownloadCompleteImage,
  onDownloadSheet,
  downloadingKey,
}) => {
  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
      <div className="xl:col-span-7 rounded-xl border border-stone-300 bg-white overflow-hidden flex flex-col shadow-sm">
        <div className="flex items-center justify-between px-4 py-3 bg-stone-50 border-b border-stone-200">
          <div className="flex items-center gap-2">
            <Ruler className="w-4 h-4 text-[#0F4C5C]" />
            <h3 className="text-sm font-bold text-zinc-900">
              Room-by-Room Dimension &amp; Carpet Area Schedule (Rev #{project.variation_seed + 1})
            </h3>
          </div>
          <span className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-emerald-700">
            <CheckCircle2 className="w-3.5 h-3.5" />
            {wallPlan.validation.overlap_count} Overlaps • Exact Chains
          </span>
        </div>

        <div className="p-4 overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-stone-300 text-zinc-500 font-mono uppercase text-[11px]">
                <th className="py-2 pr-3">Room / Zone</th>
                <th className="py-2 px-3">Category</th>
                <th className="py-2 px-3">Clear Size (Ft-In)</th>
                <th className="py-2 pl-3 text-right">Area (Sq. Ft.)</th>
              </tr>
            </thead>
            <tbody>
              {wallPlan.rooms.map((rm, idx) => (
                <tr
                  key={rm.id}
                  className={`border-b border-stone-200 ${idx % 2 === 0 ? "bg-stone-50/70" : ""}`}
                >
                  <td className="py-2 pr-3 font-semibold text-zinc-900">{rm.name}</td>
                  <td className="py-2 px-3 font-mono text-[11px] text-zinc-500 uppercase">
                    {rm.is_open_to_sky ? "O.T.S. (Open)" : rm.category}
                  </td>
                  <td className="py-2 px-3 font-mono font-semibold text-[#991B1B]">{rm.label_dim}</td>
                  <td className="py-2 pl-3 font-mono font-bold text-right text-zinc-900">
                    {rm.area_sqft.toFixed(1)}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="bg-stone-100 border-t border-stone-300 font-bold">
                <td colSpan={3} className="py-2.5 pr-3 text-zinc-800">
                  Total Built-Up Footprint ({wallPlan.outer_width.toFixed(2)}&apos; × {wallPlan.outer_length.toFixed(2)}&apos;) / Net Carpet Area
                </td>
                <td className="py-2.5 pl-3 text-right font-mono text-[#0F4C5C]">
                  {wallPlan.builtup_sqft.toFixed(1)} / {wallPlan.carpet_sqft.toFixed(1)} ft² ({wallPlan.carpet_ratio_pct}%)
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      <div className="xl:col-span-5 flex flex-col gap-4">
        <div className="rounded-xl border border-stone-300 bg-white p-4 space-y-3 shadow-sm">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-zinc-900 flex items-center gap-2">
              <Layers className="w-4 h-4 text-[#0F4C5C]" />
              Design Attribution &amp; Locked Sheets
            </h3>
            <span className="text-[11px] font-mono font-semibold text-emerald-700">100% Aligned</span>
          </div>

          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1.5 border-b border-stone-200">
              <span className="text-zinc-500">Designed By</span>
              <span className="font-bold text-[#0F4C5C]">{project.architect_name}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-stone-200">
              <span className="text-zinc-500">Client &amp; Plot</span>
              <span className="font-semibold text-zinc-900">
                {project.client_name} • {wallPlan.builtup_sqft.toFixed(0)} Sq.Ft. ({project.bhk} BHK)
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-stone-200">
              <span className="text-zinc-500">1. Wall Working Plan</span>
              <span className="font-semibold text-zinc-900">{wallPlan.option_name}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-stone-200">
              <span className="text-zinc-500">2. Furniture Layout</span>
              <span className="font-semibold text-[#B45309]">
                {furniturePlan.option_name} ({furniturePlan.item_count} fixtures)
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-zinc-500">3. Electrical Layout</span>
              <span className="font-semibold text-[#0F4C5C]">
                {electricalPlan.option_name} ({electricalPlan.total_points} pts • {electricalPlan.estimated_load_kw} kW)
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-stone-300 bg-white p-4 space-y-3 shadow-sm">
          <h3 className="text-sm font-bold text-zinc-900">Complete Project Downloads</h3>

          <button
            type="button"
            onClick={onDownloadPdf}
            disabled={downloadingKey !== null}
            className="w-full flex items-center justify-between px-4 py-3.5 rounded-xl bg-[#18181B] hover:bg-zinc-800 text-white font-semibold shadow-sm transition disabled:opacity-60"
          >
            <div className="flex items-center gap-3 text-left">
              {downloadingKey === "pdf" ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <FileText className="w-5 h-5 text-amber-400" />
              )}
              <div>
                <div className="text-sm font-bold">Download Complete Project PDF (.pdf)</div>
                <div className="text-[11px] text-zinc-300 font-normal">
                  4-Page Print-Ready Landscape A3 Vector Package (Credited to {project.architect_name})
                </div>
              </div>
            </div>
            <Download className="w-4 h-4 shrink-0" />
          </button>

          <button
            type="button"
            onClick={onDownloadCompleteImage}
            disabled={downloadingKey !== null}
            className="w-full flex items-center justify-between px-4 py-3.5 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white font-semibold shadow-sm transition disabled:opacity-60"
          >
            <div className="flex items-center gap-3 text-left">
              {downloadingKey === "poster" ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <FileImage className="w-5 h-5 text-stone-200" />
              )}
              <div>
                <div className="text-sm font-bold">Download Complete Design Image (.png)</div>
                <div className="text-[11px] text-stone-200 font-normal">
                  3840×2160 (4K UHD) 2×2 High-Res Combined Architectural Sheet
                </div>
              </div>
            </div>
            <Download className="w-4 h-4 shrink-0" />
          </button>
        </div>

        <div className="rounded-xl border border-stone-300 bg-white p-4 space-y-2.5 shadow-sm">
          <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500">
            Download Individual CAD Sheets
          </h3>
          <div className="grid grid-cols-1 gap-2">
            {(
              [
                { key: "wall", label: "Wall Working Drawing (WD-01)" },
                { key: "furniture", label: "Furniture Layout (FN-02)" },
                { key: "electrical", label: "Electrical & Wiring Plan (EL-03)" },
              ] as const
            ).map((row) => (
              <div
                key={row.key}
                className="flex items-center justify-between px-3 py-2 rounded-lg bg-stone-50 border border-stone-200"
              >
                <span className="text-xs font-semibold text-zinc-800">{row.label}</span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={downloadingKey !== null}
                    onClick={() => onDownloadSheet(row.key, "svg")}
                    className="px-2.5 py-1 rounded bg-white hover:bg-stone-100 text-[11px] font-mono font-semibold text-[#0F4C5C] border border-stone-300 transition disabled:opacity-50"
                  >
                    {downloadingKey === `${row.key}-svg` ? "..." : ".SVG"}
                  </button>
                  <button
                    type="button"
                    disabled={downloadingKey !== null}
                    onClick={() => onDownloadSheet(row.key, "png")}
                    className="px-2.5 py-1 rounded bg-white hover:bg-stone-100 text-[11px] font-mono font-semibold text-[#B45309] border border-stone-300 transition disabled:opacity-50"
                  >
                    {downloadingKey === `${row.key}-png` ? "..." : ".PNG"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
