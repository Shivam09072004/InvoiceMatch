"""InvoiceMatch FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from . import db
from .config import (
    INVOICE_EXTENSIONS,
    MAX_FILE_SIZE,
    PO_EXTENSIONS,
    TESSERACT_CMD,
    llm_configured,
)
from .csv_export import build_csv
from .extract_text import ExtractionError, extract_text_from_bytes
from .matching import compare_documents
from .parser import extract_document
from .schemas import (
    ComparisonResponse,
    HistoryItem,
    RerunRequest,
    refresh_missing_fields,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="InvoiceMatch API", version="1.0.0", lifespan=lifespan)


class VercelPrefixMiddleware:
    """On Vercel the rewrite sends /api/health to /api/index/api/health; remove that prefix."""

    PREFIX = "/api/index"

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path", "")
            if path.startswith(self.PREFIX):
                new_path = path[len(self.PREFIX):] or "/"
                scope = dict(scope)
                scope["path"] = new_path
                scope["raw_path"] = new_path.encode("utf-8")
        await self.asgi_app(scope, receive, send)


app.add_middleware(VercelPrefixMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc: RequestValidationError) -> JSONResponse:
    messages: list[str] = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        message = str(error.get("msg", "Invalid value"))
        messages.append(f"{location}: {message}" if location else message)
    return JSONResponse(status_code=422, content={"detail": "Invalid request. " + "; ".join(messages)})


router = APIRouter(prefix="/api")


async def _read_limited(file: UploadFile, label: str, allowed_extensions: set[str]) -> tuple[str, bytes]:
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=400, detail=f"{label}: no file was sent.")
    extension = Path(filename).suffix.lower()
    if extension not in allowed_extensions:
        allowed = ", ".join(sorted(ext.lstrip(".").upper() for ext in allowed_extensions))
        raise HTTPException(
            status_code=400,
            detail=f"{label}: unsupported file type '{extension or 'none'}'. Allowed types: {allowed}.",
        )
    data = await file.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail=f"{label}: file is larger than 8 MB.")
    if not data:
        raise HTTPException(status_code=400, detail=f"{label}: the file is empty.")
    return filename, data


def _extract_document(data: bytes, filename: str, label: str, doc_type: str):
    try:
        text_result = extract_text_from_bytes(data, filename)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=f"{label}: {exc}") from exc
    return extract_document(text_result.text, doc_type, text_result.method, text_result.warnings)


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "llm_enabled": llm_configured(),
        "ocr_available": TESSERACT_CMD is not None,
        "max_file_size_bytes": MAX_FILE_SIZE,
    }


@router.post("/compare", response_model=ComparisonResponse)
async def compare(
    po_file: UploadFile = File(...),
    invoice_file: UploadFile = File(...),
) -> ComparisonResponse:
    po_name, po_data = await _read_limited(po_file, "Purchase order", PO_EXTENSIONS)
    invoice_name, invoice_data = await _read_limited(invoice_file, "Invoice", INVOICE_EXTENSIONS)

    po_doc = _extract_document(po_data, po_name, "Purchase order", "purchase_order")
    invoice_doc = _extract_document(invoice_data, invoice_name, "Invoice", "invoice")

    result = compare_documents(po_doc, invoice_doc, {})
    now = db.now_iso()
    response = ComparisonResponse(
        comparison_id=uuid4().hex,
        created_at=now,
        updated_at=now,
        po_filename=po_name,
        invoice_filename=invoice_name,
        po=po_doc,
        invoice=invoice_doc,
        result=result,
    )
    db.save_comparison(response)
    return response


@router.post("/compare/rerun", response_model=ComparisonResponse)
def rerun(payload: RerunRequest) -> ComparisonResponse:
    existing = db.get_comparison(payload.comparison_id) if payload.comparison_id else None
    po_doc = refresh_missing_fields(payload.po)
    invoice_doc = refresh_missing_fields(payload.invoice)
    if po_doc.document_type != "purchase_order" or invoice_doc.document_type != "invoice":
        raise HTTPException(
            status_code=422,
            detail="Rerun needs po.document_type='purchase_order' and invoice.document_type='invoice'.",
        )

    result = compare_documents(po_doc, invoice_doc, payload.decisions)
    now = db.now_iso()
    response = ComparisonResponse(
        comparison_id=existing.comparison_id if existing else (payload.comparison_id or uuid4().hex),
        created_at=existing.created_at if existing else now,
        updated_at=now,
        po_filename=existing.po_filename if existing else None,
        invoice_filename=existing.invoice_filename if existing else None,
        po=po_doc,
        invoice=invoice_doc,
        result=result,
    )
    if existing:
        db.update_comparison(response)
    else:
        db.save_comparison(response)
    return response


@router.get("/history", response_model=list[HistoryItem])
def history() -> list[HistoryItem]:
    return db.list_history()


@router.get("/history/{comparison_id}", response_model=ComparisonResponse)
def history_item(comparison_id: str) -> ComparisonResponse:
    stored = db.get_comparison(comparison_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return stored


@router.delete("/history/{comparison_id}")
def history_delete(comparison_id: str) -> dict:
    if not db.delete_comparison(comparison_id):
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return {"deleted": True}


@router.get("/history/{comparison_id}/export.csv")
def export_csv(comparison_id: str) -> Response:
    stored = db.get_comparison(comparison_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    content = build_csv(stored.po, stored.invoice, stored.result)
    filename = f"invoicematch-{comparison_id[:8]}.csv"
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


app.include_router(router)
