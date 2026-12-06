"""Streamlit dashboard for ProcureGraph AI - Bid-to-Spec Integrity."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Ensure repo root is on sys.path when launched via `streamlit run ui/app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from procuregraph.models import ProcurementAnalysisReport
from procuregraph.pdf_ingest import PDFIngestionError
from procuregraph.service import ProcurementService

st.set_page_config(
    page_title="B2Spec AI - Bid-to-Spec Integrity Agent",
    page_icon="🏗️",
    layout="wide",
)

service = ProcurementService()

st.title("B2Spec AI - Bid-to-Spec Integrity Agent")
st.caption(
    "Every Bid. Every Spec. Verified. • Construction Procurement Intelligence • Traceable Evidence"
)

# Sidebar configuration & upload
with st.sidebar:
    st.header("B2Spec AI Setup")
    st.info(
        f"**Mode:** `{service.config.active_mode}`\n\n"
        f"**Provider:** `{service.config.resolved_provider}`\n\n"
        f"**Model:** `{service.config.resolved_model_name}`"
    )

    project_name = st.text_input(
        "Project Name",
        value="Northbridge Civic Center HVAC Package",
    )

    spec_upload = st.file_uploader(
        "1. Project Specification PDF",
        type=["pdf"],
        accept_multiple_files=False,
    )
    bid_uploads = st.file_uploader(
        "2. Vendor Quotation / Submittal PDFs (2+)",
        type=["pdf"],
        accept_multiple_files=True,
    )

    run_uploaded = st.button(
        "Run Bid-to-Spec Analysis",
        type="primary",
        use_container_width=True,
    )

    st.divider()
    st.subheader("Synthetic Demo Package")
    st.caption(
        "All demo companies, prices, and specifications in the sample package are 100% synthetic."
    )
    run_demo = st.button("Load & Run Synthetic Demo", use_container_width=True)

if "report" not in st.session_state:
    st.session_state["report"] = None

if run_uploaded:
    if not spec_upload or not bid_uploads or len(bid_uploads) < 2:
        st.error("Please upload 1 specification PDF and at least 2 vendor quotation PDFs.")
    else:
        with st.spinner("Ingesting PDFs page-by-page and running specialist agents..."):
            try:
                bid_files = [(bf.name, bf.read()) for bf in bid_uploads]
                report = service.analyze_from_bytes(
                    project_name=project_name,
                    spec_filename=spec_upload.name,
                    spec_bytes=spec_upload.read(),
                    bid_files=bid_files,
                )
                st.session_state["report"] = report
            except PDFIngestionError as exc:
                st.error(f"PDF Ingestion Error: {exc}")
            except Exception as exc:
                st.error(f"Analysis failed: {exc}")

if run_demo:
    demo_dir = ROOT_DIR / "demo" / "data"
    spec_path = demo_dir / "synthetic_project_spec.pdf"
    bid_a = demo_dir / "synthetic_vendor_a_apex.pdf"
    bid_b = demo_dir / "synthetic_vendor_b_beacon.pdf"
    if not (spec_path.exists() and bid_a.exists() and bid_b.exists()):
        st.error(
            "Synthetic demo PDFs not found. Run `python demo/generate_demo_data.py` first."
        )
    else:
        with st.spinner("Running B2Spec AI on synthetic demo package..."):
            report = service.analyze_from_paths(
                project_name="Northbridge Civic Center (Synthetic Demo)",
                spec_path=str(spec_path),
                bid_paths=[str(bid_a), str(bid_b)],
            )
            st.session_state["report"] = report

report: ProcurementAnalysisReport | None = st.session_state.get("report")

if report is None:
    st.markdown(
        """
        ### Getting Started
        1. Upload **1 Project Specification PDF** and **2+ Vendor Quotation/Submittal PDFs** in the sidebar, **or**
        2. Click **Load & Run Synthetic Demo** to inspect a pre-seeded construction procurement package.
        """
    )
    st.stop()

# Telemetry & Disclaimer banner
st.warning(report.telemetry.disclaimer)

# Top KPI row (real computed metrics only)
rs = report.risk_summary
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Overall Risk", rs.overall_risk_level)
k2.metric("Requirements", rs.total_requirements)
k3.metric("Deviations", rs.deviation_count)
k4.metric("Missing Scope", rs.missing_count)
k5.metric("Price Discrepancies", rs.price_discrepancy_count)
k6.metric("Human Review Queue", rs.human_review_count)

st.caption(
    f"Run ID: `{report.run_id}` • Mode: `{report.telemetry.mode}` • "
    f"Model: `{report.telemetry.model_name}` • "
    f"Latency: `{report.telemetry.elapsed_ms:.1f} ms` • "
    f"Est. Cost: `${report.telemetry.estimated_cost_usd:.6f}`"
)

tab_comp, tab_findings, tab_dev, tab_review, tab_export = st.tabs(
    [
        "Vendor Comparison",
        "Compliance Findings & Evidence",
        "Deviation Register",
        "Human-Review Queue",
        "Export Report",
    ]
)

with tab_comp:
    st.subheader("Vendor Commercial Summaries")
    summary_rows = []
    for vb in report.vendor_bids:
        summary_rows.append(
            {
                "Vendor": vb.vendor_name,
                "File": vb.filename,
                "Risk": rs.vendor_risk_scores.get(vb.vendor_name, "N/A"),
                "Stated Grand Total": f"${vb.stated_grand_total:,.2f}" if vb.stated_grand_total is not None else "N/A",
                "Computed Grand Total": f"${vb.computed_grand_total:,.2f}",
                "Price Discrepancies": vb.price_discrepancy_count,
                "Missing Scope": vb.missing_scope_count,
                "Excluded Scope": vb.excluded_scope_count,
                "Exclusions": "; ".join(vb.exclusions) or "None stated",
                "Delivery": "; ".join(vb.delivery_commitments) or "Not stated",
            }
        )
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    st.subheader("Scope-Normalized Comparison Matrix")
    comp_rows = []
    for row in report.comparison_table:
        flat: dict = {
            "Requirement ID": row.requirement_id,
            "Requirement": row.requirement_title,
            "Spec Qty": f"{row.required_quantity or '-'} {row.unit}",
        }
        for vname, cell in row.vendor_cells.items():
            price_str = (
                f"${cell['computed_total']:,.2f}"
                if cell.get("computed_total") is not None
                else ("EXCLUDED" if not cell.get("included") else "N/A")
            )
            flag = " [MATH ERR]" if cell.get("price_discrepancy") else ""
            flat[f"{vname} Status"] = f"{cell['status']} ({cell['confidence']:.2f})"
            flat[f"{vname} Total"] = f"{price_str}{flag}"
        comp_rows.append(flat)
    st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

with tab_findings:
    st.subheader("Specification Compliance Findings")
    c1, c2, c3 = st.columns(3)
    vendor_filter = c1.multiselect(
        "Filter by Vendor",
        options=sorted({f.vendor_name for f in report.findings}),
        default=sorted({f.vendor_name for f in report.findings}),
    )
    status_filter = c2.multiselect(
        "Filter by Status",
        options=["COMPLIANT", "DEVIATION", "MISSING", "UNVERIFIED"],
        default=["COMPLIANT", "DEVIATION", "MISSING", "UNVERIFIED"],
    )
    sev_filter = c3.multiselect(
        "Filter by Severity",
        options=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        default=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
    )

    filtered = [
        f
        for f in report.findings
        if f.vendor_name in vendor_filter
        and f.status in status_filter
        and f.severity in sev_filter
    ]

    f_rows = [
        {
            "Finding ID": f.finding_id,
            "Vendor": f.vendor_name,
            "Requirement": f.requirement_id,
            "Title": f.requirement_title,
            "Status": f.status,
            "Severity": f.severity,
            "Confidence": f.confidence,
            "Human Review": f.human_review_required,
        }
        for f in filtered
    ]
    st.dataframe(pd.DataFrame(f_rows), use_container_width=True, hide_index=True)

    st.subheader("Source Evidence Viewer")
    if filtered:
        selected_id = st.selectbox(
            "Select a Finding ID to inspect traceable PDF evidence",
            options=[f.finding_id for f in filtered],
        )
        sel = next(f for f in filtered if f.finding_id == selected_id)
        st.markdown(
            f"**{sel.finding_id}** - `{sel.vendor_name}` • `{sel.requirement_id}` • "
            f"Status: **{sel.status}** • Severity: **{sel.severity}** • "
            f"Confidence: **{sel.confidence:.2f}** • Human Review: **{sel.human_review_required}**"
        )
        st.write(f"**Reasoning:** {sel.reasoning}")
        for idx, ev in enumerate(sel.evidence, start=1):
            with st.expander(
                f"Evidence #{idx}: {ev.filename} - Page {ev.page_number}",
                expanded=True,
            ):
                st.code(ev.supporting_text, language="text")
    else:
        st.info("No findings match the selected filters.")

with tab_dev:
    st.subheader("Deviation & Discrepancy Register")
    if not report.deviation_register:
        st.success("No deviations, missing scope, exclusions, or price discrepancies detected.")
    else:
        dev_rows = [
            {
                "Finding ID": d.finding_id,
                "Vendor": d.vendor_name,
                "Requirement": d.requirement_id,
                "Type": d.deviation_type,
                "Severity": d.severity,
                "Confidence": d.confidence,
                "Summary": d.summary,
                "Citation": (
                    f"{d.evidence[0].filename} (p.{d.evidence[0].page_number})"
                    if d.evidence
                    else "N/A"
                ),
            }
            for d in report.deviation_register
        ]
        st.dataframe(pd.DataFrame(dev_rows), use_container_width=True, hide_index=True)

with tab_review:
    st.subheader("Human-in-the-Loop Escalation Queue")
    if not report.human_review_queue:
        st.success("No items require human escalation.")
    else:
        for item in report.human_review_queue:
            with st.expander(
                f"[{item.priority}] {item.review_id} - {item.vendor_name} / {item.requirement_id} (conf: {item.confidence:.2f})",
                expanded=False,
            ):
                st.write(f"**Reason:** {item.reason}")
                for ev in item.evidence:
                    st.caption(f"Source: `{ev.filename}`, Page {ev.page_number}")
                    st.code(ev.supporting_text, language="text")

with tab_export:
    st.subheader("Download Traceable Reports")
    st.download_button(
        label="Download Full JSON Report",
        data=report.model_dump_json(indent=2),
        file_name=f"{report.run_id}_report.json",
        mime="application/json",
    )
    csv_data = service.export_findings_csv(report)
    st.download_button(
        label="Download Compliance Findings CSV",
        data=csv_data,
        file_name=f"{report.run_id}_findings.csv",
        mime="text/csv",
    )
