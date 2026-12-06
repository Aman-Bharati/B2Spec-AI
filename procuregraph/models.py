"""Pydantic v2 data models and evidence schemas for ProcureGraph AI."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


ComplianceStatus = Literal["COMPLIANT", "DEVIATION", "MISSING", "UNVERIFIED"]
SeverityLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class EvidenceItem(BaseModel):
    """Traceable citation pointing to an exact source file, page, and excerpt."""

    filename: str = Field(..., min_length=1)
    page_number: int = Field(..., ge=1)
    supporting_text: str = Field(..., min_length=1)


class PageText(BaseModel):
    """Extracted text for a single PDF page."""

    page_number: int = Field(..., ge=1)
    text: str


class ExtractedDocument(BaseModel):
    """Structured page-by-page representation of an ingested PDF document."""

    filename: str = Field(..., min_length=1)
    doc_type: Literal["specification", "vendor_bid"]
    page_count: int = Field(..., ge=1)
    pages: list[PageText]


class CanonicalRequirement(BaseModel):
    """Normalized project requirement extracted from a specification document."""

    requirement_id: str
    category: str = "General"
    title: str
    description: str
    required_quantity: Optional[float] = None
    unit: str = "EA"
    key_specs: dict[str, str] = Field(default_factory=dict)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class BidLineItem(BaseModel):
    """Normalized vendor quotation line item with deterministic math checks."""

    item_id: str
    requirement_id: Optional[str] = None
    vendor_name: str
    raw_description: str
    normalized_description: str
    quantity: Optional[float] = None
    unit: str = "EA"
    unit_price: Optional[float] = None
    stated_total: Optional[float] = None
    computed_total: Optional[float] = None
    price_discrepancy: bool = False
    discrepancy_amount: Optional[float] = None
    included: bool = True
    exclusion_note: Optional[str] = None
    evidence: list[EvidenceItem] = Field(default_factory=list)


class VendorBidSummary(BaseModel):
    """Normalized vendor bid package summary."""

    vendor_name: str
    filename: str
    line_items: list[BidLineItem] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    delivery_commitments: list[str] = Field(default_factory=list)
    stated_grand_total: Optional[float] = None
    computed_grand_total: float = 0.0
    price_discrepancy_count: int = 0
    missing_scope_count: int = 0
    excluded_scope_count: int = 0
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ComplianceFinding(BaseModel):
    """Mandatory finding schema with traceable evidence and calibrated confidence."""

    finding_id: str
    vendor_name: str
    requirement_id: str
    requirement_title: str = ""
    status: ComplianceStatus
    severity: SeverityLevel
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    human_review_required: bool
    reasoning: str


class ScopeComparisonRow(BaseModel):
    """Cross-vendor scope and pricing comparison for a single canonical requirement."""

    requirement_id: str
    requirement_title: str
    required_quantity: Optional[float] = None
    unit: str = "EA"
    vendor_cells: dict[str, dict[str, Any]] = Field(default_factory=dict)


class DeviationRecord(BaseModel):
    """Entry in the procurement deviation register."""

    finding_id: str
    vendor_name: str
    requirement_id: str
    requirement_title: str
    deviation_type: Literal["DEVIATION", "MISSING", "EXCLUDED", "PRICE_DISCREPANCY", "UNVERIFIED"]
    severity: SeverityLevel
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


class HumanReviewItem(BaseModel):
    """Item escalated to a human procurement reviewer."""

    review_id: str
    finding_id: str
    vendor_name: str
    requirement_id: str
    reason: str
    priority: SeverityLevel
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class RiskSummary(BaseModel):
    """Deterministic aggregate risk summary across all vendors and requirements."""

    overall_risk_level: SeverityLevel
    total_requirements: int
    total_findings: int
    compliant_count: int
    deviation_count: int
    missing_count: int
    unverified_count: int
    price_discrepancy_count: int
    human_review_count: int
    vendor_risk_scores: dict[str, str] = Field(default_factory=dict)


class ModelTelemetry(BaseModel):
    """Honest runtime telemetry for model mode, cost estimate, and latency."""

    mode: Literal["deterministic_demo", "llm_assisted"]
    provider: str
    model_name: str
    estimated_cost_usd: float = Field(..., ge=0.0)
    elapsed_ms: float = Field(..., ge=0.0)
    disclaimer: str


class ProcurementAnalysisReport(BaseModel):
    """Complete end-to-end procurement intelligence report."""

    run_id: str
    created_at: str
    project_name: str
    spec_filename: str
    bid_filenames: list[str]
    telemetry: ModelTelemetry
    requirements: list[CanonicalRequirement]
    vendor_bids: list[VendorBidSummary]
    findings: list[ComplianceFinding]
    comparison_table: list[ScopeComparisonRow]
    deviation_register: list[DeviationRecord]
    risk_summary: RiskSummary
    human_review_queue: list[HumanReviewItem]


class DocumentInput(BaseModel):
    """Input payload for file-path-based analysis or MCP tool calls."""

    file_path: str
    filename: Optional[str] = None
