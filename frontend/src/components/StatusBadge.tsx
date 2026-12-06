import type { ComplianceStatus, SeverityLevel } from "../types/procurement";

const STATUS_STYLES: Record<ComplianceStatus, string> = {
  COMPLIANT: "bg-emerald-50 text-emerald-700 border-emerald-200",
  DEVIATION: "bg-rose-50 text-rose-700 border-rose-200",
  MISSING: "bg-amber-50 text-amber-800 border-amber-200",
  UNVERIFIED: "bg-slate-100 text-slate-700 border-slate-300",
};

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  LOW: "bg-slate-100 text-slate-700 border-slate-200",
  MEDIUM: "bg-amber-50 text-amber-800 border-amber-200",
  HIGH: "bg-orange-50 text-orange-800 border-orange-200",
  CRITICAL: "bg-rose-100 text-rose-800 border-rose-300",
};

export function StatusBadge({ status }: { status: ComplianceStatus }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border ${STATUS_STYLES[status]}`}
    >
      {status}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: SeverityLevel }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border ${SEVERITY_STYLES[severity]}`}
    >
      {severity}
    </span>
  );
}

export function formatCurrency(val: number | null | undefined): string {
  if (val === null || val === undefined) return "N/A";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
  }).format(val);
}
