# B2Spec AI - Bid-to-Spec Integrity Agent

**Every Bid. Every Spec. Verified.**

*Kaya AI Grand Challenge 2026 - Track 03: Vertical Agents*

B2Spec AI is a construction procurement intelligence agent that ingests project specification PDFs and multiple vendor quotation/submittal PDFs page-by-page, normalizes commercial scope and pricing, evaluates technical compliance against requirements, and produces a traceable deviation register, risk summary, and human-in-the-loop review queue.

> **Synthetic Data Disclosure:** All sample documents in `demo/data/`, company names (*Apex Mechanical Systems*, *Beacon Industrial Supply*), project names (*Northbridge Civic Center*), prices, and specifications in `demo/sample_report.json` are 100% synthetic and created solely for demonstration and testing.

---

## Architecture

- **Shared Service Layer (`procuregraph/service.py`)**: Orchestrates page-by-page PDF ingestion (`procuregraph/pdf_ingest.py`), Core Agent 1, Core Agent 2, cross-vendor joins, SQLite persistence (`procuregraph/storage.py`), and CSV/JSON export. Both the web API/UI and the MCP server invoke this same service layer.
- **Core Agent 1 - Bid Intelligence (`procuregraph/agents/bid_intelligence.py`)**: Extracts vendor line items, normalizes descriptions, quantities, unit prices, totals, exclusions, assumptions, and delivery commitments. Performs deterministic arithmetic checks (`quantity * unit_price` vs `stated_total`) and never treats an absent item as included.
- **Core Agent 2 - Specification Compliance (`procuregraph/agents/spec_compliance.py`)**: Extracts canonical project requirements and evaluates vendor bids/submittals against each requirement, returning `COMPLIANT`, `DEVIATION`, `MISSING`, or `UNVERIFIED` with exact `filename`, `page_number`, `supporting_text`, evidence-derived `confidence`, `severity`, and `human_review_required`.
- **Configurable LLM Adapter (`procuregraph/llm_adapter.py`)**: Inspects environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY` / `GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`). When no API key is configured, runs in clearly labeled **Deterministic Demonstration Mode** (`deterministic-rule-parser-v1`), which is not equivalent to general LLM document understanding on arbitrary unstructured layouts.
- **MCP Server (`mcp_server.py`)**: Official Python MCP SDK (`FastMCP`) exposing `normalize_vendor_bids`, `check_spec_compliance`, and `run_procurement_analysis`.
- **FastAPI Backend (`api/main.py`)** & **Streamlit Dashboard (`ui/app.py`)**.

---

## Setup

```bash
python -m pip install -r requirements.txt
cp .env.example .env  # Optional: add API key for LLM-assisted mode, or leave blank for Deterministic Demo Mode
```

Generate (or regenerate) the synthetic demo PDFs and `demo/sample_report.json`:

```bash
python demo/generate_demo_data.py
```

---

## Running the Application

### 1. Streamlit Procurement Dashboard (UI)
```bash
streamlit run ui/app.py
```
Upload 1 project specification PDF and 2+ vendor quotation PDFs, or click **Load & Run Synthetic Demo** in the sidebar.

### 2. FastAPI Backend (REST API)
```bash
uvicorn api.main:app --reload --port 8000
```
Key endpoints:
- `GET /health`
- `POST /analyze` (multipart form: `project_name`, `spec_file`, `bid_files`)
- `GET /runs` and `GET /runs/{run_id}`
- `GET /runs/{run_id}/export/json` and `GET /runs/{run_id}/export/csv`

### 3. MCP Server (Agent-to-Agent Integration)
```bash
python mcp_server.py
```
Exposes three structured-JSON tools via stdio transport:
- `normalize_vendor_bids(bid_pdf_paths)`
- `check_spec_compliance(spec_pdf_path, bid_pdf_paths)`
- `run_procurement_analysis(spec_pdf_path, bid_pdf_paths, project_name)`

---

## Testing

```bash
pytest -v
```

---

## Model, Cost, and Latency Telemetry

| Mode | Model / Engine | Estimated Cost per Run | Measured Response Time (Demo Package) |
| :--- | :--- | :--- | :--- |
| `deterministic_demo` (default when no API key is set) | `deterministic-rule-parser-v1` | `$0.00` | `~13.7 ms` |
| `llm_assisted` (optional, when API key is configured) | Configurable (`gpt-4o-mini`, `gemini-2.5-flash`, `claude-3-5-haiku-latest`) | Token-dependent (tracked per run in `telemetry.estimated_cost_usd`) | Network/provider dependent |

---

## Known Limitations
- **Scanned / Image-Only PDFs**: PyMuPDF extracts embedded text; image-only PDFs without OCR raise a `PDFIngestionError`.
- **Deterministic Extraction Scope**: In `deterministic_demo` mode (without an LLM API key), extraction relies on structured requirement headers (`REQ-XX: ...`), pipe-delimited or key-value pricing lines, and regex attribute matching, and is not equivalent to general LLM document understanding on arbitrary unstructured layouts.
