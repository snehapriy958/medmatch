import io

import pymupdf
import pytest
from fastapi import UploadFile

from app.config.settings import settings
from app.services.pdf_service import PDFService


def _build_pdf_bytes(text: str = "Inclusion Criteria: Age >= 18") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_save_pdf_and_extract_text_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    service = PDFService()

    upload = UploadFile(filename="protocol.pdf", file=io.BytesIO(_build_pdf_bytes()))
    saved_path = service.save_pdf(upload)
    assert saved_path.exists()

    extracted = service.extract_text(saved_path)
    assert "Inclusion Criteria" in extracted


def test_save_pdf_rejects_invalid_extension_empty_signature_and_oversize(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    service = PDFService()

    with pytest.raises(ValueError, match="Only PDF files are allowed"):
        service.save_pdf(UploadFile(filename="notes.txt", file=io.BytesIO(b"%PDF-1.4")))

    with pytest.raises(ValueError, match="empty"):
        service.save_pdf(UploadFile(filename="empty.pdf", file=io.BytesIO(b"")))

    with pytest.raises(ValueError, match="not a valid PDF"):
        service.save_pdf(UploadFile(filename="fake.pdf", file=io.BytesIO(b"NOTPDF")))

    with pytest.raises(ValueError, match="not a valid PDF"):
        service.save_pdf(UploadFile(filename="corrupt.pdf", file=io.BytesIO(b"%PDF-corrupt")))

    oversize_dir = tmp_path / "oversize"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(oversize_dir))
    oversize_service = PDFService()
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 0)
    with pytest.raises(ValueError, match="maximum allowed size"):
        oversize_service.save_pdf(UploadFile(filename="big.pdf", file=io.BytesIO(_build_pdf_bytes())))
    assert list(oversize_dir.glob("*.pdf")) == []


def test_extract_text_error_cases(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    service = PDFService()

    with pytest.raises(ValueError, match="does not exist"):
        service.extract_text(tmp_path / "missing.pdf")

    with pytest.raises(ValueError, match="invalid"):
        service.extract_text(tmp_path)

    blank_pdf = tmp_path / "blank.pdf"
    blank_pdf.write_bytes(_build_pdf_bytes(text=""))
    with pytest.raises(ValueError, match="no extractable text"):
        service.extract_text(blank_pdf)

    bad_pdf = tmp_path / "bad.pdf"
    bad_pdf.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Invalid or unreadable PDF"):
        service.extract_text(bad_pdf)
