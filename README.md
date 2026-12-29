# InvoiceMatch

InvoiceMatch compares a purchase order (PO) with a supplier invoice and flags differences.
Upload the PO (PDF) and the invoice (PDF, PNG or JPG). The app extracts the fields, matches
line items by name, compares prices, quantities and totals with exact `Decimal` maths, and
shows a dashboard. You can edit values, add or remove lines, confirm or reject fuzzy matches,
rerun the comparison, and export the result as CSV.

## Stack

- **frontend/** — Next.js 15 (App Router), TypeScript, Tailwind CSS. Next.js proxies `/api/*`
  to the backend, so the browser only talks to port 3000.
- **backend/** — Python 3.11+, FastAPI, Pydantic, SQLite (comparison history).
- **Text extraction** — `pdfplumber` for digital PDFs, Tesseract OCR for images and scanned PDFs.
- **LLM extraction (optional)** — any OpenAI-compatible chat completions API, set with
  `LLM_API_KEY`, `LLM_MODEL` and `LLM_BASE_URL`. The response is validated with Pydantic.
  Without a key (or when the call fails), the rule-based parser is used.

## Project layout

```
InvoiceMatch/
├─ .env.example              # copy to .env for LLM / OCR / DB settings
├─ .gitignore
├─ README.md
├─ samples/                  # generated sample PDFs, images and one bad file
├─ backend/
│  ├─ requirements.txt
│  ├─ pytest.ini
│  ├─ app/
│  │  ├─ main.py             # FastAPI routes, upload validation, history, CSV download
│  │  ├─ config.py           # env loading, Tesseract detection, limits
│  │  ├─ schemas.py          # Pydantic models, Decimal parsing, missing-field markers
│  │  ├─ extract_text.py     # pdfplumber, OCR for images and scanned PDFs
│  │  ├─ parser.py           # rule-based field / line-item extraction
│  │  ├─ llm.py              # optional OpenAI-compatible extraction + validation
│  │  ├─ matching.py         # fuzzy matching, variant guard, price/qty/total checks
│  │  ├─ csv_export.py       # CSV export with spreadsheet formula escaping
│  │  └─ db.py               # SQLite history
│  ├─ scripts/make_samples.py
│  └─ tests/                 # pytest suite (48 tests)
└─ frontend/
   ├─ app/                   # layout, page, Tailwind CSS
   ├─ components/            # UploadPanel, Dashboard, MatchTable, DocumentEditor, HistoryPanel
   ├─ next.config.mjs        # /api/* rewrite to the backend
   └─ package.json
```

## Requirements (Windows, Git Bash)

- Node.js 20+ and npm
- Python 3.11+ (this project was built with Python 3.11.9 on Windows)
- Tesseract OCR 5.x for images and scanned PDFs. On Windows it is auto-detected at
  `C:\Program Files\Tesseract-OCR\tesseract.exe` even when it is not on `PATH`.
  If yours is elsewhere, set `TESSERACT_CMD` in `.env`.

## Setup

```bash
# 1. Backend dependencies (a virtual environment is recommended)
cd backend
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash; Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
cd ..

# 2. Frontend dependencies
cd frontend
npm install
cd ..

# 3. Local settings (optional)
cp .env.example .env
cp frontend/.env.example frontend/.env.local   # only needed if the backend is not on port 8000
```

`.env` is listed in `.gitignore`, along with `.env.*` (except `.env.example`), `node_modules`,
`.next`, `__pycache__`, `backend/data/` and SQLite files. Never commit real keys.

## Run

Open two terminals in the project folder.

```bash
# Terminal 1 — backend on port 8000
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend on port 3000
cd frontend
npm run dev            # development, or: npm run build && npm start
```

Open **http://localhost:3000**.

The Next.js server rewrites `/api/:path*` to `http://127.0.0.1:8000/api/:path*`
(override with `BACKEND_URL` in `frontend/.env.local`). The backend also allows CORS from
`http://localhost:3000` and `http://127.0.0.1:3000`.

Backend API docs are at http://127.0.0.1:8000/docs.

## How to use

1. Choose a PO PDF and an invoice (PDF, PNG or JPG), then click **Compare documents**.
   Files must be 8 MB or smaller. Bad files get a clear error message.
2. Read the dashboard: status, items matched, price differences, quantity differences and the
   total discrepancy. The **What needs attention** list explains each issue.
3. For fuzzy matches, click **Confirm** or **Reject**. Rejected items become missing/extra items.
4. Edit any field or line item in the two editors, add or remove lines, then click
   **Rerun comparison**. The result is recalculated and saved to history.
5. Click **Export CSV** to download the current result. History is in the right sidebar; click
   an entry to reopen it, or **Remove** to delete it.

## Extraction rules

- **Digital PDF** — `pdfplumber` reads the text layer.
- **Image or scanned PDF** — Tesseract OCR reads the text. OCR results always carry a warning:
  the rupee sign (₹) is often read as an extra digit (for example ₹4500 can become 74500), so
  check the amounts against the original document.
- **Fields** — supplier, number, date (normalised to `YYYY-MM-DD`), currency, items (name,
  quantity, unit price, line total), tax, discount and total.
- **Missing values** — if a value is not clearly present, it stays empty, is marked
  **missing** and puts the comparison into **Review required**. The app never guesses values.
- **Rule-based parser** — expects labelled fields (`Supplier:`, `Invoice Number:`, `Date:`,
  `Tax:`, `Discount:`, `Total:`) and a table with an `Item / Qty / Unit Price / Line Total`
  header, or rows ending in 2–3 numbers. Other layouts may need manual edits or an LLM.
- **LLM extraction** — when `LLM_API_KEY` is set, the backend sends the extracted text to
  `${LLM_BASE_URL}/chat/completions` with `LLM_MODEL`, asks for JSON, and validates it with
  Pydantic. If the key is missing, the request fails, or the JSON is invalid, the backend falls
  back to the rule-based parser and adds a warning.

## Matching and comparison rules

- **Exact name match** — case-insensitive, punctuation-insensitive. The pair is matched and
  its quantity, unit price and line total are compared.
- **Fuzzy match** — name similarity of 0.78 or more creates a *pending* fuzzy match. It does
  not count as matched until you click **Confirm**. **Reject** leaves the PO item as missing
  and the invoice item as extra.
- **Variants are never matched** — capacity (32GB vs 64GB), size (M vs L, XL, or numeric
  `Size 42`) and color are extracted from names. If these attributes differ, or one side states
  a variant and the other does not, the items are never matched, even with a Confirm decision.
  They are listed as missing and extra with a "different variant" explanation.
- **Price differences** — unit price differs, or a line total differs while quantity and unit
  price agree. The row shows the PO value, invoice value, delta and line impact.
- **Quantity differences** — quantity differs on a matched pair.
- **Missing / extra items** — PO items with no invoice match are *Missing on invoice*; invoice
  items with no PO match are *Extra on invoice*.
- **Wrong totals** — for each document the app checks `stated total = sum(line totals, or
  qty × unit price when line total is blank) + tax − discount`. A difference over 0.01 is
  flagged as a wrong total. The PO and invoice totals are also compared; the difference is the
  *total discrepancy* (invoice total − PO total).
- **Money** — every amount is a Python `Decimal` end to end (parsed from text/JSON strings,
  never floats) and serialised as a string in JSON.
- **Status** — `Matched` only when there are no issues at all. Any price/quantity difference,
  missing/extra item, pending fuzzy match, wrong or missing total, or missing value gives
  `Review required`.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Status, OCR availability, whether LLM extraction is enabled |
| `POST` | `/api/compare` | Multipart upload: `po_file`, `invoice_file` |
| `POST` | `/api/compare/rerun` | JSON: `comparison_id`, `po`, `invoice`, `decisions` (`{ "poItemId::invoiceItemId": "confirm" \| "reject" }`) |
| `GET` | `/api/history` | List saved comparisons (newest first) |
| `GET` | `/api/history/{id}` | Load one saved comparison |
| `DELETE` | `/api/history/{id}` | Delete one saved comparison |
| `GET` | `/api/history/{id}/export.csv` | Download CSV for the saved comparison |

Typical error statuses: `400` unsupported or empty file, `413` larger than 8 MB, `422`
unreadable/corrupt file or invalid JSON field, `404` unknown comparison. Errors are returned
as `{"detail": "clear message"}`.

## CSV export

Columns: `status, item, po_quantity, invoice_quantity, po_unit_price, invoice_unit_price,
original_amount, invoiced_amount, difference, reason`. `original_amount` is the PO line amount
(line total, or qty × unit price if the line total is blank), `invoiced_amount` is the invoice
line amount, and `difference` is invoice − PO. The last row is a `TOTAL` summary with the PO
total, invoice total, total discrepancy and all issues. When one side has no amount (missing or
extra item), its amount and the difference stay blank.

The file is UTF-8 with a BOM and CRLF line endings. Every cell that starts with `=`, `+`, `-`,
`@`, tab or carriage return (or starts with whitespace followed by one of those) gets a leading
apostrophe, so spreadsheets treat it as text and do not run it as a formula. This also applies
to negative numbers in the `difference` column (for example `-2000.00` becomes `'-2000.00`).

## Safety

- Document text is treated as data only: the rule parser uses fixed patterns, and the LLM system
  prompt says the document is untrusted data and that instructions inside it must never be
  followed.
- OCR output is always flagged with a visible warning about misread digits and the rupee sign.
- Unreadable, empty, oversized and wrongly typed files return clear errors.
- Secrets live in `.env`, which is git-ignored. The API key is never sent to the frontend.
- Uploaded filenames are reduced to their base name for history and storage.

## Tests and sample files

```bash
cd backend
python -m pytest -q
```

The suite has 48 tests and covers: the required main case, identical files, missing item, extra
item, fuzzy match (confirm and reject), variant mismatches (32GB vs 64GB and size M vs L), wrong
total, missing values, quantity/line-total differences, exact Decimal arithmetic, CSV formula
escaping, OCR for PNG/JPG/scanned PDF, corrupt/empty/oversized/wrong-type files, upload + history
+ rerun + CSV download through the API, and the LLM path (mocked HTTP) including Pydantic
validation and fallback to rules.

Sample files in `samples/` are generated by `cd backend && python scripts/make_samples.py`:

| PO | Invoice | Expected result |
| --- | --- | --- |
| `po_standard.pdf` (Shirts 100 × 200, Jeans 50 × 500, total 45000) | `invoice_price_diff.pdf` (Shirts 100 × 220, Jeans 50 × 500, total 47000) | 2 matched, 1 price difference, 0 quantity differences, discrepancy 2000, **Review required** |
| `po_standard.pdf` | `invoice_identical.pdf` | 2 matched, discrepancy 0, **Matched** |
| `po_standard.pdf` | `invoice_missing_item.pdf` | 1 matched, 1 missing item (Jeans), discrepancy −25000, **Review required** |
| `po_standard.pdf` | `invoice_extra_item.pdf` | 2 matched, 1 extra item (Cap), discrepancy 1000, **Review required** |
| `po_fuzzy.pdf` (Formal Shirt) | `invoice_fuzzy.pdf` (Formal Shirts) | 1 pending fuzzy match; Confirm → **Matched**; Reject → 1 missing + 1 extra |
| `po_variant_capacity.pdf` (Portable SSD 32GB) | `invoice_variant_capacity.pdf` (Portable SSD 64GB) | Never matched: 1 missing, 1 extra, variant note |
| `po_variant_size.pdf` (Cotton Shirt Size M) | `invoice_variant_size.pdf` (Cotton Shirt Size L) | Never matched: 1 missing, 1 extra, variant note |
| `po_standard.pdf` | `invoice_wrong_total.pdf` (lines total 45000, stated total 50000) | 2 matched, wrong invoice total, discrepancy 5000, **Review required** |
| `po_missing_fields.pdf` (no supplier, date, tax, discount; Shirts has no line total) | `invoice_missing_item.pdf` | Missing values marked, not guessed; **Review required** |
| `po_standard.pdf` | `invoice_image.png`, `invoice_image.jpg`, `invoice_scanned.pdf` | OCR with warning; 2 matched, 1 price difference, discrepancy 2000, **Review required** |
| `po_standard.pdf` | `bad.pdf` | Clear error: the file is not a valid PDF |

## Known limits

- The rule-based parser is built for simple, labelled documents and tables. Complex layouts
  (multi-column invoices, wrapped descriptions, merged cells) may need manual edits or an LLM.
- OCR accuracy depends on image quality. The app warns, but it cannot detect every misread digit.
- Variant detection covers capacity (MB/GB/TB), sizes (XS–XXXL and `Size <number>`) and common
  color words. Other attributes are compared by name similarity only.
- Fuzzy matching is greedy one-to-one. Unusual names may need manual edits.
- History is stored in a local SQLite file (`backend/data/invoicematch.db` by default) and is
  not encrypted.
