import React from "react";
import { CheckCircle2 } from "lucide-react";

export interface OptionCardItem {
  id: string;
  title: string;
  tagline: string;
  badgePrimary: string;
  badgeSecondary: string;
  svg: string;
}

interface OptionCardsProps {
  stepLabel: string;
  items: OptionCardItem[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export const OptionCards: React.FC<OptionCardsProps> = ({
  stepLabel,
  items,
  selectedId,
  onSelect,
}) => {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-600">
          {stepLabel} — Select 1 of 5 Aligned Schemes
        </h3>
        <span className="text-[11px] font-mono font-semibold text-[#0F4C5C]">
          Locked to Main Wall Plan
        </span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
        {items.map((item, idx) => {
          const isSelected = item.id === selectedId;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect(item.id)}
              className={`group text-left rounded-xl border p-2.5 transition-all flex flex-col gap-2 ${
                isSelected
                  ? "border-[#0F4C5C] bg-white ring-2 ring-[#0F4C5C]/25 shadow-md"
                  : "border-stone-300 bg-white/85 hover:border-zinc-400 hover:bg-white"
              }`}
            >
              <div className="relative w-full aspect-[1600/1050] rounded-lg overflow-hidden bg-white border border-stone-200">
                <div
                  className="svg-preview-container w-full h-full pointer-events-none"
                  dangerouslySetInnerHTML={{ __html: item.svg }}
                />
                <span className="absolute top-1.5 left-1.5 px-1.5 py-0.5 rounded bg-zinc-900/90 text-[10px] font-mono font-bold text-stone-100">
                  #{idx + 1}
                </span>
                {isSelected && (
                  <span className="absolute top-1.5 right-1.5 text-[#0F4C5C] bg-white rounded-full p-0.5 shadow">
                    <CheckCircle2 className="w-4 h-4" />
                  </span>
                )}
              </div>

              <div className="space-y-1 flex-1">
                <div className="text-xs font-bold text-zinc-900 leading-tight line-clamp-1">
                  {item.title}
                </div>
                <div className="text-[11px] text-zinc-500 leading-snug line-clamp-2">
                  {item.tagline}
                </div>
              </div>

              <div className="flex items-center justify-between gap-1 pt-1.5 border-t border-stone-200 text-[10px] font-mono">
                <span className="px-1.5 py-0.5 rounded bg-stone-100 text-[#0F4C5C] font-semibold truncate border border-stone-200">
                  {item.badgePrimary}
                </span>
                <span className="text-zinc-600 truncate">{item.badgeSecondary}</span>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
