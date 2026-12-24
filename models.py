from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class DocumentCandidate:
    document_id: str
    filename: str
    shared_date: date | None
    sender: str | None = None
    file_type: str = "application/pdf"

    @property
    def is_pdf(self) -> bool:
        return self.file_type.lower() == "application/pdf" or self.filename.lower().endswith(".pdf")

    def matches_date_range(self, start: date, end: date) -> bool:
        if start > end:
            raise ValueError("The start date must not be after the end date.")
        return self.is_pdf and self.shared_date is not None and start <= self.shared_date <= end


@dataclass(frozen=True)
class DownloadRecord:
    document_id: str
    filename: str
    shared_date: date | None
    sender: str | None
    file_type: str
    downloaded_at: str
    success: bool
    local_path: str = ""
    error: str = ""
    sha256: str = ""