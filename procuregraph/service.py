"""Shared service layer invoked by FastAPI, Streamlit UI, and the MCP server."""

from __future__ import annotations

import io
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from procuregraph.agents.bid_intelligence import BidIntelligenceAgent
from procuregraph.agents.spec_compliance import SpecComplianceAgent
from procuregraph.config import AppConfig, load_config
from procuregraph.llm_adapter import LLMProviderAdapter
from procuregraph.models import (
    CanonicalRequirement,
    ComplianceFinding,
    DeviationRecord,
    ExtractedDocument,
    HumanReviewItem,
    ModelTelemetry,
    ProcurementAnalysisReport,
    RiskSummary,
    ScopeComparisonRow,
    SeverityLevel,
    VendorBidSummary,
)
from procuregraph.pdf_ingest import extract_pdf_from_bytes, extract_pdf_from_path
from procuregraph.storage import ProcurementStore


class ProcurementService:
    """Orchestrates PDF ingestion, specialist agents, cross-vendor joins, and reporting."""

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        store: Optional[ProcurementStore] = None,
    ) -> None:
        self.config = config or load_config()
        self.store = store or ProcurementStore(self.config.db_path)

    def normalize_bids_from_paths(self, bid_paths: list[str]) -> list[VendorBidSummary]:
        """Run Core Agent 1 (Bid Intelligence) on one or more vendor PDF paths."""
        adapter = LLMProviderAdapter(self.config)
        agent = BidIntelligenceAgent(adapter)
        summaries: list[VendorBidSummary] = []
        for path in bid_paths:
            doc = extract_pdf_from_path(path, doc_type="vendor_bid")
            summaries.append(agent.analyze_bid(doc))
        return summaries

    def check_spec_compliance_from_paths(
        self, spec_path: str, bid_paths: list[str]
    ) -> tuple[list[CanonicalRequirement], list[ComplianceFinding]]:
        """Run Core Agent 2 (Specification Compliance) on a spec PDF and vendor bid PDFs."""
        adapter = LLMProviderAdapter(self.config)
        bid_agent = BidIntelligenceAgent(adapter)
        spec_agent = SpecComplianceAgent(adapter)

        spec_doc = extract_pdf_from_path(spec_path, doc_type="specification")
        requirements = spec_agent.extract_requirements(spec_doc)

        all_findings: list[ComplianceFinding] = []
        for path in bid_paths:
            bid_doc = extract_pdf_from_path(path, doc_type="vendor_bid")
            bid_summary = bid_agent.analyze_bid(bid_doc)
            findings = spec_agent.evaluate_vendor(requirements, spec_doc, bid_summary, bid_doc)
            all_findings.extend(findings)

        return requirements, all_findings

    def analyze_from_paths(
        self,
        project_name: str,
        spec_path: str,
        bid_paths: list[str],
    ) -> ProcurementAnalysisReport:
        """Run the full end-to-end procurement workflow from disk file paths."""
        spec_p = Path(spec_path)
        spec_doc = extract_pdf_from_path(spec_p, doc_type="specification")
        bid_docs = [extract_pdf_from_path(p, doc_type="vendor_bid") for p in bid_paths]
        return self._run_pipeline(project_name, spec_doc, bid_docs)

    def analyze_from_bytes(
        self,
        project_name: str,
        spec_filename: str,
        spec_bytes: bytes,
        bid_files: list[tuple[str, bytes]],
    ) -> ProcurementAnalysisReport:
        """Run the full end-to-end procurement workflow from uploaded file bytes."""
        spec_doc = extract_pdf_from_bytes(spec_bytes, spec_filename, doc_type="specification")
        bid_docs = [
            extract_pdf_from_bytes(data, fname, doc_type="vendor_bid")
            for fname, data in bid_files
        ]
        return self._run_pipeline(project_name, spec_doc, bid_docs)

    def _run_pipeline(
        self,
        project_name: str,
        spec_doc: ExtractedDocument,
        bid_docs: list[ExtractedDocument],
    ) -> ProcurementAnalysisReport:
        if len(bid_docs) < 1:
            raise ValueError("At least one vendor quotation/submittal PDF is required.")

        t0 = time.perf_counter()
        adapter = LLMProviderAdapter(self.config)
        bid_agent = BidIntelligenceAgent(adapter)
        spec_agent = SpecComplianceAgent(adapter)

        requirements = spec_agent.extract_requirements(spec_doc)
        vendor_bids: list[VendorBidSummary] = []
        all_findings: list[ComplianceFinding] = []

        for bid_doc in bid_docs:
            bid_summary = bid_agent.analyze_bid(bid_doc)
            findings = spec_agent.evaluate_vendor(requirements, spec_doc, bid_summary, bid_doc)
            bid_summary.missing_scope_count = sum(1 for f in findings if f.status == "MISSING")
            vendor_bids.append(bid_summary)
            all_findings.extend(findings)

        comparison_table = self._build_comparison_table(requirements, vendor_bids, all_findings)
        deviation_register = self._build_deviation_register(vendor_bids, all_findings)
        human_review_queue = self._build_human_review_queue(vendor_bids, all_findings)
        risk_summary = self._build_risk_summary(
            requirements, vendor_bids, all_findings, human_review_queue
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        telemetry = ModelTelemetry(
            mode=adapter.config.active_mode,  # type: ignore[arg-type]
            provider=adapter.metrics.provider,
            model_name=adapter.metrics.model_name,
            estimated_cost_usd=adapter.metrics.estimated_cost_usd,
            elapsed_ms=elapsed_ms,
            disclaimer=adapter.disclaimer,
        )

        report = ProcurementAnalysisReport(
            run_id=f"PG-{uuid.uuid4().hex[:10].upper()}",
            created_at=datetime.now(timezone.utc).isoformat(),
            project_name=project_name.strip() or "Untitled Procurement Package",
            spec_filename=spec_doc.filename,
            bid_filenames=[b.filename for b in bid_docs],
            telemetry=telemetry,
            requirements=requirements,
            vendor_bids=vendor_bids,
            findings=all_findings,
            comparison_table=comparison_table,
            deviation_register=deviation_register,
            risk_summary=risk_summary,
            human_review_queue=human_review_queue,
        )
        self.store.save_report(report)
        return report

    def _build_comparison_table(
        self,
        requirements: list[CanonicalRequirement],
        vendor_bids: list[VendorBidSummary],
        findings: list[ComplianceFinding],
    ) -> list[ScopeComparisonRow]:
        finding_map = {(f.vendor_name, f.requirement_id): f for f in findings}
        rows: list[ScopeComparisonRow] = []

        for req in requirements:
            cells: dict[str, dict] = {}
            for bid in vendor_bids:
                f = finding_map.get((bid.vendor_name, req.requirement_id))
                matched_item = next(
                    (
                        it
                        for it in bid.line_items
                        if it.requirement_id and it.requirement_id.upper() == req.requirement_id.upper()
                    ),
                    None,
                )
                cells[bid.vendor_name] = {
                    "status": f.status if f else "MISSING",
                    "confidence": f.confidence if f else 0.0,
                    "finding_id": f.finding_id if f else None,
                    "included": matched_item.included if matched_item else False,
                    "quantity": matched_item.quantity if matched_item else None,
                    "unit_price": matched_item.unit_price if matched_item else None,
                    "stated_total": matched_item.stated_total if matched_item else None,
                    "computed_total": matched_item.computed_total if matched_item else None,
                    "price_discrepancy": matched_item.price_discrepancy if matched_item else False,
                }
            rows.append(
                ScopeComparisonRow(
                    requirement_id=req.requirement_id,
                    requirement_title=req.title,
                    required_quantity=req.required_quantity,
                    unit=req.unit,
                    vendor_cells=cells,
                )
            )
        return rows

    def _build_deviation_register(
        self,
        vendor_bids: list[VendorBidSummary],
        findings: list[ComplianceFinding],
    ) -> list[DeviationRecord]:
        records: list[DeviationRecord] = []
        for f in findings:
            if f.status in {"DEVIATION", "MISSING", "UNVERIFIED"}:
                dev_type = f.status
                if "excluded" in f.reasoning.lower():
                    dev_type = "EXCLUDED"
                records.append(
                    DeviationRecord(
                        finding_id=f.finding_id,
                        vendor_name=f.vendor_name,
                        requirement_id=f.requirement_id,
                        requirement_title=f.requirement_title,
                        deviation_type=dev_type,  # type: ignore[arg-type]
                        severity=f.severity,
                        confidence=f.confidence,
                        summary=f.reasoning,
                        evidence=f.evidence,
                    )
                )

        # Also register deterministic price discrepancies
        for bid in vendor_bids:
            for item in bid.line_items:
                if item.price_discrepancy:
                    records.append(
                        DeviationRecord(
                            finding_id=f"PRC-{item.item_id}",
                            vendor_name=bid.vendor_name,
                            requirement_id=item.requirement_id or item.item_id,
                            requirement_title=item.raw_description,
                            deviation_type="PRICE_DISCREPANCY",
                            severity="HIGH",
                            confidence=0.99,
                            summary=(
                                f"Arithmetic mismatch on {item.item_id}: "
                                f"qty ({item.quantity}) x unit_price (${item.unit_price:,.2f}) = "
                                f"${item.computed_total:,.2f}, but stated total is ${item.stated_total:,.2f} "
                                f"(diff ${item.discrepancy_amount:,.2f})."
                            ),
                            evidence=item.evidence,
                        )
                    )
        return records

    def _build_human_review_queue(
        self,
        vendor_bids: list[VendorBidSummary],
        findings: list[ComplianceFinding],
    ) -> list[HumanReviewItem]:
        queue: list[HumanReviewItem] = []
        counter = 0
        for f in findings:
            if f.human_review_required:
                counter += 1
                queue.append(
                    HumanReviewItem(
                        review_id=f"REV-{counter:03d}",
                        finding_id=f.finding_id,
                        vendor_name=f.vendor_name,
                        requirement_id=f.requirement_id,
                        reason=f.reasoning,
                        priority=f.severity,
                        confidence=f.confidence,
                        evidence=f.evidence,
                    )
                )
        for bid in vendor_bids:
            for item in bid.line_items:
                if item.price_discrepancy:
                    counter += 1
                    queue.append(
                        HumanReviewItem(
                            review_id=f"REV-{counter:03d}",
                            finding_id=f"PRC-{item.item_id}",
                            vendor_name=bid.vendor_name,
                            requirement_id=item.requirement_id or item.item_id,
                            reason=(
                                f"Price discrepancy of ${item.discrepancy_amount:,.2f} "
                                f"(computed ${item.computed_total:,.2f} vs stated ${item.stated_total:,.2f})."
                            ),
                            priority="HIGH",
                            confidence=0.99,
                            evidence=item.evidence,
                        )
                    )
        return queue

    def _build_risk_summary(
        self,
        requirements: list[CanonicalRequirement],
        vendor_bids: list[VendorBidSummary],
        findings: list[ComplianceFinding],
        review_queue: list[HumanReviewItem],
    ) -> RiskSummary:
        compliant = sum(1 for f in findings if f.status == "COMPLIANT")
        deviations = sum(1 for f in findings if f.status == "DEVIATION")
        missing = sum(1 for f in findings if f.status == "MISSING")
        unverified = sum(1 for f in findings if f.status == "UNVERIFIED")
        price_disc = sum(b.price_discrepancy_count for b in vendor_bids)

        vendor_scores: dict[str, str] = {}
        for bid in vendor_bids:
            v_findings = [f for f in findings if f.vendor_name == bid.vendor_name]
            has_crit = any(f.severity == "CRITICAL" for f in v_findings)
            issues = sum(1 for f in v_findings if f.status != "COMPLIANT") + bid.price_discrepancy_count
            if has_crit or issues >= 3:
                vendor_scores[bid.vendor_name] = "HIGH"
            elif issues >= 1:
                vendor_scores[bid.vendor_name] = "MEDIUM"
            else:
                vendor_scores[bid.vendor_name] = "LOW"

        overall: SeverityLevel = "LOW"
        if any(f.severity == "CRITICAL" for f in findings):
            overall = "CRITICAL"
        elif deviations + missing + price_disc >= 2:
            overall = "HIGH"
        elif deviations + missing + unverified + price_disc >= 1:
            overall = "MEDIUM"

        return RiskSummary(
            overall_risk_level=overall,
            total_requirements=len(requirements),
            total_findings=len(findings),
            compliant_count=compliant,
            deviation_count=deviations,
            missing_count=missing,
            unverified_count=unverified,
            price_discrepancy_count=price_disc,
            human_review_count=len(review_queue),
            vendor_risk_scores=vendor_scores,
        )

    @staticmethod
    def export_findings_csv(report: ProcurementAnalysisReport) -> str:
        """Export compliance findings to CSV using pandas."""
        rows = []
        for f in report.findings:
            first_ev = f.evidence[0] if f.evidence else None
            rows.append(
                {
                    "finding_id": f.finding_id,
                    "vendor_name": f.vendor_name,
                    "requirement_id": f.requirement_id,
                    "requirement_title": f.requirement_title,
                    "status": f.status,
                    "severity": f.severity,
                    "confidence": f.confidence,
                    "human_review_required": f.human_review_required,
                    "evidence_file": first_ev.filename if first_ev else "",
                    "evidence_page": first_ev.page_number if first_ev else "",
                    "evidence_text": first_ev.supporting_text.replace("\n", " ") if first_ev else "",
                    "reasoning": f.reasoning,
                }
            )
        df = pd.DataFrame(rows)
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return buf.getvalue()
