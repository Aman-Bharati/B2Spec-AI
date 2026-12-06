import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  FileWarning,
  ShieldAlert,
  UserCheck,
} from "lucide-react";
import { getExportCsvUrl, getExportJsonUrl } from "../api/client";
import type { ProcurementAnalysisReport, SeverityLevel } from "../types/procurement";
import type { ScreenId } from "./Sidebar";
import { SeverityBadge, formatCurrency } from "./StatusBadge";

interface OverviewViewProps {
  report: ProcurementAnalysisReport | null;
  onNavigate: (screen: ScreenId) => void;
}

export function OverviewView({ report, onNavigate }: OverviewViewProps) {
  if (!report) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-10 text-center max-w-2xl mx-auto mt-8">
        <ShieldAlert className="w-10 h-10 text-blue-600 mx-auto mb-3" />
        <h2 className="text-lg font-semibold text-slate-900">No Active Procurement Analysis</h2>
        <p className="text-sm text-slate-600 mt-1 mb-5">
          Upload a project specification PDF and two or more vendor quotation PDFs, or run the
          synthetic demonstration package from Document Upload.
        </p>
        <button
          onClick={() => onNavigate("upload")}
          className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium hover:bg-blue-700"
        >
          Go to Document Upload
        </button>
      </div>
    );
  }

  const rs = report.risk_summary;

  const kpis = [
    {
      label: "Overall Risk",
      value: rs.overall_risk_level,
      sub: `${rs.total_findings} total checks`,
      accent: rs.overall_risk_level === "LOW" ? "text-emerald-700" : "text-rose-700",
    },
    {
      label: "Requirements",
      value: String(rs.total_requirements),
      sub: `${rs.compliant_count} compliant`,
      accent: "text-slate-900",
    },
    {
      label: "Deviations",
      value: String(rs.deviation_count),
      sub: "Technical or excluded",
      accent: rs.deviation_count > 0 ? "text-rose-700" : "text-emerald-700",
    },
    {
      label: "Missing Scope",
      value: String(rs.missing_count),
      sub: "Never treated as included",
      accent: rs.missing_count > 0 ? "text-amber-700" : "text-emerald-700",
    },
    {
      label: "Price Discrepancies",
      value: String(rs.price_discrepancy_count),
      sub: "Qty x Unit Price != Total",
      accent: rs.price_discrepancy_count > 0 ? "text-rose-700" : "text-emerald-700",
    },
    {
      label: "Human Review Queue",
      value: String(rs.human_review_count),
      sub: "Escalated for engineer",
      accent: rs.human_review_count > 0 ? "text-amber-700" : "text-emerald-700",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-bold text-slate-900">{report.project_name}</h1>
            <SeverityBadge severity={rs.overall_risk_level} />
          </div>
          <p className="text-xs text-slate-500 mt-1 font-mono">
            Run {report.run_id} • Spec: {report.spec_filename} • Bids:{" "}
            {report.bid_filenames.join(", ")}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <a
            href={getExportJsonUrl(report.run_id)}
            download={`${report.run_id}_report.json`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" />
            Export JSON
          </a>
          <a
            href={getExportCsvUrl(report.run_id)}
            download={`${report.run_id}_findings.csv`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-900 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </a>
        </div>
      </div>

      {/* Deterministic / LLM Telemetry Banner */}
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-2 max-w-3xl">
          <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold uppercase tracking-wide mr-1.5">
              [{report.telemetry.mode}]
            </span>
            {report.telemetry.disclaimer}
          </div>
        </div>
        <div className="flex items-center gap-4 font-mono text-[11px] text-amber-800 shrink-0">
          <span className="inline-flex items-center gap-1">
            <Clock className="w-3.5 h-3.5" />
            {report.telemetry.elapsed_ms.toFixed(1)} ms
          </span>
          <span>Est. ${report.telemetry.estimated_cost_usd.toFixed(4)}</span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpis.map((k) => (
          <div
            key={k.label}
            className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm"
          >
            <div className="text-xs font-medium text-slate-500">{k.label}</div>
            <div className={`text-2xl font-bold mt-1 ${k.accent}`}>{k.value}</div>
            <div className="text-[11px] text-slate-500 mt-1">{k.sub}</div>
          </div>
        ))}
      </div>

      {/* Vendor Summaries + Human Review Queue */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-blue-600" />
              Vendor Risk & Commercial Summary
            </h2>
            <button
              onClick={() => onNavigate("comparison")}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              View Matrix →
            </button>
          </div>
          <div className="space-y-3">
            {report.vendor_bids.map((vb) => {
              const risk = (rs.vendor_risk_scores[vb.vendor_name] || "MEDIUM") as SeverityLevel;
              return (
                <div
                  key={vb.vendor_name}
                  className="border border-slate-200 rounded-lg p-3.5 bg-slate-50/50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="text-sm font-semibold text-slate-900">{vb.vendor_name}</div>
                      <div className="text-[11px] font-mono text-slate-500">{vb.filename}</div>
                    </div>
                    <SeverityBadge severity={risk} />
                  </div>
                  <div className="grid grid-cols-3 gap-2 mt-3 text-xs">
                    <div>
                      <span className="text-slate-500 block">Computed Total</span>
                      <span className="font-semibold text-slate-900">
                        {formatCurrency(vb.computed_grand_total)}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Missing / Excluded</span>
                      <span className="font-semibold text-slate-900">
                        {vb.missing_scope_count} / {vb.excluded_scope_count}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-500 block">Math Discrepancies</span>
                      <span
                        className={`font-semibold ${
                          vb.price_discrepancy_count > 0 ? "text-rose-700" : "text-emerald-700"
                        }`}
                      >
                        {vb.price_discrepancy_count}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-amber-600" />
              Human-Review Escalation Queue ({report.human_review_queue.length})
            </h2>
            <button
              onClick={() => onNavigate("findings")}
              className="text-xs font-medium text-blue-600 hover:underline"
            >
              Inspect Evidence →
            </button>
          </div>
          {report.human_review_queue.length === 0 ? (
            <p className="text-sm text-slate-500">No items escalated for human review.</p>
          ) : (
            <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
              {report.human_review_queue.map((item) => (
                <div
                  key={item.review_id}
                  className="border border-slate-200 rounded-lg p-3 text-xs bg-white"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-semibold text-slate-900">
                      {item.review_id} • {item.vendor_name} ({item.requirement_id})
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-500">
                        conf {item.confidence.toFixed(2)}
                      </span>
                      <SeverityBadge severity={item.priority} />
                    </div>
                  </div>
                  <p className="text-slate-600 leading-relaxed">{item.reason}</p>
                  {item.evidence[0] && (
                    <div className="mt-1.5 text-[11px] font-mono text-slate-500 flex items-center gap-1">
                      <FileWarning className="w-3 h-3" />
                      {item.evidence[0].filename} (Page {item.evidence[0].page_number})
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
