"""Generate clearly labeled synthetic procurement PDFs and sample JSON report."""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf as fitz

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from procuregraph.service import ProcurementService


def _write_multipage_pdf(output_path: Path, pages: list[list[str]]) -> None:
    """Render clean, searchable text pages into a PDF using PyMuPDF."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for page_lines in pages:
        page = doc.new_page(width=612, height=792)  # US Letter
        y = 54
        for line in page_lines:
            if y > 740:
                break
            fontsize = 13 if line.startswith("SYNTHETIC") or line.startswith("PROJECT SPECIFICATION") or line.startswith("VENDOR QUOTATION") else 10
            page.insert_text((48, y), line, fontsize=fontsize, fontname="helv")
            y += 16 if fontsize == 10 else 20
    doc.save(str(output_path))
    doc.close()


def generate_all() -> None:
    data_dir = ROOT_DIR / "demo" / "data"

    spec_pages = [
        [
            "PROJECT SPECIFICATION - NORTHBRIDGE CIVIC CENTER HVAC",
            "SYNTHETIC DEMO DATA ONLY - All project names, specs, and vendors are fictional.",
            "Document ID: SPEC-2026-NB-01 | Division 23 Mechanical",
            "",
            "REQ-01: Packaged Rooftop Air Conditioning Units",
            "Category: HVAC Equipment",
            "Quantity: 2 EA",
            "Technical Requirements: Minimum SEER 16.0, 25 Tons cooling capacity, 460V/3Ph/60Hz",
            "electrical supply, R-454B low-GWP refrigerant, minimum 5-year compressor warranty.",
            "Enclosure must support BACnet IP interface.",
            "",
            "REQ-02: Variable Frequency Drives (VFDs) for Supply Fans",
            "Category: Electrical & Drives",
            "Quantity: 4 EA",
            "Technical Requirements: 460V/3Ph/60Hz input, BACnet native communication protocol,",
            "304 stainless steel NEMA 4X enclosure, minimum 2-year warranty.",
        ],
        [
            "PROJECT SPECIFICATION - NORTHBRIDGE CIVIC CENTER HVAC (Page 2)",
            "SYNTHETIC DEMO DATA ONLY - Division 23 Mechanical",
            "",
            "REQ-03: Factory Start-Up and TAB Commissioning",
            "Category: Commissioning",
            "Quantity: 1 LS",
            "Technical Requirements: Certified factory start-up, testing, adjusting, and balancing",
            "report submitted prior to substantial completion.",
            "",
            "REQ-04: Building Automation System (BAS) Controls Integration",
            "Category: Controls",
            "Quantity: 1 LS",
            "Technical Requirements: BACnet IP point mapping, graphics integration, and",
            "functional acceptance testing for all rooftop units and VFDs.",
        ],
    ]

    vendor_a_pages = [
        [
            "VENDOR QUOTATION & SUBMITTAL - SYNTHETIC DEMO DATA",
            "Vendor: Apex Mechanical Systems (Synthetic Demo)",
            "Quote Reference: Q-APEX-2026-019",
            "Delivery: 6 weeks ARO for RTUs; 3 weeks ARO for VFDs",
            "",
            "PRICING SCHEDULE:",
            "REQ-01 | Packaged Rooftop Unit 25 Ton | 2 | EA | $45,000.00 | $90,000.00",
            "REQ-02 | Variable Frequency Drive Assembly | 4 | EA | $3,200.00 | $14,800.00",
            "REQ-03 | Factory Start-Up & TAB Commissioning | 1 | LS | $8,500.00 | $8,500.00",
            "REQ-04 | BAS Controls Integration & Graphics | 1 | LS | $12,000.00 | $12,000.00",
            "",
            "Grand Total: $125,300.00",
            "Assumptions: Crane rigging and roof curb flashing by General Contractor.",
        ],
        [
            "TECHNICAL SUBMITTAL DATA - Apex Mechanical Systems (Synthetic Demo)",
            "",
            "REQ-01 Submittal: Model APX-RTU-25T",
            "25 Tons capacity, SEER 16.5, 460V/3Ph/60Hz, R-454B refrigerant,",
            "5-year compressor warranty, BACnet IP card factory installed.",
            "",
            "REQ-02 Submittal: Model APX-VFD-15HP",
            "460V/3Ph/60Hz, Modbus RTU communication only, galvanized steel enclosure,",
            "2-year standard warranty.",
            "",
            "REQ-03 Submittal: Factory Start-Up & TAB Commissioning",
            "Includes NEBB-certified TAB technician and written commissioning report.",
            "",
            "REQ-04 Submittal: BAS Controls Integration",
            "Full BACnet IP point mapping and operator workstation graphics included.",
        ],
    ]

    vendor_b_pages = [
        [
            "VENDOR QUOTATION & SUBMITTAL - SYNTHETIC DEMO DATA",
            "Vendor: Beacon Industrial Supply (Synthetic Demo)",
            "Quote Reference: Q-BCN-2026-088",
            "Delivery: 8 weeks ARO",
            "",
            "PRICING SCHEDULE:",
            "REQ-01 | Packaged Rooftop Air Conditioning Units | 2 | EA | $47,500.00 | $95,000.00",
            "REQ-02 | Variable Frequency Drives | 4 | EA | $3,400.00 | $13,600.00",
            "REQ-03 | Factory Start-Up & TAB Commissioning | 1 | LS | EXCLUDED | EXCLUDED | By others",
            "",
            "Grand Total: $108,600.00",
            "",
            "EXCLUSIONS:",
            "- REQ-03 Factory Start-Up and TAB Commissioning excluded; to be performed by owner.",
            "- Structural roof steel reinforcement.",
            "ASSUMPTIONS:",
            "- Pricing valid for 30 calendar days from quotation date.",
        ],
        [
            "TECHNICAL SUBMITTAL DATA - Beacon Industrial Supply (Synthetic Demo)",
            "",
            "REQ-01 Submittal: Model BCN-RTU-25",
            "25 Tons, SEER 16.2, 460V/3Ph/60Hz, R-454B refrigerant,",
            "5-year compressor warranty, BACnet IP interface.",
            "",
            "REQ-02 Submittal: Model BCN-VFD-N4X",
            "460V/3Ph/60Hz, BACnet native protocol, 304 stainless steel NEMA 4X enclosure,",
            "2-year warranty.",
        ],
    ]

    spec_pdf = data_dir / "synthetic_project_spec.pdf"
    vendor_a_pdf = data_dir / "synthetic_vendor_a_apex.pdf"
    vendor_b_pdf = data_dir / "synthetic_vendor_b_beacon.pdf"

    _write_multipage_pdf(spec_pdf, spec_pages)
    _write_multipage_pdf(vendor_a_pdf, vendor_a_pages)
    _write_multipage_pdf(vendor_b_pdf, vendor_b_pages)

    service = ProcurementService()
    report = service.analyze_from_paths(
        project_name="Northbridge Civic Center HVAC (Synthetic Demo)",
        spec_path=str(spec_pdf),
        bid_paths=[str(vendor_a_pdf), str(vendor_b_pdf)],
    )
    sample_report_path = ROOT_DIR / "demo" / "sample_report.json"
    sample_report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    print(f"Generated demo PDFs in {data_dir}")
    print(f"Generated sample report at {sample_report_path}")


if __name__ == "__main__":
    generate_all()
