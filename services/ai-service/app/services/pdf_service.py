import io
import logging
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from fastapi import UploadFile
from pdfminer.converter import TextConverter
from pdfminer.layout import LAParams
from pdfminer.pdfdocument import (
    PDFDocument,
    PDFPasswordIncorrect,
    PDFTextExtractionNotAllowed,
)
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfparser import PDFParser, PDFSyntaxError
from pdfminer.pdftypes import PDFException

from app.config.settings import settings


logger = logging.getLogger(__name__)


class _PDFValidationError(ValueError):
    """Internal domain ValueError preserved across pdfminer exception mapping."""


def _load_pdf_pages(
    stream: BinaryIO,
    *,
    invalid_message: str,
) -> list[PDFPage]:
    """Parse a binary PDF stream with pdfminer.six and return readable pages."""
    try:
        parser = PDFParser(stream)
        document = PDFDocument(parser)
    except (PDFPasswordIncorrect, PDFTextExtractionNotAllowed) as exc:
        raise _PDFValidationError(
            "Encrypted or protected PDF files are not supported."
        ) from exc
    except (PDFSyntaxError, PDFException, Exception) as exc:
        raise _PDFValidationError(invalid_message) from exc

    if not document.is_extractable:
        raise _PDFValidationError(
            "Encrypted or protected PDF files are not supported."
        )

    try:
        pages = list(PDFPage.create_pages(document))
    except (PDFPasswordIncorrect, PDFTextExtractionNotAllowed) as exc:
        raise _PDFValidationError(
            "Encrypted or protected PDF files are not supported."
        ) from exc
    except (PDFSyntaxError, PDFException, Exception) as exc:
        raise _PDFValidationError(invalid_message) from exc

    if not pages:
        raise _PDFValidationError("PDF contains no pages.")

    return pages


def _extract_page_text(
    page: PDFPage,
    resource_manager: PDFResourceManager,
    laparams: LAParams,
) -> str:
    """Extract text for a single parsed PDF page."""
    buffer = io.StringIO()
    device = TextConverter(
        resource_manager,
        buffer,
        laparams=laparams,
    )
    interpreter = PDFPageInterpreter(
        resource_manager,
        device,
    )
    try:
        interpreter.process_page(page)
        return buffer.getvalue().replace("\x0c", "")
    finally:
        device.close()
        buffer.close()


class PDFService:
    """
    Handles secure PDF storage and text extraction.
    """

    CHUNK_SIZE = 1024 * 1024
    PDF_SIGNATURE = b"%PDF-"

    def __init__(self) -> None:
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    def save_pdf(
        self,
        file: UploadFile,
    ) -> Path:
        """
        Save an uploaded PDF safely.

        Validates:
        - File extension
        - PDF signature
        - Maximum file size
        - Non-empty content
        - PDF readability

        Returns:
            Path to the saved PDF.

        Raises:
            ValueError: If the uploaded file is invalid.
        """

        original_filename = file.filename or ""

        if not original_filename.lower().endswith(
            ".pdf"
        ):
            raise ValueError(
                "Only PDF files are allowed."
            )

        max_size_bytes = (
            settings.MAX_UPLOAD_SIZE_MB
            * 1024
            * 1024
        )

        filename = f"{uuid4()}.pdf"

        destination = (
            self.upload_dir
            / filename
        )

        total_size = 0

        try:
            first_chunk = file.file.read(
                self.CHUNK_SIZE
            )

            if not first_chunk:
                raise ValueError(
                    "Uploaded PDF file is empty."
                )

            if not first_chunk.startswith(
                self.PDF_SIGNATURE
            ):
                raise ValueError(
                    "Uploaded file is not a valid PDF."
                )

            total_size += len(
                first_chunk
            )

            if total_size > max_size_bytes:
                raise ValueError(
                    f"File exceeds the maximum allowed "
                    f"size of "
                    f"{settings.MAX_UPLOAD_SIZE_MB} MB."
                )

            with destination.open(
                "wb"
            ) as buffer:

                buffer.write(
                    first_chunk
                )

                while True:

                    chunk = file.file.read(
                        self.CHUNK_SIZE
                    )

                    if not chunk:
                        break

                    total_size += len(
                        chunk
                    )

                    if total_size > max_size_bytes:
                        raise ValueError(
                            f"File exceeds the maximum allowed "
                            f"size of "
                            f"{settings.MAX_UPLOAD_SIZE_MB} MB."
                        )

                    buffer.write(
                        chunk
                    )

            self._validate_pdf(
                destination
            )

            logger.info(
                "Saved PDF '%s' successfully.",
                destination.name,
            )

            return destination

        except ValueError:

            self._delete_file(
                destination
            )

            raise

        except Exception as exc:

            self._delete_file(
                destination
            )

            logger.exception(
                "Failed to save uploaded PDF '%s'.",
                original_filename,
            )

            raise ValueError(
                "Failed to save uploaded PDF."
            ) from exc

    def extract_text(
        self,
        pdf_path: str | Path
    ) -> str:
        """
        Extract raw text from every page of the PDF.

        Raises:
            ValueError: If the PDF is invalid or contains
            no extractable text.
        """

        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise ValueError(
                "PDF file does not exist."
            )

        if not pdf_path.is_file():
            raise ValueError(
                "PDF path is invalid."
            )

        try:
            with pdf_path.open("rb") as stream:
                document_pages = _load_pdf_pages(
                    stream,
                    invalid_message="Invalid or unreadable PDF file.",
                )
                resource_manager = PDFResourceManager(caching=True)
                laparams = LAParams()
                pages = [
                    _extract_page_text(
                        page,
                        resource_manager,
                        laparams,
                    )
                    for page in document_pages
                ]

        except _PDFValidationError as exc:
            raise ValueError(str(exc)) from exc

        except ValueError:
            raise

        except Exception as exc:

            logger.exception(
                "Failed to extract text from PDF: %s",
                pdf_path,
            )

            raise ValueError(
                "Invalid or unreadable PDF file."
            ) from exc

        text = "\n".join(
            pages
        ).strip()

        if not text:

            logger.warning(
                "PDF contains no extractable text: %s",
                pdf_path,
            )

            raise ValueError(
                "PDF contains no extractable text."
            )

        return text
    @staticmethod
    def _validate_pdf(
        pdf_path: str | Path,
    ) -> None:
        """
        Verify that the saved file is a readable PDF.
        """
        path = Path(pdf_path)

        try:
            with path.open("rb") as stream:
                _load_pdf_pages(
                    stream,
                    invalid_message="Uploaded file is not a valid PDF.",
                )

        except _PDFValidationError as exc:
            logger.warning(
                "Uploaded file failed PDF validation (%s): %s",
                path,
                exc,
            )
            raise ValueError(str(exc)) from exc

        except ValueError:
            raise

        except Exception as exc:

            logger.warning(
                "Uploaded file is not a valid PDF: %s",
                path,
            )

            raise ValueError(
                "Uploaded file is not a valid PDF."
            ) from exc

    @staticmethod
    def _delete_file(
        file_path: Path,
    ) -> None:
        """
        Delete a file if it exists.

        Used to clean up failed or invalid uploads.
        """

        try:

            if file_path.exists():
                file_path.unlink()

        except Exception:

            logger.exception(
                "Failed to delete file during cleanup: %s",
                file_path,
            )