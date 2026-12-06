"""Comprehensive pytest suite for ProcureGraph AI."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pymupdf as fitz
import pytest
from fastapi import UploadFile

from api.main import analyze_procurement, export_csv, export_json, get_run, health, list_runs
from mcp_server import (
    check_spec_compliance,
    mcp,
    normalize_vendor_bids,
    run_procurement_analysis,
)
from procuregraph.agents.bid_intelligence import normalize_description
from procuregraph.config import AppConfig
from procuregraph.pdf_ingest import PDFIngestionError, extract_pdf_from_bytes, extract_pdf_from_path
from procuregraph.service import ProcurementService
from procuregraph.storage import ProcurementStore

ROOT_DIR = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT_DIR / "demo" / "data"
SPEC_PDF = DEMO_DIR / "synthetic_project_spec.pdf"
BID_A_PDF = DEMO_DIR / "synthetic_vendor_a_apex.pdf"
BID_B_PDF = DEMO_DIR / "synthetic_vendor_b_beacon.pdf"
EXPECTED_FIXTURE = ROOT_DIR / "demo" / "expected_results.json"


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for ln in lines:
        page.insert_text((48, y), ln, fontsize=10)
        y += 15
    data = doc.tobytes()
    doc.close()
    return data


def test_document_extraction_page_by_page() -> None:
    doc = extract_pdf_from_path(SPEC_PDF, doc_type="specification")
    assert doc.filename == "synthetic_project_spec.pdf"
    assert doc.page_count == 2
    assert [p.page_number for p in doc.pages] == [1, 2]
    assert "REQ-01" in doc.pages[0].text
    assert "REQ-03" in doc.pages[1].text


def test_malformed_files_raise_ingestion_error() -> None:
    with pytest.raises(PDFIngestionError):
        extract_pdf_from_bytes(b"", "empty.pdf", doc_type="vendor_bid")

    with pytest.raises(PDFIngestionError):
        extract_pdf_from_bytes(b"not-a-valid-pdf-stream", "corrupt.pdf", doc_type="vendor_bid")

    with pytest.raises(PDFIngestionError):
        extract_pdf_from_path(ROOT_DIR / "does_not_exist.pdf", doc_type="specification")


def test_description_normalization() -> None:
    norm = normalize_description("  2x RTU w/ VFD & BAS  ")
    assert "rooftop unit" in norm
    assert "variable frequency drive" in norm
    assert "building automation system" in norm


def test_price_calculations_and_discrepancy_detection(tmp_path: Path) -> None:
    db_path = str(tmp_path / "test.db")
    service = ProcurementService(
        config=AppConfig("deterministic", "", False, False, False, db_path),
        store=ProcurementStore(db_path),
    )
    report = service.analyze_from_paths(
        project_name="Test Project",
        spec_path=str(SPEC_PDF),
        bid_paths=[str(BID_A_PDF), str(BID_B_PDF)],
    )
    fixture = json.loads(EXPECTED_FIXTURE.read_text(encoding="utf-8"))
    disc_case = fixture["seeded_cases"]["price_discrepancy"]

    apex = next(v for v in report.vendor_bids if v.vendor_name == disc_case["vendor"])
    req02_item = next(it for it in apex.line_items if it.requirement_id == disc_case["requirement_id"])
    assert req02_item.computed_total == disc_case["expected_computed_total"]
    assert req02_item.stated_total == disc_case["expected_stated_total"]
    assert req02_item.price_discrepancy is True
    assert req02_item.discrepancy_amount == disc_case["expected_discrepancy_amount"]


def test_seeded_compliance_deviation_missing_and_excluded(tmp_path: Path) -> None:
    db_path = str(tmp_path / "test.db")
    service = ProcurementService(
        config=AppConfig("deterministic", "", False, False, False, db_path),
        store=ProcurementStore(db_path),
    )
    report = service.analyze_from_paths(
        project_name="Seeded Fixture Test",
        spec_path=str(SPEC_PDF),
        bid_paths=[str(BID_A_PDF), str(BID_B_PDF)],
    )
    fixture = json.loads(EXPECTED_FIXTURE.read_text(encoding="utf-8"))

    def _find(vendor: str, req_id: str):
        return next(f for f in report.findings if f.vendor_name == vendor and f.requirement_id == req_id)

    c_case = fixture["seeded_cases"]["compliant_requirement"]
    assert _find(c_case["vendor"], c_case["requirement_id"]).status == c_case["expected_status"]

    d_case = fixture["seeded_cases"]["technical_deviation"]
    assert _find(d_case["vendor"], d_case["requirement_id"]).status == d_case["expected_status"]

    e_case = fixture["seeded_cases"]["excluded_scope_item"]
    assert _find(e_case["vendor"], e_case["requirement_id"]).status == e_case["expected_status"]

    m_case = fixture["seeded_cases"]["missing_requirement"]
    assert _find(m_case["vendor"], m_case["requirement_id"]).status == m_case["expected_status"]


def test_citation_integrity_confidence_bounds_and_human_escalation(tmp_path: Path) -> None:
    db_path = str(tmp_path / "test.db")
    service = ProcurementService(
        config=AppConfig("deterministic", "", False, False, False, db_path),
        store=ProcurementStore(db_path),
    )
    report = service.analyze_from_paths(
        project_name="Citation Integrity Test",
        spec_path=str(SPEC_PDF),
        bid_paths=[str(BID_A_PDF), str(BID_B_PDF)],
    )

    # Load actual page texts to verify no fabricated citations exist
    page_texts: dict[tuple[str, int], str] = {}
    for doc in [
        extract_pdf_from_path(SPEC_PDF, "specification"),
        extract_pdf_from_path(BID_A_PDF, "vendor_bid"),
        extract_pdf_from_path(BID_B_PDF, "vendor_bid"),
    ]:
        for p in doc.pages:
            page_texts[(doc.filename, p.page_number)] = p.text

    for f in report.findings:
        assert 0.0 <= f.confidence <= 1.0
        assert len(f.evidence) >= 1
        for ev in f.evidence:
            assert (ev.filename, ev.page_number) in page_texts
            # First line of supporting_text must appear in the actual extracted PDF page
            first_line = ev.supporting_text.splitlines()[0].strip()
            assert first_line in page_texts[(ev.filename, ev.page_number)]

        if f.status in {"DEVIATION", "MISSING", "UNVERIFIED"}:
            assert f.human_review_required is True

    assert len(report.human_review_queue) >= 3


def test_absent_item_never_treated_as_included_on_custom_pdfs(tmp_path: Path) -> None:
    spec_bytes = _make_pdf_bytes(
        [
            "REQ-01: Fire Smoke Dampers",
            "Quantity: 10 EA",
            "Technical Requirements: UL555S, 24V actuator",
        ]
    )
    bid_bytes = _make_pdf_bytes(
        [
            "Vendor: Custom Mechanical LLC",
            "REQ-99 | Unrelated Exhaust Fan | 1 | EA | $1,000.00 | $1,000.00",
            "Grand Total: $1,000.00",
        ]
    )
    db_path = str(tmp_path / "custom.db")
    service = ProcurementService(store=ProcurementStore(db_path))
    report = service.analyze_from_bytes(
        project_name="Custom Scope Test",
        spec_filename="custom_spec.pdf",
        spec_bytes=spec_bytes,
        bid_files=[("custom_bid.pdf", bid_bytes)],
    )
    assert len(report.findings) == 1
    assert report.findings[0].status == "MISSING"
    assert report.findings[0].human_review_required is True


def test_mcp_server_tools_and_outputs() -> None:
    tools = mcp._tool_manager.list_tools()
    tool_names = {t.name for t in tools}
    assert {"normalize_vendor_bids", "check_spec_compliance", "run_procurement_analysis"} <= tool_names

    norm_out = normalize_vendor_bids([str(BID_A_PDF), str(BID_B_PDF)])
    assert norm_out["status"] == "ok"
    assert norm_out["vendor_count"] == 2

    comp_out = check_spec_compliance(str(SPEC_PDF), [str(BID_A_PDF), str(BID_B_PDF)])
    assert comp_out["status"] == "ok"
    assert comp_out["requirements_count"] == 4
    assert comp_out["findings_count"] == 8

    full_out = run_procurement_analysis(str(SPEC_PDF), [str(BID_A_PDF), str(BID_B_PDF)], "MCP Run")
    assert full_out["project_name"] == "MCP Run"
    assert len(full_out["deviation_register"]) >= 3


def test_fastapi_endpoints() -> None:
    health_data = health()
    assert health_data["status"] == "ok"

    spec_upload = UploadFile(filename="synthetic_project_spec.pdf", file=io.BytesIO(SPEC_PDF.read_bytes()))
    bid_a_upload = UploadFile(filename="synthetic_vendor_a_apex.pdf", file=io.BytesIO(BID_A_PDF.read_bytes()))
    bid_b_upload = UploadFile(filename="synthetic_vendor_b_beacon.pdf", file=io.BytesIO(BID_B_PDF.read_bytes()))

    report = analyze_procurement(
        project_name="API Test",
        spec_file=spec_upload,
        bid_files=[bid_a_upload, bid_b_upload],
    )
    run_id = report.run_id

    assert any(r["run_id"] == run_id for r in list_runs())
    assert get_run(run_id).run_id == run_id
    assert export_json(run_id).status_code == 200
    csv_resp = export_csv(run_id)
    assert csv_resp.status_code == 200
    assert "finding_id" in csv_resp.body.decode("utf-8")
