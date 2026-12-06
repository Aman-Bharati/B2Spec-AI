"""Core Agent 1 - Bid Intelligence: extract, normalize, and math-check vendor bids."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from procuregraph.llm_adapter import LLMProviderAdapter
from procuregraph.models import (
    BidLineItem,
    EvidenceItem,
    ExtractedDocument,
    VendorBidSummary,
)

_ABBREVIATIONS = {
    r"\brtu\b": "rooftop unit",
    r"\bvfd\b": "variable frequency drive",
    r"\bbas\b": "building automation system",
    r"\bahu\b": "air handling unit",
    r"\bchwp\b": "chilled water pump",
    r"\bqty\b": "quantity",
}

_CURRENCY_RE = re.compile(r"\$\s*([\d,]+(?:\.\d{1,2})?)")
_REQ_ID_RE = re.compile(r"\b(REQ-\d+|ITEM-\d+|SPEC-\d+)\b", re.IGNORECASE)
_PIPE_LINE_RE = re.compile(
    r"^\s*(?P<id>(?:REQ|ITEM|SPEC)-\d+)\s*\|\s*"
    r"(?P<desc>[^|]+?)\s*\|\s*"
    r"(?P<qty>[\d,.]+|N/A|-)\s*\|\s*"
    r"(?P<unit>[^|]+?)\s*\|\s*"
    r"(?P<unit_price>\$?[\d,.]+|N/A|EXCLUDED|-)\s*\|\s*"
    r"(?P<total>\$?[\d,.]+|N/A|EXCLUDED|-)"
    r"(?:\s*\|\s*(?P<note>.*))?$",
    re.IGNORECASE,
)


def normalize_description(text: str) -> str:
    """Normalize line-item descriptions for cross-vendor scope comparison."""
    cleaned = re.sub(r"\s+", " ", text.strip().lower())
    for pattern, replacement in _ABBREVIATIONS.items():
        cleaned = re.sub(pattern, replacement, cleaned)
    cleaned = re.sub(r"[^a-z0-9\s\-/]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_number(raw: str | None) -> Optional[float]:
    if not raw:
        return None
    cleaned = raw.strip().replace("$", "").replace(",", "")
    if not cleaned or cleaned.upper() in {"N/A", "EXCLUDED", "-", "TBD"}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _extract_vendor_name(doc: ExtractedDocument) -> str:
    first_page = doc.pages[0].text if doc.pages else ""
    for line in first_page.splitlines()[:15]:
        match = re.match(
            r"^(?:Vendor|Company|Bidder|Submitted\s+By|Quotation\s+From)\s*:\s*(.+)$",
            line.strip(),
            re.IGNORECASE,
        )
        if match:
            return match.group(1).strip()
    return Path(doc.filename).stem.replace("_", " ").title()


class BidIntelligenceAgent:
    """Extracts normalized line items, commercial terms, and deterministic math checks."""

    def __init__(self, llm_adapter: Optional[LLMProviderAdapter] = None) -> None:
        self.llm_adapter = llm_adapter or LLMProviderAdapter()

    def analyze_bid(self, doc: ExtractedDocument) -> VendorBidSummary:
        """Analyze a vendor quotation/submittal PDF page-by-page."""
        vendor_name = _extract_vendor_name(doc)
        line_items: list[BidLineItem] = []
        exclusions: list[str] = []
        assumptions: list[str] = []
        delivery_commitments: list[str] = []
        summary_evidence: list[EvidenceItem] = []
        stated_grand_total: Optional[float] = None

        item_counter = 0

        for page in doc.pages:
            lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
            section = "general"

            for idx, line in enumerate(lines):
                upper = line.upper()

                # Section transitions
                if re.match(r"^(?:EXCLUSIONS|EXCLUDED\s+SCOPE)\s*:?$", upper):
                    section = "exclusions"
                    continue
                if re.match(r"^(?:ASSUMPTIONS|CLARIFICATIONS)\s*:?$", upper):
                    section = "assumptions"
                    continue
                if re.match(r"^(?:DELIVERY|LEAD\s+TIME|SCHEDULE)\s*:?$", upper):
                    section = "delivery"
                    continue
                if re.match(r"^(?:TECHNICAL\s+SUBMITTAL|SPECIFICATION\s+RESPONSE|LINE\s+ITEMS|PRICING)\s*:?$", upper):
                    section = "general"
                    continue

                # Grand total detection
                gt_match = re.match(
                    r"^(?:Grand\s+Total|Total\s+Bid|Total\s+Quotation|Total\s+Price)\s*:\s*\$\s*([\d,]+(?:\.\d{1,2})?)",
                    line,
                    re.IGNORECASE,
                )
                if gt_match:
                    stated_grand_total = _parse_number(gt_match.group(1))
                    summary_evidence.append(
                        EvidenceItem(
                            filename=doc.filename,
                            page_number=page.page_number,
                            supporting_text=line,
                        )
                    )
                    continue

                # Inline section prefixes
                if re.match(r"^Exclusions?\s*:\s*.+", line, re.IGNORECASE):
                    text_val = line.split(":", 1)[1].strip()
                    exclusions.append(text_val)
                    summary_evidence.append(
                        EvidenceItem(filename=doc.filename, page_number=page.page_number, supporting_text=line)
                    )
                    continue
                if re.match(r"^Assumptions?\s*:\s*.+", line, re.IGNORECASE):
                    text_val = line.split(":", 1)[1].strip()
                    assumptions.append(text_val)
                    summary_evidence.append(
                        EvidenceItem(filename=doc.filename, page_number=page.page_number, supporting_text=line)
                    )
                    continue
                if re.match(r"^(?:Delivery|Lead\s+Time)\s*:\s*.+", line, re.IGNORECASE):
                    text_val = line.split(":", 1)[1].strip()
                    delivery_commitments.append(text_val)
                    summary_evidence.append(
                        EvidenceItem(filename=doc.filename, page_number=page.page_number, supporting_text=line)
                    )
                    continue

                # Bullet items under active commercial sections
                if section in {"exclusions", "assumptions", "delivery"} and (
                    line.startswith("-") or line.startswith("*") or re.match(r"^\d+\.", line)
                ):
                    cleaned_bullet = re.sub(r"^[-*\d.\s]+", "", line).strip()
                    if cleaned_bullet:
                        if section == "exclusions":
                            exclusions.append(cleaned_bullet)
                        elif section == "assumptions":
                            assumptions.append(cleaned_bullet)
                        else:
                            delivery_commitments.append(cleaned_bullet)
                        summary_evidence.append(
                            EvidenceItem(
                                filename=doc.filename,
                                page_number=page.page_number,
                                supporting_text=line,
                            )
                        )
                    continue

                # Pipe-delimited structured line item
                pipe_match = _PIPE_LINE_RE.match(line)
                if pipe_match:
                    item_counter += 1
                    req_id = pipe_match.group("id").upper()
                    desc = pipe_match.group("desc").strip()
                    qty = _parse_number(pipe_match.group("qty"))
                    unit = pipe_match.group("unit").strip() or "EA"
                    unit_price = _parse_number(pipe_match.group("unit_price"))
                    stated_total = _parse_number(pipe_match.group("total"))
                    note = (pipe_match.group("note") or "").strip()

                    is_excluded = (
                        "EXCLUDED" in upper
                        or "NOT INCLUDED" in upper
                        or "BY OTHERS" in upper
                    )

                    computed_total: Optional[float] = None
                    price_discrepancy = False
                    discrepancy_amount: Optional[float] = None

                    if not is_excluded and qty is not None and unit_price is not None:
                        computed_total = round(qty * unit_price, 2)
                        if stated_total is not None and abs(computed_total - stated_total) > 0.01:
                            price_discrepancy = True
                            discrepancy_amount = round(stated_total - computed_total, 2)

                    line_items.append(
                        BidLineItem(
                            item_id=f"{vendor_name[:4].upper().strip()}-{item_counter:02d}",
                            requirement_id=req_id,
                            vendor_name=vendor_name,
                            raw_description=desc,
                            normalized_description=normalize_description(desc),
                            quantity=qty,
                            unit=unit,
                            unit_price=unit_price,
                            stated_total=stated_total,
                            computed_total=computed_total,
                            price_discrepancy=price_discrepancy,
                            discrepancy_amount=discrepancy_amount,
                            included=not is_excluded,
                            exclusion_note=note if is_excluded and note else ("Explicitly marked excluded" if is_excluded else None),
                            evidence=[
                                EvidenceItem(
                                    filename=doc.filename,
                                    page_number=page.page_number,
                                    supporting_text=line,
                                )
                            ],
                        )
                    )
                    continue

                # Fallback: key-value line item like "REQ-01: ... Qty: 2 EA Unit Price: $1,000 Total: $2,000"
                req_match = _REQ_ID_RE.search(line)
                if req_match and ("$" in line or "EXCLUDED" in upper or "NOT INCLUDED" in upper):
                    item_counter += 1
                    req_id = req_match.group(1).upper()
                    prices = _CURRENCY_RE.findall(line)
                    qty_match = re.search(r"Qty\s*[:=]?\s*([\d,.]+)\s*([A-Za-z]+)?", line, re.IGNORECASE)
                    qty = _parse_number(qty_match.group(1)) if qty_match else 1.0
                    unit = (qty_match.group(2) if qty_match and qty_match.group(2) else "EA").upper()
                    unit_price = _parse_number(prices[0]) if len(prices) >= 1 else None
                    stated_total = _parse_number(prices[1]) if len(prices) >= 2 else unit_price
                    is_excluded = "EXCLUDED" in upper or "NOT INCLUDED" in upper or "BY OTHERS" in upper

                    computed_total = None
                    price_discrepancy = False
                    discrepancy_amount = None
                    if not is_excluded and qty is not None and unit_price is not None:
                        computed_total = round(qty * unit_price, 2)
                        if stated_total is not None and abs(computed_total - stated_total) > 0.01:
                            price_discrepancy = True
                            discrepancy_amount = round(stated_total - computed_total, 2)

                    line_items.append(
                        BidLineItem(
                            item_id=f"{vendor_name[:4].upper().strip()}-{item_counter:02d}",
                            requirement_id=req_id,
                            vendor_name=vendor_name,
                            raw_description=line,
                            normalized_description=normalize_description(line),
                            quantity=qty,
                            unit=unit,
                            unit_price=unit_price,
                            stated_total=stated_total,
                            computed_total=computed_total,
                            price_discrepancy=price_discrepancy,
                            discrepancy_amount=discrepancy_amount,
                            included=not is_excluded,
                            exclusion_note="Explicitly marked excluded" if is_excluded else None,
                            evidence=[
                                EvidenceItem(
                                    filename=doc.filename,
                                    page_number=page.page_number,
                                    supporting_text=line,
                                )
                            ],
                        )
                    )

        computed_grand_total = round(
            sum(
                (item.computed_total if item.computed_total is not None else (item.stated_total or 0.0))
                for item in line_items
                if item.included
            ),
            2,
        )
        price_discrepancy_count = sum(1 for item in line_items if item.price_discrepancy)
        excluded_scope_count = sum(1 for item in line_items if not item.included)

        return VendorBidSummary(
            vendor_name=vendor_name,
            filename=doc.filename,
            line_items=line_items,
            exclusions=exclusions,
            assumptions=assumptions,
            delivery_commitments=delivery_commitments,
            stated_grand_total=stated_grand_total,
            computed_grand_total=computed_grand_total,
            price_discrepancy_count=price_discrepancy_count,
            missing_scope_count=0,
            excluded_scope_count=excluded_scope_count,
            evidence=summary_evidence,
        )
