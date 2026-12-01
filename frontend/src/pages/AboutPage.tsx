import React from "react";
import { Building, CheckCircle2, Compass, Cpu, Ruler, Zap } from "lucide-react";
import { AppRoute } from "../types";

interface AboutPageProps {
  onNavigate: (route: AppRoute) => void;
}

export const AboutPage: React.FC<AboutPageProps> = ({ onNavigate }) => {
  return (
    <div className="flex-1 max-w-5xl mx-auto w-full px-4 lg:px-8 py-12 space-y-8">
      <div className="space-y-3 border-b border-stone-300 pb-6">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-stone-100 border border-stone-300 text-[#0F4C5C] text-xs font-mono font-semibold">
          <Compass className="w-3.5 h-3.5" />
          ABOUT ARCHDRAFT STUDIO
        </div>
        <h1 className="text-3xl font-extrabold text-zinc-900">
          Engineering-Grade Residential CAD Workbench
        </h1>
        <p className="text-sm text-zinc-600 leading-relaxed max-w-3xl">
          ArchDraft Studio pairs computational geometry with Indian residential civil engineering standards.
          Every drawing is compiled from exact wall centerlines (9&quot; Laterite exterior, 6&quot; block
          structural, and 4&quot; brick partitions), verified mathematically before rendering, and issued
          under your own studio or engineer title block.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="rounded-xl border border-stone-300 bg-white p-5 space-y-3 shadow-sm">
          <div className="flex items-center gap-2 text-[#0F4C5C] font-bold text-sm">
            <Ruler className="w-4 h-4" />
            Mathematical &amp; Civil Engineering Standards
          </div>
          <ul className="space-y-2 text-xs text-zinc-700">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0 mt-0.5" />
              Built-up footprint verified within ±1% of target Sq. Ft. with realistic 1:1.25–1:1.65 plot ratios.
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0 mt-0.5" />
              Net Carpet Area automatically deducts exact wall footprints (~82%–86% efficiency).
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0 mt-0.5" />
              Shapely geometry checks guarantee zero overlapping rooms and 100% door/archway reachability.
            </li>
          </ul>
        </div>

        <div className="rounded-xl border border-stone-300 bg-white p-5 space-y-3 shadow-sm">
          <div className="flex items-center gap-2 text-[#B45309] font-bold text-sm">
            <Building className="w-4 h-4" />
            5 Distinct Architectural Topologies
          </div>
          <ul className="space-y-2 text-xs text-zinc-700">
            <li>• <strong>Classic Vastu Balanced:</strong> NE Pooja, SE Kitchen, SW Master Suite.</li>
            <li>• <strong>Open-Concept Modern:</strong> Central Great Room spine &amp; split bedrooms.</li>
            <li>• <strong>Privacy-First Wing:</strong> Acoustic separation via 4&apos;0&quot; internal corridor.</li>
            <li>• <strong>Central Courtyard Villa:</strong> Open-to-sky O.T.S. atrium &amp; W2 cross-ventilation.</li>
            <li>• <strong>Grand Foyer &amp; Luxury Suite:</strong> Full-width verandah, mid-core stair &amp; store room.</li>
          </ul>
        </div>

        <div className="rounded-xl border border-stone-300 bg-white p-5 space-y-3 shadow-sm">
          <div className="flex items-center gap-2 text-[#0F4C5C] font-bold text-sm">
            <Zap className="w-4 h-4" />
            Cascading Furniture &amp; Electrical MEP
          </div>
          <p className="text-xs text-zinc-600 leading-relaxed">
            Every furniture fixture checks door-swing clearance boxes so doors never collide with beds,
            sofas, or wardrobes. Electrical layouts overlay wiring runs and switchboards beside every door
            latch (@ HT 4&apos;6&quot;) with an auto-counted Material &amp; Load Schedule.
          </p>
        </div>

        <div className="rounded-xl border border-stone-300 bg-white p-5 space-y-3 shadow-sm">
          <div className="flex items-center gap-2 text-zinc-900 font-bold text-sm">
            <Cpu className="w-4 h-4" />
            Clean Vector Delivery Under Your Name
          </div>
          <p className="text-xs text-zinc-600 leading-relaxed">
            Export print-ready Landscape A3 vector PDFs, 4K combined posters, and individual SVG/PNG CAD
            sheets credited directly to your Designer / Firm Name and Client Name.
          </p>
        </div>
      </div>

      <div className="pt-2">
        <button
          type="button"
          onClick={() => onNavigate("/studio")}
          className="px-5 py-2.5 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-xs font-bold transition"
        >
          Go to Designing Studio →
        </button>
      </div>
    </div>
  );
};
