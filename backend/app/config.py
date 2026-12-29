"""Application settings loaded from environment files."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

for _env_file in (PROJECT_ROOT / ".env", BACKEND_DIR / ".env"):
    if _env_file.exists():
        load_dotenv(_env_file, override=False)

MAX_FILE_SIZE = 8 * 1024 * 1024  # 8 MB
PO_EXTENSIONS = {".pdf"}
INVOICE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


@dataclass(frozen=True)
class LLMSettings:
    api_key: str
    model: str
    base_url: str


def get_llm_settings() -> LLMSettings:
    return LLMSettings(
        api_key=(os.environ.get("LLM_API_KEY") or "").strip(),
        model=(os.environ.get("LLM_MODEL") or "gpt-4o-mini").strip(),
        base_url=(os.environ.get("LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
    )


def llm_configured() -> bool:
    return bool(get_llm_settings().api_key)


OCR_SPACE_DEMO_KEY = "helloworld"  # shared OCR.space test key; very low limits


def get_ocr_space_key() -> str:
    return (os.environ.get("OCR_SPACE_API_KEY") or "").strip() or OCR_SPACE_DEMO_KEY


def ocr_available() -> bool:
    return TESSERACT_CMD is not None or bool(get_ocr_space_key())


def _find_tesseract() -> str | None:
    env_cmd = (os.environ.get("TESSERACT_CMD") or "").strip()
    if env_cmd and Path(env_cmd).exists():
        return env_cmd
    found = shutil.which("tesseract")
    if found:
        return found
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(local_app_data, "Programs", "Tesseract-OCR", "tesseract.exe"),
        "/opt/homebrew/bin/tesseract",
        "/usr/local/bin/tesseract",
        "/usr/bin/tesseract",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


TESSERACT_CMD = _find_tesseract()



def database_path() -> Path:
    raw = (os.environ.get("INVOICEMATCH_DB") or "").strip()
    if raw:
        return Path(raw)
    return BACKEND_DIR / "data" / "invoicematch.db"
