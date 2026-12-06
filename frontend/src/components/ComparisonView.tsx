import { AlertTriangle } from "lucide-react";
import type { ProcurementAnalysisReport } from "../types/procurement";
import { SeverityBadge, StatusBadge, formatCurrency } from "./StatusBadge";

interface ComparisonViewProps {
  report: ProcurementAnalysisReport | null;
}

export function ComparisonView({ report }: ComparisonViewProps) {
  if (!report) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-8 text-center text-sm text-slate-600">
        Run or select an analysis to view the Vendor Comparison Matrix and Deviation Register.
      </div>
    );
  }

  const vendorNames = report.vendor_bids.map((v) => v.vendor_name);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Vendor Comparison &amp; Deviation Register</h1>
        <p className="text-xs text-slate-500 mt-1">
          Scope-normalized comparison across equivalent requirements. Absent items are never treated as included.
        </p>
      </div>

      {/* Commercial Summary Table */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-900">Commercial Bid Summaries</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">Vendor</th>
                <th className="px-4 py-3 font-semibold">Stated Total</th>
                <th className="px-4 py-3 font-semibold">Computed Total</th>
                <th className="px-4 py-3 font-semibold">Math Errors</th>
                <th className="px-4 py-3 font-semibold">Missing / Excluded</th>
                <th className="px-4 py-3 font-semibold">Exclusions &amp; Delivery</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {report.vendor_bids.map((vb) => (
                <tr key={vb.vendor_name} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{vb.vendor_name}</div>
                    <div className="font-mono text-[11px] text-slate-500">{vb.filename}</div>
                  </td>
                  <td className="px-4 py-3 font-mono">{formatCurrency(vb.stated_grand_total)}</td>
                  <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                    {formatCurrency(vb.computed_grand_total)}
                  </td>
                  <td className="px-4 py-3">
                    {vb.price_discrepancy_count > 0 ? (
                      <span className="text-rose-700 font-semibold">
                        {vb.price_discrepancy_count} discrepancy
                      </span>
                    ) : (
                      <span className="text-emerald-700">0</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {vb.missing_scope_count} missing / {vb.excluded_scope_count} excluded
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-xs">
                    <div>
                      <span className="font-medium text-slate-700">Exclusions:</span>{" "}
                      {vb.exclusions.join("; ") || "None stated"}
                    </div>
                    <div className="mt-0.5">
                      <span className="font-medium text-slate-700">Delivery:</span>{" "}
                      {vb.delivery_commitments.join("; ") || "Not stated"}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Scope-Normalized Matrix */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50">
          <h2 className="text-sm font-semibold text-slate-900">Scope-Normalized Requirement Matrix</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="px-4 py-3 font-semibold">Req ID</th>
                <th className="px-4 py-3 font-semibold">Requirement</th>
                <th className="px-4 py-3 font-semibold">Spec Qty</th>
                {vendorNames.map((vn) => (
                  <th key={vn} className="px-4 py-3 font-semibold">
                    {vn}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {report.comparison_table.map((row) => (
                <tr key={row.requirement_id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                    {row.requirement_id}
                  </td>
                  <td className="px-4 py-3 text-slate-800 font-medium">{row.requirement_title}</td>
                  <td className="px-4 py-3 font-mono text-slate-600">
                    {row.required_quantity ?? "-"} {row.unit}
                  </td>
                  {vendorNames.map((vn) => {
                    const cell = row.vendor_cells[vn];
                    if (!cell) {
                      return (
                        <td key={vn} className="px-4 py-3 text-slate-400">
                          —
                        </td>
                      );
                    }
                    return (
                      <td key={vn} className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <StatusBadge status={cell.status} />
                          <span className="font-mono text-[11px] text-slate-500">
                            {cell.confidence.toFixed(2)}
                          </span>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-slate-700 flex items-center gap-1.5">
                          <span>
                            {cell.computed_total !== null
                              ? formatCurrency(cell.computed_total)
                              : cell.included
                              ? "N/A"
                              : "EXCLUDED"}
                          </span>
                          {cell.price_discrepancy && (
                            <span className="inline-flex items-center gap-0.5 text-rose-700 font-semibold">
                              <AlertTriangle className="w-3 h-3" />
                              MATH ERR
                            </span>
                          )}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Integrated Deviation Register */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            Deviation &amp; Discrepancy Register ({report.deviation_register.length})
          </h2>
        </div>
        {report.deviation_register.length === 0 ? (
          <div className="p-5 text-sm text-emerald-700">
            No deviations, missing scope, exclusions, or price discrepancies detected.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3 font-semibold">ID</th>
                  <th className="px-4 py-3 font-semibold">Vendor</th>
                  <th className="px-4 py-3 font-semibold">Req</th>
                  <th className="px-4 py-3 font-semibold">Type</th>
                  <th className="px-4 py-3 font-semibold">Severity</th>
                  <th className="px-4 py-3 font-semibold">Summary</th>
                  <th className="px-4 py-3 font-semibold">Citation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {report.deviation_register.map((d) => (
                  <tr key={`${d.finding_id}-${d.deviation_type}`} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-slate-700">{d.finding_id}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{d.vendor_name}</td>
                    <td className="px-4 py-3 font-mono">{d.requirement_id}</td>
                    <td className="px-4 py-3 font-semibold text-slate-800">{d.deviation_type}</td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={d.severity} />
                    </td>
                    <td className="px-4 py-3 text-slate-700 max-w-md">{d.summary}</td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-500">
                      {d.evidence[0]
                        ? `${d.evidence[0].filename} (p.${d.evidence[0].page_number})`
                        : "N/A"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
