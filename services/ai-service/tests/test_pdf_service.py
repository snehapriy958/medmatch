"""Comprehensive regression and validation tests for PDFService (pdfminer.six + ReportLab fixtures)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi import UploadFile
from reportlab.lib.pagesizes import letter
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
import reportlab

from app.config.settings import settings
from app.services.pdf_service import PDFService
from app.services.text_cleaner import TextCleaner


def _make_single_column_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    tx = c.beginText(50, 740)
    tx.setFont("Helvetica", 11)
    for line in (
        "CLINICAL TRIAL PROTOCOL SINGLE-01",
        "INCLUSION CRITERIA",
        "1. Age >= 18 years with Stage IV NSCLC.",
        "2. Confirmed EGFR exon 19 deletion.",
        "EXCLUSION CRITERIA",
        "1. Prior third-generation EGFR TKI therapy.",
    ):
        tx.textLine(line)
    c.drawText(tx)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_multi_column_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)

    left = c.beginText(42, 740)
    left.setFont("Helvetica", 10)
    for line in (
        "LEFT COLUMN INCLUSION",
        "1. Adults aged >= 18 years.",
        "2. Confirmed KRAS G12C mutation.",
        "3. ANC >= 1500/uL.",
    ):
        left.textLine(line)
    c.drawText(left)

    right = c.beginText(330, 740)
    right.setFont("Helvetica", 10)
    for line in (
        "RIGHT COLUMN EXCLUSION",
        "1. Active interstitial lung disease.",
        "2. Total bilirubin > 1.5 x ULN.",
        "3. Untreated CNS metastases.",
    ):
        right.textLine(line)
    c.drawText(right)

    c.showPage()
    c.save()
    return buf.getvalue()


def _make_multi_page_pdf(pages: int = 4) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for idx in range(1, pages + 1):
        c.setFont("Helvetica", 11)
        c.drawString(50, 750, f"Page {idx}")
        c.drawString(50, 725, f"Section {idx}: Multi-page clinical criterion {idx}.1 RECIST measurable.")
        c.showPage()
    c.save()
    return buf.getvalue()


def _make_unicode_pdf() -> bytes:
    vera_path = Path(reportlab.__file__).resolve().parent / "fonts" / "Vera.ttf"
    if "Vera" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Vera", str(vera_path)))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    tx = c.beginText(50, 740)
    tx.setFont("Vera", 11)
    for line in (
        "UNICODE PROTOCOL UNI-01",
        "PD-L1 TPS \u2265 50% and ULN \u2264 2.5 \u00d7 upper limit.",
        "Neutrophils \u2265 1500/\u00b5L \u2014 São Paulo cohort (na\u00efve).",
    ):
        tx.textLine(line)
    c.drawText(tx)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_blank_page_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_graphic_only_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.rect(72, 500, 200, 120, stroke=1, fill=1)
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_encrypted_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(
        buf,
        pagesize=letter,
        encrypt=StandardEncryption("user-secret", ownerPassword="owner-secret", canPrint=0, canCopy=0),
    )
    c.setFont("Helvetica", 11)
    c.drawString(50, 720, "Encrypted clinical trial criteria.")
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_zero_page_pdf() -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"xref\n0 3\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n111\n%%EOF\n"
    )


def test_single_column_inclusion_exclusion_and_cleaning(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()
    cleaner = TextCleaner()

    pdf_path = tmp_path / "single.pdf"
    pdf_path.write_bytes(_make_single_column_pdf())

    raw = svc.extract_text(pdf_path)
    cleaned = cleaner.clean(raw)
    assert "INCLUSION CRITERIA" in cleaned
    assert "1. Age >= 18 years with Stage IV NSCLC." in cleaned
    assert "EXCLUSION CRITERIA" in cleaned
    assert "1. Prior third-generation EGFR TKI therapy." in cleaned


def test_multi_column_protocol_keeps_left_column_before_right(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()

    pdf_path = tmp_path / "multicolumn.pdf"
    pdf_path.write_bytes(_make_multi_column_pdf())

    text = svc.extract_text(pdf_path)
    assert "LEFT COLUMN INCLUSION" in text
    assert "RIGHT COLUMN EXCLUSION" in text
    assert text.index("1. Adults aged >= 18 years.") < text.index("1. Active interstitial lung disease.")
    assert text.index("3. ANC >= 1500/uL.") < text.index("RIGHT COLUMN EXCLUSION")


def test_multi_page_extraction_and_page_number_cleaning(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()
    cleaner = TextCleaner()

    pdf_path = tmp_path / "multipage.pdf"
    pdf_path.write_bytes(_make_multi_page_pdf(pages=4))

    raw = svc.extract_text(pdf_path)
    assert "\x0c" not in raw
    cleaned = cleaner.clean(raw)
    for idx in range(1, 5):
        assert f"Page {idx}" not in cleaned
        assert f"Section {idx}: Multi-page clinical criterion {idx}.1 RECIST measurable." in cleaned


def test_unicode_clinical_symbols_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()

    pdf_path = tmp_path / "unicode.pdf"
    pdf_path.write_bytes(_make_unicode_pdf())

    text = svc.extract_text(pdf_path)
    assert "PD-L1 TPS ≥ 50%" in text
    assert "ULN ≤ 2.5 × upper limit" in text
    assert "1500/µL — São Paulo cohort (naïve)" in text


def test_empty_blank_page_graphic_only_and_zero_page_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()

    blank_pdf = tmp_path / "blank.pdf"
    blank_pdf.write_bytes(_make_blank_page_pdf())
    with pytest.raises(ValueError, match="no extractable text"):
        svc.extract_text(blank_pdf)

    graphic_pdf = tmp_path / "graphic.pdf"
    graphic_pdf.write_bytes(_make_graphic_only_pdf())
    with pytest.raises(ValueError, match="no extractable text"):
        svc.extract_text(graphic_pdf)

    zero_page_bytes = _make_zero_page_pdf()
    zero_upload = UploadFile(filename="zero.pdf", file=io.BytesIO(zero_page_bytes))
    with pytest.raises(ValueError, match="no pages"):
        svc.save_pdf(zero_upload)
    assert list((tmp_path / "uploads").glob("*.pdf")) == []


def test_malformed_and_encrypted_pdfs_rejected_and_cleaned_up(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()

    malformed_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Broken >>\n%%EOF"
    malformed_path = tmp_path / "malformed.pdf"
    malformed_path.write_bytes(malformed_bytes)
    with pytest.raises(ValueError, match="Invalid or unreadable PDF"):
        svc.extract_text(malformed_path)

    bad_upload = UploadFile(filename="malformed.pdf", file=io.BytesIO(malformed_bytes))
    with pytest.raises(ValueError, match="not a valid PDF"):
        svc.save_pdf(bad_upload)

    enc_bytes = _make_encrypted_pdf()
    enc_path = tmp_path / "encrypted.pdf"
    enc_path.write_bytes(enc_bytes)
    with pytest.raises(ValueError, match="Encrypted"):
        svc.extract_text(enc_path)

    enc_upload = UploadFile(filename="encrypted.pdf", file=io.BytesIO(enc_bytes))
    with pytest.raises(ValueError, match="Encrypted"):
        svc.save_pdf(enc_upload)

    assert list((tmp_path / "uploads").glob("*.pdf")) == []


def test_missing_pdf_path_and_directory_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    svc = PDFService()

    with pytest.raises(ValueError, match="does not exist"):
        svc.extract_text(tmp_path / "missing.pdf")

    with pytest.raises(ValueError, match="invalid"):
        svc.extract_text(tmp_path)
