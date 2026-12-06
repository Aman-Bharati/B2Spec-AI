import {
  FileCheck2,
  GitCompare,
  LayoutDashboard,
  ShieldCheck,
  UploadCloud,
  History,
} from "lucide-react";
import type { HealthResponse, RunSummaryItem } from "../types/procurement";
import { SeverityBadge } from "./StatusBadge";

export type ScreenId = "overview" | "upload" | "comparison" | "findings";

interface SidebarProps {
  activeScreen: ScreenId;
  onNavigate: (screen: ScreenId) => void;
  health: HealthResponse | null;
  runs: RunSummaryItem[];
  activeRunId: string | null;
  onSelectRun: (runId: string) => void;
}

const NAV_ITEMS: { id: ScreenId; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Executive Overview", icon: LayoutDashboard },
  { id: "upload", label: "Document Upload", icon: UploadCloud },
  { id: "comparison", label: "Vendor Comparison", icon: GitCompare },
  { id: "findings", label: "Compliance & Evidence", icon: FileCheck2 },
];

export function Sidebar({
  activeScreen,
  onNavigate,
  health,
  runs,
  activeRunId,
  onSelectRun,
}: SidebarProps) {
  return (
    <aside className="w-64 shrink-0 bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800 min-h-screen">
      <div className="px-5 py-5 border-b border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-white">B2Spec AI</div>
            <div className="text-[11px] text-slate-400 leading-tight">
              Every Bid. Every Spec. Verified.
            </div>
          </div>
        </div>
      </div>

      <nav className="p-3 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeScreen === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? "bg-blue-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="px-4 pt-4 pb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
        <History className="w-3.5 h-3.5" />
        <span>Recent Runs</span>
      </div>
      <div className="flex-1 overflow-y-auto px-3 pb-4 space-y-1">
        {runs.length === 0 ? (
          <p className="text-xs text-slate-500 px-2 py-1">No analysis runs yet.</p>
        ) : (
          runs.slice(0, 8).map((r) => (
            <button
              key={r.run_id}
              onClick={() => onSelectRun(r.run_id)}
              className={`w-full text-left px-2.5 py-2 rounded-md text-xs transition-colors border ${
                activeRunId === r.run_id
                  ? "bg-slate-800 border-slate-700 text-white"
                  : "border-transparent text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-mono text-[11px] truncate">{r.run_id}</span>
                <SeverityBadge severity={r.overall_risk_level} />
              </div>
              <div className="truncate text-slate-300 mt-0.5">{r.project_name}</div>
            </button>
          ))
        )}
      </div>

      <div className="p-4 border-t border-slate-800 bg-slate-950/50 text-xs">
        <div className="flex items-center justify-between mb-1">
          <span className="text-slate-400">Engine Mode</span>
          <span
            className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
              health?.mode === "llm_assisted"
                ? "bg-emerald-900/60 text-emerald-300"
                : "bg-amber-900/60 text-amber-300"
            }`}
          >
            {health?.mode ?? "connecting..."}
          </span>
        </div>
        <div className="text-[11px] text-slate-500 font-mono truncate">
          {health?.model ?? "FastAPI /api"}
        </div>
      </div>
    </aside>
  );
}
