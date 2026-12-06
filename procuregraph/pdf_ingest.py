"""Page-by-page PDF ingestion using PyMuPDF (fitz) with malformed-file handling."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
import pymupdf as fitz

from procuregraph.models import ExtractedDocument, PageText


class PDFIngestionError(ValueError):
    """Raised when a PDF file cannot be opened, is empty, or is corrupted."""


def extract_pdf_from_bytes(
    data: bytes,
    filename: str,
    doc_type: Literal["specification", "vendor_bid"],
) -> ExtractedDocument:
    """Extract text page-by-page from raw PDF bytes.

    Preserves 1-based page numbers so every downstream citation maps to an actual PDF page.
    """
    if not data:
        raise PDFIngestionError(f"File '{filename}' is empty (0 bytes).")

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PDFIngestionError(f"Failed to open PDF '{filename}': {exc}") from exc

    try:
        if doc.page_count == 0:
            raise PDFIngestionError(f"PDF '{filename}' contains 0 pages.")

        pages: list[PageText] = []
        non_empty_pages = 0
        for idx in range(doc.page_count):
            page = doc.load_page(idx)
            text = page.get_text("text") or ""
            cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
            if cleaned:
                non_empty_pages += 1
            pages.append(PageText(page_number=idx + 1, text=cleaned))

        if non_empty_pages == 0:
            raise PDFIngestionError(
                f"PDF '{filename}' has {doc.page_count} page(s) but no extractable text "
                "(scanned/image-only PDFs require OCR)."
            )

        return ExtractedDocument(
            filename=filename,
            doc_type=doc_type,
            page_count=doc.page_count,
            pages=pages,
        )
    finally:
        doc.close()


def extract_pdf_from_path(
    file_path: str | Path,
    doc_type: Literal["specification", "vendor_bid"],
    filename: str | None = None,
) -> ExtractedDocument:
    """Read a PDF file from disk and extract text page-by-page."""
    path = Path(file_path)
    if not path.exists():
        raise PDFIngestionError(f"File not found: '{path}'")
    if not path.is_file():
        raise PDFIngestionError(f"Path is not a file: '{path}'")
    data = path.read_bytes()
    return extract_pdf_from_bytes(data, filename or path.name, doc_type=doc_type)
