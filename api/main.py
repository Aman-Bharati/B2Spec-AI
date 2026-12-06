"""FastAPI backend for ProcureGraph AI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse

from procuregraph.models import ProcurementAnalysisReport
from procuregraph.pdf_ingest import PDFIngestionError
from procuregraph.service import ProcurementService

app = FastAPI(
    title="B2Spec AI API",
    description="B2Spec AI - Bid-to-Spec Integrity Agent. Every Bid. Every Spec. Verified.",
    version="0.1.0",
)

_service = ProcurementService()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "mode": _service.config.active_mode,
        "provider": _service.config.resolved_provider,
        "model": _service.config.resolved_model_name,
    }


@app.post("/analyze", response_model=ProcurementAnalysisReport)
def analyze_procurement(
    project_name: str = Form("Construction Procurement Package"),
    spec_file: UploadFile = File(...),
    bid_files: list[UploadFile] = File(...),
) -> ProcurementAnalysisReport:
    if len(bid_files) < 1:
        raise HTTPException(status_code=400, detail="Upload at least one vendor bid PDF.")

    try:
        spec_bytes = spec_file.file.read()
        bids_payload = []
        for bf in bid_files:
            bids_payload.append((bf.filename or "vendor_bid.pdf", bf.file.read()))

        return _service.analyze_from_bytes(
            project_name=project_name,
            spec_filename=spec_file.filename or "specification.pdf",
            spec_bytes=spec_bytes,
            bid_files=bids_payload,
        )
    except PDFIngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@app.post("/demo/run", response_model=ProcurementAnalysisReport)
def run_synthetic_demo() -> ProcurementAnalysisReport:
    demo_dir = Path(__file__).resolve().parent.parent / "demo" / "data"
    spec_path = demo_dir / "synthetic_project_spec.pdf"
    bid_a = demo_dir / "synthetic_vendor_a_apex.pdf"
    bid_b = demo_dir / "synthetic_vendor_b_beacon.pdf"
    if not (spec_path.exists() and bid_a.exists() and bid_b.exists()):
        raise HTTPException(
            status_code=404,
            detail="Synthetic demo PDFs not found. Run python demo/generate_demo_data.py first.",
        )
    return _service.analyze_from_paths(
        project_name="Northbridge Civic Center HVAC (Synthetic Demo)",
        spec_path=str(spec_path),
        bid_paths=[str(bid_a), str(bid_b)],
    )


@app.get("/runs")
def list_runs(limit: int = 20) -> list[dict]:
    return _service.store.list_runs(limit=limit)


@app.get("/runs/{run_id}", response_model=ProcurementAnalysisReport)
def get_run(run_id: str) -> ProcurementAnalysisReport:
    report = _service.store.get_report(run_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return report


@app.get("/runs/{run_id}/export/json")
def export_json(run_id: str) -> JSONResponse:
    report = _service.store.get_report(run_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return JSONResponse(content=report.model_dump())


@app.get("/runs/{run_id}/export/csv")
def export_csv(run_id: str) -> PlainTextResponse:
    report = _service.store.get_report(run_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    csv_text = _service.export_findings_csv(report)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={run_id}_findings.csv"},
    )
