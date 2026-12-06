import { useEffect, useState } from "react";
import { FileText, Search, UserCheck } from "lucide-react";
import type {
  ComplianceFinding,
  ComplianceStatus,
  ProcurementAnalysisReport,
  SeverityLevel,
} from "../types/procurement";
import { SeverityBadge, StatusBadge } from "./StatusBadge";

interface FindingsViewProps {
  report: ProcurementAnalysisReport | null;
}

export function FindingsView({ report }: FindingsViewProps) {
  const [vendorFilter, setVendorFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<ComplianceStatus | "ALL">("ALL");
  const [severityFilter, setSeverityFilter] = useState<SeverityLevel | "ALL">("ALL");
  const [reviewOnly, setReviewOnly] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const findings = report?.findings ?? [];

  const filtered = findings.filter((f) => {
    if (vendorFilter !== "ALL" && f.vendor_name !== vendorFilter) return false;
    if (statusFilter !== "ALL" && f.status !== statusFilter) return false;
    if (severityFilter !== "ALL" && f.severity !== severityFilter) return false;
    if (reviewOnly && !f.human_review_required) return false;
    return true;
  });

  useEffect(() => {
    if (filtered.length > 0 && !filtered.some((f) => f.finding_id === selectedId)) {
      setSelectedId(filtered[0].finding_id);
    } else if (filtered.length === 0) {
      setSelectedId(null);
    }
  }, [filtered, selectedId]);

  if (!report) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-600">
        Run or select an analysis to inspect Compliance Findings and Source PDF Evidence.
      </div>
    );
  }

  const vendors = Array.from(new Set(findings.map((f) => f.vendor_name)));
  const selected: ComplianceFinding | undefined = filtered.find(
    (f) => f.finding_id === selectedId
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Compliance Findings &amp; Source Evidence Viewer
        </h1>
        <p className="text-xs text-slate-500 mt-1">
          Every finding cites its exact source PDF filename, 1-based page number, and extracted text.
        </p>
      </div>

      {/* Filters */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-wrap items-center gap-3 text-xs">
        <div className="flex items-center gap-1.5 text-slate-500 font-medium">
          <Search className="w-3.5 h-3.5" />
          Filters:
        </div>

        <select
          value={vendorFilter}
          onChange={(e) => setVendorFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white text-slate-800"
        >
          <option value="ALL">All Vendors</option>
          {vendors.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as ComplianceStatus | "ALL")}
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white text-slate-800"
        >
          <option value="ALL">All Statuses</option>
          <option value="COMPLIANT">COMPLIANT</option>
          <option value="DEVIATION">DEVIATION</option>
          <option value="MISSING">MISSING</option>
          <option value="UNVERIFIED">UNVERIFIED</option>
        </select>

        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value as SeverityLevel | "ALL")}
          className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white text-slate-800"
        >
          <option value="ALL">All Severities</option>
          <option value="LOW">LOW</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="HIGH">HIGH</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>

        <label className="inline-flex items-center gap-1.5 ml-auto cursor-pointer text-slate-700 font-medium">
          <input
            type="checkbox"
            checked={reviewOnly}
            onChange={(e) => setReviewOnly(e.target.checked)}
            className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
          />
          <UserCheck className="w-3.5 h-3.5 text-amber-600" />
          Human Review Required Only
        </label>
      </div>

      {/* Split Pane: Findings Table + Evidence Viewer */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                <tr>
                  <th className="px-3.5 py-3 font-semibold">Finding</th>
                  <th className="px-3.5 py-3 font-semibold">Vendor</th>
                  <th className="px-3.5 py-3 font-semibold">Req</th>
                  <th className="px-3.5 py-3 font-semibold">Status</th>
                  <th className="px-3.5 py-3 font-semibold">Severity</th>
                  <th className="px-3.5 py-3 font-semibold">Conf</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                      No findings match the selected filters.
                    </td>
                  </tr>
                ) : (
                  filtered.map((f) => {
                    const isSelected = f.finding_id === selectedId;
                    return (
                      <tr
                        key={f.finding_id}
                        onClick={() => setSelectedId(f.finding_id)}
                        className={`cursor-pointer transition-colors ${
                          isSelected ? "bg-blue-50/80" : "hover:bg-slate-50"
                        }`}
                      >
                        <td className="px-3.5 py-3 font-mono font-semibold text-slate-900">
                          {f.finding_id}
                        </td>
                        <td className="px-3.5 py-3 text-slate-800">{f.vendor_name}</td>
                        <td className="px-3.5 py-3 font-mono">{f.requirement_id}</td>
                        <td className="px-3.5 py-3">
                          <StatusBadge status={f.status} />
                        </td>
                        <td className="px-3.5 py-3">
                          <SeverityBadge severity={f.severity} />
                        </td>
                        <td className="px-3.5 py-3 font-mono text-slate-700">
                          {f.confidence.toFixed(2)}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-5 bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
          {!selected ? (
            <div className="text-sm text-slate-500 py-8 text-center">
              Select a finding to inspect its traceable PDF evidence.
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start justify-between gap-2 border-b border-slate-200 pb-3">
                <div>
                  <div className="font-mono text-xs text-slate-500">{selected.finding_id}</div>
                  <h3 className="text-sm font-bold text-slate-900 mt-0.5">
                    {selected.requirement_id} — {selected.requirement_title}
                  </h3>
                  <div className="text-xs text-slate-600 mt-0.5">{selected.vendor_name}</div>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <StatusBadge status={selected.status} />
                  <SeverityBadge severity={selected.severity} />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 rounded-lg p-3 border border-slate-200">
                <div>
                  <span className="text-slate-500 block">Calibrated Confidence</span>
                  <span className="font-mono font-semibold text-slate-900">
                    {(selected.confidence * 100).toFixed(0)}% ({selected.confidence.toFixed(2)})
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Human Escalation</span>
                  <span
                    className={`font-semibold ${
                      selected.human_review_required ? "text-amber-700" : "text-emerald-700"
                    }`}
                  >
                    {selected.human_review_required ? "Required" : "Not Required"}
                  </span>
                </div>
              </div>

              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
                  Agent Reasoning
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{selected.reasoning}</p>
              </div>

              <div className="space-y-2.5">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Traceable PDF Evidence ({selected.evidence.length})
                </div>
                {selected.evidence.map((ev, idx) => (
                  <div
                    key={`${ev.filename}-${ev.page_number}-${idx}`}
                    className="border border-slate-200 rounded-lg overflow-hidden"
                  >
                    <div className="px-3 py-2 bg-slate-100 border-b border-slate-200 flex items-center justify-between text-xs">
                      <span className="font-mono font-medium text-slate-800 flex items-center gap-1.5">
                        <FileText className="w-3.5 h-3.5 text-blue-600" />
                        {ev.filename}
                      </span>
                      <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
                        Page {ev.page_number}
                      </span>
                    </div>
                    <pre className="p-3 text-[11px] font-mono text-slate-800 bg-slate-50 whitespace-pre-wrap break-words leading-relaxed">
                      {ev.supporting_text}
                    </pre>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
