import React from "react";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  FileText,
  Layers,
  Lock,
  Ruler,
  ShieldCheck,
  Sofa,
  Zap,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { AppRoute } from "../types";

interface HomePageProps {
  onNavigate: (route: AppRoute) => void;
}

export const HomePage: React.FC<HomePageProps> = ({ onNavigate }) => {
  const { user } = useAuth();

  return (
    <div className="flex-1 flex flex-col">
      <section className="border-b border-stone-300 bg-gradient-to-b from-white to-[#F5F4F0] py-16 px-4 lg:px-8">
        <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-stone-100 border border-stone-300 text-[#0F4C5C] text-xs font-mono font-semibold">
              <Compass className="w-3.5 h-3.5" />
              RESIDENTIAL CIVIL &amp; ARCHITECTURAL CAD WORKBENCH
            </div>

            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight text-zinc-900 leading-tight">
              Precision Residential{" "}
              <span className="text-[#0F4C5C]">
                Working Drawings, Furniture &amp; Electrical CAD
              </span>{" "}
              Under Your Signature.
            </h1>

            <p className="text-base text-zinc-600 leading-relaxed max-w-2xl">
              ArchDraft Studio lets civil engineers, architects, and builders draft Indian residential
              plans with mathematical precision. Configure your Sq. Ft., BHK, and Plot Facing to produce{" "}
              <strong className="text-zinc-900">5 distinct, geometrically verified CAD schemes</strong>{" "}
              per stage — stamped with your own name and title block for print-ready PDF &amp; 4K PNG delivery.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              {user ? (
                <button
                  type="button"
                  onClick={() => onNavigate("/studio")}
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-sm font-bold shadow-sm transition"
                >
                  Open Designing Studio
                  <ArrowRight className="w-4 h-4" />
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={() => onNavigate("/signup")}
                    className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#0F4C5C] hover:bg-[#0A3642] text-white text-sm font-bold shadow-sm transition"
                  >
                    Create Architect Account
                    <ArrowRight className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate("/login")}
                    className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white hover:bg-stone-100 border border-stone-300 text-zinc-800 text-sm font-semibold transition"
                  >
                    <Lock className="w-4 h-4 text-[#B45309]" />
                    Member Login
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={() => onNavigate("/about")}
                className="px-4 py-3 text-sm font-semibold text-zinc-600 hover:text-zinc-900 transition"
              >
                Engineering Methodology →
              </button>
            </div>
          </div>

          <div className="lg:col-span-5 rounded-2xl border border-stone-300 bg-white p-6 space-y-4 shadow-md">
            <div className="flex items-center justify-between border-b border-stone-200 pb-3">
              <span className="text-xs font-bold uppercase tracking-wider text-zinc-800">
                4-Step Drafting Workflow
              </span>
              <span className="text-[11px] font-mono font-semibold text-emerald-700 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5" />±1% Area Verified
              </span>
            </div>

            {[
              {
                icon: Ruler,
                color: "text-[#0F4C5C] bg-stone-100 border-stone-300",
                title: "1. Wall Working Drawings (5 Schemes)",
                desc: '9" Laterite, 6" Block & 4" Brick walls, RCC columns, crimson dimension chains & Schedule of Openings.',
              },
              {
                icon: Sofa,
                color: "text-[#B45309] bg-amber-50 border-amber-200",
                title: "2. Door-Safe Furniture Layouts (5 Schemes)",
                desc: "Classic Family, Space-Saver, Hosting, WFH Ready & Senior-Friendly clearance plans.",
              },
              {
                icon: Zap,
                color: "text-[#0F4C5C] bg-stone-100 border-stone-300",
                title: "3. Electrical & Conduit Wiring (5 Schemes)",
                desc: "Switchboards @ 4'6\", fans, 5A/16A appliance points, AC/UPS & auto-counted Material Schedule.",
              },
              {
                icon: FileText,
                color: "text-zinc-800 bg-stone-100 border-stone-300",
                title: "4. Print-Ready Vector PDF & 4K Sheet Set",
                desc: "4-page Landscape A3 package + 3840×2160 poster stamped with your name & client title block.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="flex items-start gap-3">
                  <div className={`p-2 rounded-lg border shrink-0 ${item.color}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-zinc-900">{item.title}</div>
                    <div className="text-[11px] text-zinc-600 leading-relaxed">{item.desc}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section className="max-w-6xl mx-auto w-full py-12 px-4 lg:px-8 grid grid-cols-1 md:grid-cols-3 gap-5">
        {[
          {
            icon: Layers,
            title: "Your Signature on Every Sheet",
            body: "Every CAD title block, PDF cover, and 4K drawing sheet carries your Architect / Firm Name and Client Name — formatted like an authentic practice deliverable.",
          },
          {
            icon: CheckCircle2,
            title: "Shapely Zero-Overlap Verification",
            body: "Every floor plan passes automated polygon intersection checks, room-to-hall door connectivity checks, and exact outer dimension chain summation.",
          },
          {
            icon: Lock,
            title: "Private Authenticated Workbench",
            body: "Home, About Us, and Privacy pages are visible to everyone, while the CAD Designing Studio and exports are restricted strictly to signed-in users.",
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.title}
              className="rounded-xl border border-stone-300 bg-white p-5 space-y-2.5 shadow-sm"
            >
              <Icon className="w-5 h-5 text-[#0F4C5C]" />
              <h3 className="text-sm font-bold text-zinc-900">{card.title}</h3>
              <p className="text-xs text-zinc-600 leading-relaxed">{card.body}</p>
            </div>
          );
        })}
      </section>
    </div>
  );
};
