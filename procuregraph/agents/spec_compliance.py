"""Core Agent 2 - Specification Compliance: extract requirements and verify vendor submittals."""

from __future__ import annotations

import re
from typing import Optional

from procuregraph.agents.bid_intelligence import normalize_description
from procuregraph.llm_adapter import LLMProviderAdapter
from procuregraph.models import (
    BidLineItem,
    CanonicalRequirement,
    ComplianceFinding,
    ComplianceStatus,
    EvidenceItem,
    ExtractedDocument,
    SeverityLevel,
    VendorBidSummary,
)

_REQ_HEADER_RE = re.compile(
    r"^(?P<id>(?:REQ|SPEC)-\d+)\s*[:|\-]\s*(?P<title>.+)$",
    re.IGNORECASE,
)


def _extract_key_specs(text: str) -> dict[str, str]:
    """Deterministically extract structured technical attributes from requirement or submittal text."""
    specs: dict[str, str] = {}

    seer_m = re.search(r"\b(?:min(?:imum)?\s*)?SEER\s*[:=]?\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if seer_m:
        specs["seer"] = seer_m.group(1)

    eer_m = re.search(r"(?:min(?:imum)?\s*)?\bEER\b\s*[:=]?\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if eer_m:
        specs["eer"] = eer_m.group(1)

    volt_m = re.search(r"\b(208V|230V|460V|480V)(?:\s*/\s*3\s*Ph)?(?:\s*/\s*60\s*Hz)?\b", text, re.IGNORECASE)
    if volt_m:
        specs["voltage"] = volt_m.group(1).upper()

    ref_m = re.search(r"\b(R-454B|R-410A|R-32|R-134a)\b", text, re.IGNORECASE)
    if ref_m:
        specs["refrigerant"] = ref_m.group(1).upper()

    cap_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:Tons?|TR)\b", text, re.IGNORECASE)
    if cap_m:
        specs["capacity_tons"] = cap_m.group(1)

    cfm_m = re.search(r"([\d,]+)\s*CFM\b", text, re.IGNORECASE)
    if cfm_m:
        specs["airflow_cfm"] = cfm_m.group(1).replace(",", "")

    war_m = re.search(r"(\d+)\s*-?\s*year(?:s)?\s+(?:parts\s+and\s+compressor\s+|compressor\s+)?warranty", text, re.IGNORECASE)
    if war_m:
        specs["warranty_years"] = war_m.group(1)

    if re.search(r"\bBACnet(?:/IP|\s+IP)?\b", text, re.IGNORECASE):
        specs["protocol"] = "BACnet"
    elif re.search(r"\bModbus\b", text, re.IGNORECASE):
        specs["protocol"] = "Modbus"

    mat_m = re.search(r"\b(316L?\s+stainless\s+steel|304\s+stainless\s+steel|stainless\s+steel|galvanized\s+steel|copper|aluminum)\b", text, re.IGNORECASE)
    if mat_m:
        specs["material"] = re.sub(r"\s+", " ", mat_m.group(1).lower())

    return specs


def _token_overlap(a: str, b: str) -> float:
    ta = {w for w in normalize_description(a).split() if len(w) > 2}
    tb = {w for w in normalize_description(b).split() if len(w) > 2}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta)


class SpecComplianceAgent:
    """Extracts project requirements and evaluates vendor compliance with traceable citations."""

    def __init__(self, llm_adapter: Optional[LLMProviderAdapter] = None) -> None:
        self.llm_adapter = llm_adapter or LLMProviderAdapter()

    def extract_requirements(self, spec_doc: ExtractedDocument) -> list[CanonicalRequirement]:
        """Extract canonical requirements page-by-page from a specification PDF."""
        requirements: list[CanonicalRequirement] = []
        current: Optional[dict] = None

        def _flush_current() -> None:
            if not current:
                return
            full_text = "\n".join(current["lines"])
            qty_m = re.search(r"Quantity\s*[:=]\s*([\d,.]+)\s*([A-Za-z]+)?", full_text, re.IGNORECASE)
            qty = float(qty_m.group(1).replace(",", "")) if qty_m else None
            unit = (qty_m.group(2) if qty_m and qty_m.group(2) else "EA").upper()
            cat_m = re.search(r"Category\s*[:=]\s*(.+)", full_text, re.IGNORECASE)
            category = cat_m.group(1).strip() if cat_m else "General"
            key_specs = _extract_key_specs(full_text)

            requirements.append(
                CanonicalRequirement(
                    requirement_id=current["id"],
                    category=category,
                    title=current["title"],
                    description=full_text,
                    required_quantity=qty,
                    unit=unit,
                    key_specs=key_specs,
                    evidence=[
                        EvidenceItem(
                            filename=spec_doc.filename,
                            page_number=current["page"],
                            supporting_text=full_text[:600],
                        )
                    ],
                )
            )

        for page in spec_doc.pages:
            for raw_line in page.text.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                header_match = _REQ_HEADER_RE.match(line)
                if header_match:
                    _flush_current()
                    current = {
                        "id": header_match.group("id").upper(),
                        "title": header_match.group("title").strip(),
                        "page": page.page_number,
                        "lines": [line],
                    }
                elif current is not None:
                    # Stop appending if we hit a clear document footer
                    if re.match(r"^Page\s+\d+\s+of\s+\d+$", line, re.IGNORECASE):
                        continue
                    current["lines"].append(line)

        _flush_current()
        return requirements

    def evaluate_vendor(
        self,
        requirements: list[CanonicalRequirement],
        spec_doc: ExtractedDocument,
        bid_summary: VendorBidSummary,
        bid_doc: ExtractedDocument,
    ) -> list[ComplianceFinding]:
        """Evaluate every canonical requirement against a vendor's bid and submittal pages."""
        findings: list[ComplianceFinding] = []

        for idx, req in enumerate(requirements, start=1):
            finding_id = f"FND-{bid_summary.vendor_name[:3].upper()}-{idx:03d}"
            matched_item = self._find_matching_line_item(req, bid_summary.line_items)
            submittal_evidence, submittal_text = self._find_submittal_evidence(req, bid_doc)

            # Check explicit exclusions list
            excluded_in_list = self._check_exclusion_list(req, bid_summary.exclusions)

            # Case 1: Explicitly excluded in line item or exclusions list
            if (matched_item is not None and not matched_item.included) or excluded_in_list:
                ev_list: list[EvidenceItem] = []
                if matched_item and matched_item.evidence:
                    ev_list.extend(matched_item.evidence)
                if excluded_in_list:
                    for ev in bid_summary.evidence:
                        if excluded_in_list.lower() in ev.supporting_text.lower():
                            ev_list.append(ev)
                            break
                if not ev_list and req.evidence:
                    ev_list.extend(req.evidence)

                findings.append(
                    ComplianceFinding(
                        finding_id=finding_id,
                        vendor_name=bid_summary.vendor_name,
                        requirement_id=req.requirement_id,
                        requirement_title=req.title,
                        status="DEVIATION",
                        severity="HIGH",
                        confidence=0.93,
                        evidence=ev_list,
                        human_review_required=True,
                        reasoning=(
                            f"Vendor {bid_summary.vendor_name} explicitly excluded scope for "
                            f"{req.requirement_id} ({req.title}). "
                            f"Exclusion detail: {excluded_in_list or (matched_item.exclusion_note if matched_item else 'Marked excluded')}."
                        ),
                    )
                )
                continue

            # Case 2: Completely absent from both line items and submittal pages -> MISSING
            if matched_item is None and not submittal_text:
                findings.append(
                    ComplianceFinding(
                        finding_id=finding_id,
                        vendor_name=bid_summary.vendor_name,
                        requirement_id=req.requirement_id,
                        requirement_title=req.title,
                        status="MISSING",
                        severity="HIGH",
                        confidence=0.88,
                        evidence=list(req.evidence),
                        human_review_required=True,
                        reasoning=(
                            f"No bid line item or technical submittal reference for {req.requirement_id} "
                            f"({req.title}) was found across {bid_doc.page_count} page(s) of {bid_doc.filename}. "
                            f"Absent items are never treated as included."
                        ),
                    )
                )
                continue

            # Gather evidence from line item and submittal
            combined_evidence: list[EvidenceItem] = []
            if matched_item:
                combined_evidence.extend(matched_item.evidence)
            combined_evidence.extend(submittal_evidence)
            if not combined_evidence:
                combined_evidence.extend(req.evidence)

            vendor_combined_text = "\n".join(
                [matched_item.raw_description if matched_item else "", submittal_text]
            ).strip()

            # Compare deterministic specs & quantity
            status, severity, confidence, mismatches, verified_count = self._compare_specs(
                req=req,
                matched_item=matched_item,
                vendor_text=vendor_combined_text,
            )

            human_review = status in {"DEVIATION", "MISSING", "UNVERIFIED"} or confidence < 0.80
            if matched_item and matched_item.price_discrepancy:
                human_review = True

            if status == "COMPLIANT":
                reasoning = (
                    f"Vendor {bid_summary.vendor_name} meets {req.requirement_id} ({req.title}). "
                    f"Verified {verified_count} technical/quantity attribute(s) against submitted evidence."
                )
            elif status == "DEVIATION":
                reasoning = (
                    f"Technical or scope deviation detected for {req.requirement_id} ({req.title}): "
                    + "; ".join(mismatches)
                )
            else:
                reasoning = (
                    f"Vendor {bid_summary.vendor_name} referenced {req.requirement_id} ({req.title}), "
                    f"but required technical parameters ({', '.join(req.key_specs.keys()) or 'specifications'}) "
                    f"could not be fully verified from submitted text."
                )

            findings.append(
                ComplianceFinding(
                    finding_id=finding_id,
                    vendor_name=bid_summary.vendor_name,
                    requirement_id=req.requirement_id,
                    requirement_title=req.title,
                    status=status,
                    severity=severity,
                    confidence=confidence,
                    evidence=combined_evidence,
                    human_review_required=human_review,
                    reasoning=reasoning,
                )
            )

        return findings

    def _find_matching_line_item(
        self, req: CanonicalRequirement, line_items: list[BidLineItem]
    ) -> Optional[BidLineItem]:
        for item in line_items:
            if item.requirement_id and item.requirement_id.upper() == req.requirement_id.upper():
                return item
        best_item: Optional[BidLineItem] = None
        best_score = 0.0
        for item in line_items:
            score = _token_overlap(req.title, item.normalized_description)
            if score > best_score and score >= 0.45:
                best_score = score
                best_item = item
        return best_item

    def _find_submittal_evidence(
        self, req: CanonicalRequirement, bid_doc: ExtractedDocument
    ) -> tuple[list[EvidenceItem], str]:
        evidence: list[EvidenceItem] = []
        matched_blocks: list[str] = []

        for page in bid_doc.pages:
            lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
            for idx, line in enumerate(lines):
                has_id = req.requirement_id.upper() in line.upper()
                has_title = _token_overlap(req.title, line) >= 0.6
                # Avoid matching pure pipe-delimited pricing rows as submittal text if already captured
                if (has_id or has_title) and "|" not in line:
                    snippet_lines = lines[idx : min(idx + 5, len(lines))]
                    snippet = "\n".join(snippet_lines)
                    matched_blocks.append(snippet)
                    evidence.append(
                        EvidenceItem(
                            filename=bid_doc.filename,
                            page_number=page.page_number,
                            supporting_text=snippet[:500],
                        )
                    )
                    break
        return evidence, "\n".join(matched_blocks)

    def _check_exclusion_list(self, req: CanonicalRequirement, exclusions: list[str]) -> Optional[str]:
        for excl in exclusions:
            if req.requirement_id.upper() in excl.upper():
                return excl
            if _token_overlap(req.title, excl) >= 0.45:
                return excl
        return None

    def _compare_specs(
        self,
        req: CanonicalRequirement,
        matched_item: Optional[BidLineItem],
        vendor_text: str,
    ) -> tuple[ComplianceStatus, SeverityLevel, float, list[str], int]:
        mismatches: list[str] = []
        verified_count = 0

        # Quantity check
        if req.required_quantity is not None and matched_item and matched_item.quantity is not None:
            if matched_item.quantity < req.required_quantity:
                mismatches.append(
                    f"Quantity shortfall: required {req.required_quantity} {req.unit}, "
                    f"quoted {matched_item.quantity} {matched_item.unit}"
                )
            else:
                verified_count += 1

        vendor_specs = _extract_key_specs(vendor_text)
        total_req_specs = len(req.key_specs)

        # Numeric minimum checks
        for num_key in ("seer", "eer", "warranty_years", "capacity_tons", "airflow_cfm"):
            if num_key in req.key_specs:
                req_val = float(req.key_specs[num_key])
                if num_key in vendor_specs:
                    ven_val = float(vendor_specs[num_key])
                    if ven_val < req_val:
                        mismatches.append(
                            f"{num_key.upper()} below specification: required >= {req_val}, submitted {ven_val}"
                        )
                    else:
                        verified_count += 1

        # Exact / categorical checks
        for cat_key in ("voltage", "refrigerant", "protocol", "material"):
            if cat_key in req.key_specs:
                req_val = req.key_specs[cat_key]
                if cat_key in vendor_specs:
                    ven_val = vendor_specs[cat_key]
                    if ven_val.lower() != req_val.lower():
                        mismatches.append(
                            f"{cat_key.capitalize()} mismatch: required '{req_val}', submitted '{ven_val}'"
                        )
                    else:
                        verified_count += 1

        if mismatches:
            # Severity scales with number of mismatches or critical electrical/efficiency deviations
            severity: SeverityLevel = "CRITICAL" if len(mismatches) >= 2 else "HIGH"
            confidence = round(min(0.96, 0.78 + 0.05 * len(mismatches)), 2)
            return "DEVIATION", severity, confidence, mismatches, verified_count

        if total_req_specs == 0:
            if matched_item is not None:
                return "COMPLIANT", "LOW", 0.85, [], max(1, verified_count)
            return "UNVERIFIED", "MEDIUM", 0.55, [], 0

        coverage = verified_count / max(1, total_req_specs)
        if coverage >= 0.5:
            confidence = round(min(0.96, 0.72 + 0.22 * coverage), 2)
            return "COMPLIANT", "LOW", confidence, [], verified_count

        # Mentioned but insufficient technical attributes to verify
        confidence = round(max(0.40, 0.45 + 0.25 * coverage), 2)
        return "UNVERIFIED", "MEDIUM", confidence, [], verified_count
