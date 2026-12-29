"""Read text from PDFs (pdfplumber), images and scanned PDFs (Tesseract OCR)."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber
import pytesseract
from PIL import Image, UnidentifiedImageError

from .config import TESSERACT_CMD

OCR_WARNING = (
    "Text was read with OCR. Check every number before you trust it. "
    "The rupee sign (₹) is often read as an extra digit, so ₹4500 can become 74500. "
    "Compare the extracted amounts with the original document."
)

MIN_DIGITAL_TEXT_CHARS = 30


class ExtractionError(Exception):
    """A user-facing error for files that cannot be read."""


@dataclass
class TextResult:
    text: str
    method: str  # "pdfplumber" or "ocr"
    warnings: list[str] = field(default_factory=list)
    page_count: int = 1


def _configure_tesseract() -> None:
    if TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def _ocr_image(image: Image.Image) -> str:
    _configure_tesseract()
    if TESSERACT_CMD is None and not pytesseract.pytesseract.tesseract_cmd:
        raise ExtractionError(
            "Tesseract OCR is not installed or not found. Install Tesseract, or set "
            "TESSERACT_CMD in .env to the tesseract executable path."
        )
    try:
        return pytesseract.image_to_string(image, lang="eng", config="--oem 3 --psm 6")
    except pytesseract.TesseractNotFoundError as exc:
        raise ExtractionError(
            "Tesseract OCR is not installed or not found. Install Tesseract, or set "
            "TESSERACT_CMD in .env to the tesseract executable path."
        ) from exc
    except pytesseract.TesseractError as exc:
        raise ExtractionError(f"OCR failed on this file: {exc}") from exc


def extract_text_from_bytes(data: bytes, filename: str) -> TextResult:
    if not data:
        raise ExtractionError("The file is empty.")
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        return _extract_pdf(data)
    if extension in {".png", ".jpg", ".jpeg"}:
        return _extract_image(data, extension)
    raise ExtractionError(
        f"Unsupported file type '{extension or 'unknown'}'. Use PDF for the purchase order, "
        "and PDF, PNG or JPG for the invoice."
    )


def _extract_pdf(data: bytes) -> TextResult:
    if b"%PDF" not in data[:1024]:
        raise ExtractionError("The file is not a valid PDF. It may be damaged or renamed.")

    pages_text: list[str] = []
    page_count = 0
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise ExtractionError("The PDF has no pages.")
            for page in pdf.pages:
                try:
                    pages_text.append(page.extract_text() or "")
                except Exception:
                    pages_text.append("")
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(
            "The PDF is damaged or cannot be read. Open it in a PDF viewer to check it, "
            "then upload it again."
        ) from exc

    digital_text = "\n".join(pages_text).strip()
    if len("".join(digital_text.split())) >= MIN_DIGITAL_TEXT_CHARS:
        return TextResult(text=digital_text, method="pdfplumber", page_count=page_count)

    # No usable text layer: treat as a scanned PDF and OCR each page.
    ocr_pages: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                rendered = page.to_image(resolution=300).original
                if rendered.mode != "RGB":
                    rendered = rendered.convert("RGB")
                ocr_pages.append(_ocr_image(rendered))
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("The scanned PDF could not be processed.") from exc

    ocr_text = "\n".join(ocr_pages).strip()
    if not ocr_text:
        raise ExtractionError(
            "No readable text was found in this PDF, even with OCR. "
            "The file may be blank, damaged or too low quality."
        )
    return TextResult(
        text=ocr_text,
        method="ocr",
        warnings=[OCR_WARNING],
        page_count=page_count,
    )


def _extract_image(data: bytes, extension: str) -> TextResult:
    try:
        Image.MAX_IMAGE_PIXELS = 60_000_000
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            if image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            else:
                image = image.copy()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ExtractionError(
            f"The image file ({extension}) is damaged or cannot be read. "
            "Use a clear PNG or JPG image of the invoice."
        ) from exc

    text = _ocr_image(image).strip()
    if not text:
        raise ExtractionError(
            "No readable text was found in this image. Use a clearer or higher-resolution image."
        )
    return TextResult(text=text, method="ocr", warnings=[OCR_WARNING], page_count=1)
