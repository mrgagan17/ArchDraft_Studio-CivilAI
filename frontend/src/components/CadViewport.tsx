import React, { useRef, useState } from "react";
import {
  Download,
  FileImage,
  Layers,
  Maximize2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

interface CadViewportProps {
  svgMarkup: string;
  title: string;
  activeSheet: "wall" | "furniture" | "electrical";
  canShowFurniture: boolean;
  canShowElectrical: boolean;
  onSelectSheetView?: (sheet: "wall" | "furniture" | "electrical") => void;
  onDownloadSheet: (sheet: "wall" | "furniture" | "electrical", format: "svg" | "png") => void;
  downloadingKey: string | null;
}

export const CadViewport: React.FC<CadViewportProps> = ({
  svgMarkup,
  title,
  activeSheet,
  canShowFurniture,
  canShowElectrical,
  onSelectSheetView,
  onDownloadSheet,
  downloadingKey,
}) => {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const lastPos = useRef({ x: 0, y: 0 });

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY < 0 ? 0.12 : -0.12;
    setZoom((z) => Math.min(3.5, Math.max(0.45, +(z + delta).toFixed(2))));
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    setDragging(true);
    lastPos.current = { x: e.clientX, y: e.clientY };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!dragging) return;
    const dx = e.clientX - lastPos.current.x;
    const dy = e.clientY - lastPos.current.y;
    lastPos.current = { x: e.clientX, y: e.clientY };
    setPan((p) => ({ x: p.x + dx, y: p.y + dy }));
  };

  const resetView = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  return (
    <div className="flex flex-col h-full rounded-xl border border-stone-300 bg-white overflow-hidden shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-stone-50 border-b border-stone-200">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-[#0F4C5C]/10 border border-[#0F4C5C]/25 text-[#0F4C5C] text-xs font-bold tracking-wide">
            <Layers className="w-3.5 h-3.5" />
            {title}
          </span>

          {onSelectSheetView && (
            <div className="flex items-center bg-stone-200/70 rounded-lg p-0.5 border border-stone-300">
              <button
                type="button"
                onClick={() => onSelectSheetView("wall")}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition ${
                  activeSheet === "wall"
                    ? "bg-[#18181B] text-white shadow-sm"
                    : "text-zinc-600 hover:text-zinc-900"
                }`}
              >
                Walls
              </button>
              <button
                type="button"
                disabled={!canShowFurniture}
                onClick={() => onSelectSheetView("furniture")}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition ${
                  activeSheet === "furniture"
                    ? "bg-[#B45309] text-white shadow-sm"
                    : canShowFurniture
                    ? "text-zinc-600 hover:text-zinc-900"
                    : "text-zinc-400 cursor-not-allowed"
                }`}
              >
                + Furniture
              </button>
              <button
                type="button"
                disabled={!canShowElectrical}
                onClick={() => onSelectSheetView("electrical")}
                className={`px-2.5 py-1 rounded-md text-xs font-semibold transition ${
                  activeSheet === "electrical"
                    ? "bg-[#0F4C5C] text-white shadow-sm"
                    : canShowElectrical
                    ? "text-zinc-600 hover:text-zinc-900"
                    : "text-zinc-400 cursor-not-allowed"
                }`}
              >
                + Electrical
              </button>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          <div className="flex items-center bg-white rounded-lg border border-stone-300 px-1 py-0.5">
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(0.45, +(z - 0.2).toFixed(2)))}
              className="p-1.5 text-zinc-600 hover:text-zinc-900"
              title="Zoom Out"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <span className="px-2 text-xs font-mono text-zinc-700 min-w-[48px] text-center">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(3.5, +(z + 0.2).toFixed(2)))}
              className="p-1.5 text-zinc-600 hover:text-zinc-900"
              title="Zoom In"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={resetView}
              className="p-1.5 text-zinc-600 hover:text-zinc-900 border-l border-stone-200 ml-0.5"
              title="Fit to Viewport"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          </div>

          <button
            type="button"
            disabled={downloadingKey === `${activeSheet}-svg`}
            onClick={() => onDownloadSheet(activeSheet, "svg")}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-white hover:bg-stone-100 text-zinc-800 text-xs font-semibold border border-stone-300 transition disabled:opacity-50"
          >
            <Download className="w-3.5 h-3.5 text-[#0F4C5C]" />
            SVG
          </button>
          <button
            type="button"
            disabled={downloadingKey === `${activeSheet}-png`}
            onClick={() => onDownloadSheet(activeSheet, "png")}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-white hover:bg-stone-100 text-zinc-800 text-xs font-semibold border border-stone-300 transition disabled:opacity-50"
          >
            <FileImage className="w-3.5 h-3.5 text-[#B45309]" />
            PNG
          </button>
        </div>
      </div>

      <div
        className="relative flex-1 cad-grid-bg overflow-hidden cursor-grab active:cursor-grabbing select-none flex items-center justify-center p-4"
        onWheel={handleWheel}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={() => setDragging(false)}
        onMouseLeave={() => setDragging(false)}
      >
        <div
          className="transition-transform duration-75 ease-out shadow-2xl rounded-sm overflow-hidden border border-zinc-700 bg-white max-w-full max-h-full"
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            transformOrigin: "center center",
            width: "min(100%, 1040px)",
            aspectRatio: "1600 / 1050",
          }}
        >
          <div
            className="svg-preview-container w-full h-full"
            dangerouslySetInnerHTML={{ __html: svgMarkup }}
          />
        </div>
        <div className="absolute bottom-3 left-4 text-[11px] font-mono text-zinc-300 bg-zinc-900/85 px-2.5 py-1 rounded border border-zinc-700 pointer-events-none">
          Scroll to zoom • Drag to pan • Vector CAD Sheet
        </div>
      </div>
    </div>
  );
};
