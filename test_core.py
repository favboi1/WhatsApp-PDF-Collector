import tempfile
import unittest
from datetime import date
from pathlib import Path

from browser_session import WhatsAppBrowserSession
from models import DocumentCandidate, DownloadRecord
from storage import load_records, save_records, successful_document_ids


class DocumentCandidateTests(unittest.TestCase):
    def test_includes_november_boundaries_and_excludes_unknown_dates(self) -> None:
        start = date(2026, 11, 1)
        end = date(2026, 11, 30)
        self.assertTrue(DocumentCandidate("a", "report.pdf", start).matches_date_range(start, end))
        self.assertTrue(DocumentCandidate("b", "report.pdf", end).matches_date_range(start, end))
        self.assertFalse(DocumentCandidate("c", "report.pdf", None).matches_date_range(start, end))
        self.assertFalse(
            DocumentCandidate("d", "report.docx", start, file_type="application/msword")
            .matches_date_range(start, end)
        )

    def test_rejects_reversed_date_range(self) -> None:
        candidate = DocumentCandidate("a", "report.pdf", date(2026, 11, 15))
        with self.assertRaises(ValueError):
            candidate.matches_date_range(date(2026, 11, 30), date(2026, 11, 1))


class StorageTests(unittest.TestCase):
    def test_records_round_trip_and_success_deduplication_lookup(self) -> None:
        record = DownloadRecord(
            document_id="message-1",
            filename="November report.pdf",
            shared_date=date(2026, 11, 12),
            sender="Alex",
            file_type="application/pdf",
            downloaded_at="2026-12-24T12:00:00+00:00",
            success=True,
            local_path="downloads/November report.pdf",
            sha256="abc123",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "downloads.json"
            save_records([record], path)
            self.assertEqual(load_records(path), [record])
            self.assertEqual(successful_document_ids(path), {"message-1"})


class BrowserAuthenticationTests(unittest.TestCase):
    def test_detects_visible_logged_in_chat_screen(self) -> None:
        class PageStub:
            def is_closed(self) -> bool:
                return False

            def locator(self, selector: str) -> "BodyStub":
                return BodyStub("Search or start a new chat\nArchived\nGroups")

        class BodyStub:
            def __init__(self, text: str) -> None:
                self.text = text

            def inner_text(self, timeout: int) -> str:
                return self.text

        session = WhatsAppBrowserSession()
        session._context = object()
        session._page = PageStub()

        self.assertTrue(session.is_authenticated())

    def test_does_not_treat_qr_screen_as_authenticated(self) -> None:
        class PageStub:
            def is_closed(self) -> bool:
                return False

            def locator(self, selector: str) -> "BodyStub":
                return BodyStub("Scan the QR code to link a device")

        class BodyStub:
            def __init__(self, text: str) -> None:
                self.text = text

            def inner_text(self, timeout: int) -> str:
                return self.text

        session = WhatsAppBrowserSession()
        session._context = object()
        session._page = PageStub()

        self.assertFalse(session.is_authenticated())


if __name__ == "__main__":
    unittest.main()