export type ComplianceStatus = "COMPLIANT" | "DEVIATION" | "MISSING" | "UNVERIFIED";
export type SeverityLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface EvidenceItem {
  filename: string;
  page_number: number;
  supporting_text: string;
}

export interface CanonicalRequirement {
  requirement_id: string;
  category: string;
  title: string;
  description: string;
  required_quantity: number | null;
  unit: string;
  key_specs: Record<string, string>;
  evidence: EvidenceItem[];
}

export interface BidLineItem {
  item_id: string;
  requirement_id: string | null;
  vendor_name: string;
  raw_description: string;
  normalized_description: string;
  quantity: number | null;
  unit: string;
  unit_price: number | null;
  stated_total: number | null;
  computed_total: number | null;
  price_discrepancy: boolean;
  discrepancy_amount: number | null;
  included: boolean;
  exclusion_note: string | null;
  evidence: EvidenceItem[];
}

export interface VendorBidSummary {
  vendor_name: string;
  filename: string;
  line_items: BidLineItem[];
  exclusions: string[];
  assumptions: string[];
  delivery_commitments: string[];
  stated_grand_total: number | null;
  computed_grand_total: number;
  price_discrepancy_count: number;
  missing_scope_count: number;
  excluded_scope_count: number;
  evidence: EvidenceItem[];
}

export interface ComplianceFinding {
  finding_id: string;
  vendor_name: string;
  requirement_id: string;
  requirement_title: string;
  status: ComplianceStatus;
  severity: SeverityLevel;
  confidence: number;
  evidence: EvidenceItem[];
  human_review_required: boolean;
  reasoning: string;
}

export interface ScopeComparisonCell {
  status: ComplianceStatus;
  confidence: number;
  finding_id: string | null;
  included: boolean;
  quantity: number | null;
  unit_price: number | null;
  stated_total: number | null;
  computed_total: number | null;
  price_discrepancy: boolean;
}

export interface ScopeComparisonRow {
  requirement_id: string;
  requirement_title: string;
  required_quantity: number | null;
  unit: string;
  vendor_cells: Record<string, ScopeComparisonCell>;
}

export interface DeviationRecord {
  finding_id: string;
  vendor_name: string;
  requirement_id: string;
  requirement_title: string;
  deviation_type: "DEVIATION" | "MISSING" | "EXCLUDED" | "PRICE_DISCREPANCY" | "UNVERIFIED";
  severity: SeverityLevel;
  confidence: number;
  summary: string;
  evidence: EvidenceItem[];
}

export interface HumanReviewItem {
  review_id: string;
  finding_id: string;
  vendor_name: string;
  requirement_id: string;
  reason: string;
  priority: SeverityLevel;
  confidence: number;
  evidence: EvidenceItem[];
}

export interface RiskSummary {
  overall_risk_level: SeverityLevel;
  total_requirements: number;
  total_findings: number;
  compliant_count: number;
  deviation_count: number;
  missing_count: number;
  unverified_count: number;
  price_discrepancy_count: number;
  human_review_count: number;
  vendor_risk_scores: Record<string, string>;
}

export interface ModelTelemetry {
  mode: "deterministic_demo" | "llm_assisted";
  provider: string;
  model_name: string;
  estimated_cost_usd: number;
  elapsed_ms: number;
  disclaimer: string;
}

export interface ProcurementAnalysisReport {
  run_id: string;
  created_at: string;
  project_name: string;
  spec_filename: string;
  bid_filenames: string[];
  telemetry: ModelTelemetry;
  requirements: CanonicalRequirement[];
  vendor_bids: VendorBidSummary[];
  findings: ComplianceFinding[];
  comparison_table: ScopeComparisonRow[];
  deviation_register: DeviationRecord[];
  risk_summary: RiskSummary;
  human_review_queue: HumanReviewItem[];
}

export interface HealthResponse {
  status: string;
  mode: string;
  provider: string;
  model: string;
}

export interface RunSummaryItem {
  run_id: string;
  created_at: string;
  project_name: string;
  spec_filename: string;
  overall_risk_level: SeverityLevel;
}
