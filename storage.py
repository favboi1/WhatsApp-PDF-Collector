from __future__ import annotations

import csv
import json
import os
import tempfile
from dataclasses import asdict
from datetime import date
from pathlib import Path

from config import RECORDS_CSV, RECORDS_JSON, ensure_directories
from models import DownloadRecord


def _record_from_dict(value: dict[str, object]) -> DownloadRecord:
    shared_date = value.get("shared_date")
    return DownloadRecord(
        document_id=str(value["document_id"]),
        filename=str(value["filename"]),
        shared_date=date.fromisoformat(str(shared_date)) if shared_date else None,
        sender=str(value["sender"]) if value.get("sender") is not None else None,
        file_type=str(value.get("file_type", "")),
        downloaded_at=str(value.get("downloaded_at", "")),
        success=bool(value.get("success", False)),
        local_path=str(value.get("local_path", "")),
        error=str(value.get("error", "")),
        sha256=str(value.get("sha256", "")),
    )


def load_records(path: Path = RECORDS_JSON) -> list[DownloadRecord]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("Download records must be a JSON list.")
        return [_record_from_dict(item) for item in data]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise ValueError(f"Could not read download records at {path}: {exc}") from exc


def save_records(records: list[DownloadRecord], path: Path = RECORDS_JSON) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = []
    for record in records:
        item = asdict(record)
        item["shared_date"] = record.shared_date.isoformat() if record.shared_date else None
        data.append(item)

    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as temporary_file:
            temporary_path = temporary_file.name
            json.dump(data, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


def append_record(record: DownloadRecord, path: Path = RECORDS_JSON) -> None:
    records = load_records(path)
    records.append(record)
    save_records(records, path)


def successful_document_ids(path: Path = RECORDS_JSON) -> set[str]:
    return {record.document_id for record in load_records(path) if record.success}


def export_csv(records: list[DownloadRecord] | None = None, path: Path = RECORDS_CSV) -> None:
    ensure_directories()
    rows = records if records is not None else load_records()
    fieldnames = [
        "document_id",
        "filename",
        "shared_date",
        "sender",
        "file_type",
        "downloaded_at",
        "success",
        "local_path",
        "error",
        "sha256",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for record in rows:
            row = asdict(record)
            row["shared_date"] = record.shared_date.isoformat() if record.shared_date else ""
            writer.writerow(row)