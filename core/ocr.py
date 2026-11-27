"""Text extraction from medical reports (PDF, image, plain text).

Uses pdfplumber for text-based PDFs, pypdfium2 + RapidOCR for scanned PDFs,
and RapidOCR directly for images. No system Tesseract binary is required.
"""

from __future__ import annotations

import io
from typing import Tuple

import numpy as np
from PIL import Image

_engine = None


def get_engine():
    """Lazy-load the OCR engine (first call costs a few seconds)."""
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    return _engine


def _ocr_array(arr: np.ndarray) -> str:
    result, _ = get_engine()(arr)
    if not result:
        return ""
    return "\n".join(str(item[1]) for item in result)


def extract_from_image(file_bytes: bytes) -> str:
    img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
    return _ocr_array(np.array(img))


def extract_from_pdf(file_bytes: bytes) -> Tuple[str, str]:
    # First try the embedded text layer.
    try:
        import pdfplumber
        parts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                parts.append(page.extract_text() or "")
        embedded = "\n".join(parts)
        if len(embedded.strip()) >= 40:
            return embedded, "PDF text layer (pdfplumber)"
    except Exception:
        pass

    # Fall back to rendering pages and OCR-ing them.
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(file_bytes)
    lines = []
    for i in range(len(doc)):
        bitmap = doc[i].render(scale=2.0).to_pil()
        lines.append(_ocr_array(np.array(bitmap.convert("RGB"))))
        lines.append("\n")
    return "\n".join(lines), "OCR on scanned PDF (RapidOCR)"


def extract_text(filename: str, file_bytes: bytes) -> Tuple[str, str]:
    """Return (extracted_text, method_used)."""
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return extract_from_pdf(file_bytes)
    if name.endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")):
        return extract_from_image(file_bytes), "OCR on image (RapidOCR)"
    if name.endswith(".txt"):
        return file_bytes.decode("utf-8", errors="ignore"), "Plain text"
    return "", "Unsupported file type"
