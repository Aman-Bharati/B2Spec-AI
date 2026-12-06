"""Official Python MCP Server exposing ProcureGraph AI agents as callable tools."""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from procuregraph.service import ProcurementService

mcp = FastMCP("B2Spec AI")
_service = ProcurementService()


@mcp.tool()
def normalize_vendor_bids(bid_pdf_paths: list[str]) -> dict[str, Any]:
    """Extract and normalize vendor quotation PDFs into structured line items, totals, and exclusions.

    Args:
        bid_pdf_paths: List of local file paths to vendor quotation/submittal PDFs.
    """
    summaries = _service.normalize_bids_from_paths(bid_pdf_paths)
    return {
        "status": "ok",
        "vendor_count": len(summaries),
        "vendors": [s.model_dump() for s in summaries],
    }


@mcp.tool()
def check_spec_compliance(spec_pdf_path: str, bid_pdf_paths: list[str]) -> dict[str, Any]:
    """Evaluate vendor bids/submittals against a project specification PDF with page-level citations.

    Args:
        spec_pdf_path: Local file path to the project specification PDF.
        bid_pdf_paths: List of local file paths to vendor quotation/submittal PDFs.
    """
    requirements, findings = _service.check_spec_compliance_from_paths(spec_pdf_path, bid_pdf_paths)
    return {
        "status": "ok",
        "requirements_count": len(requirements),
        "findings_count": len(findings),
        "requirements": [r.model_dump() for r in requirements],
        "findings": [f.model_dump() for f in findings],
    }


@mcp.tool()
def run_procurement_analysis(
    spec_pdf_path: str,
    bid_pdf_paths: list[str],
    project_name: str = "Construction Procurement Package",
) -> dict[str, Any]:
    """Run full end-to-end Bid-to-Spec procurement intelligence analysis and return the complete report.

    Args:
        spec_pdf_path: Local file path to the project specification PDF.
        bid_pdf_paths: List of local file paths to at least two vendor quotation/submittal PDFs.
        project_name: Human-readable project name for the analysis run.
    """
    report = _service.analyze_from_paths(
        project_name=project_name,
        spec_path=spec_pdf_path,
        bid_paths=bid_pdf_paths,
    )
    return report.model_dump()


if __name__ == "__main__":
    mcp.run()
