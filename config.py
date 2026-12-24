from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
LOG_DIR = BASE_DIR / "logs"
BROWSER_PROFILE_DIR = BASE_DIR / ".whatsapp-profile"
RECORDS_JSON = LOG_DIR / "downloads.json"
RECORDS_CSV = LOG_DIR / "downloads.csv"

DEFAULT_START_DATE = "2026-11-01"
DEFAULT_END_DATE = "2026-11-30"


def ensure_directories() -> None:
	"""Create only the local folders owned by this application."""
	for directory in (DOWNLOAD_DIR, LOG_DIR, BROWSER_PROFILE_DIR):
		directory.mkdir(parents=True, exist_ok=True)
