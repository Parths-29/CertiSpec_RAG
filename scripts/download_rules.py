"""Download only FS Rules PDFs with known direct official URLs."""

import argparse
import hashlib
import json
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from pypdf import PdfReader

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
MANIFEST = RAW_DIR / "MANIFEST.json"
SOURCES = {
    (
        2026,
        "1.0",
    ): "https://www.formulastudent.de/fileadmin/user_upload/all/2026/rules/FS-Rules_2026_v1.0.pdf",
    (
        2026,
        "1.1",
    ): "https://www.formulastudent.de/fileadmin/user_upload/all/2026/rules/FS-Rules_2026_v1.1.pdf",
    (
        2025,
        "1.1",
    ): "https://www.formulastudent.de/fileadmin/user_upload/all/2025/rules/FS-Rules_2025_v1.1.pdf",
    (
        2024,
        "1.1",
    ): "https://formulastudent.de/fileadmin/user_upload/all/2024/rules/FS-Rules_2024_v1.1.pdf",
}


def download(year: int, version: str) -> None:
    normalized_version = version.removeprefix("v")
    source_url = SOURCES.get((year, normalized_version))
    if source_url is None:
        print(
            f"TODO: no verified official direct PDF URL for FS Rules {year} v{normalized_version}; "
            "no download attempted."
        )
        raise SystemExit(2)

    filename = f"FS-Rules_{year}_v{normalized_version}.pdf"
    destination = RAW_DIR / filename
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    try:
        with urlopen(source_url, timeout=60) as response:
            pdf_bytes = response.read()
    except HTTPError as error:
        print(f"HTTP status: {error.code} {error.reason}")
        raise SystemExit(1) from error
    except URLError as error:
        print(f"Download failed: {error.reason}")
        raise SystemExit(1) from error

    if not pdf_bytes.startswith(b"%PDF-"):
        print(f"Download failed: response from {source_url} was not a PDF")
        raise SystemExit(1)

    reader = PdfReader(BytesIO(pdf_bytes))
    page_count = len(reader.pages)
    destination.write_bytes(pdf_bytes)
    entries = []
    if MANIFEST.exists():
        try:
            entries = json.loads(MANIFEST.read_text(encoding="utf-8")).get("files", [])
        except (json.JSONDecodeError, AttributeError):
            entries = []
    entries = [entry for entry in entries if entry.get("file") != filename]
    entries.append(
        {
            "file": filename,
            "version": f"{year} v{normalized_version}",
            "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
            "pages": page_count,
            "source_url": source_url,
            "date": datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat(),
        }
    )
    entries.sort(key=lambda entry: (entry["version"], entry["file"]))
    MANIFEST.write_text(json.dumps({"files": entries}, indent=2) + "\n", encoding="utf-8")
    print(f"Downloaded {source_url} -> {destination} ({len(pdf_bytes)} bytes, {page_count} pages)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", required=True, type=int)
    parser.add_argument("--version", required=True, help="Version, e.g. 1.1 or v1.1")
    args = parser.parse_args()
    download(args.year, args.version)


if __name__ == "__main__":
    main()
