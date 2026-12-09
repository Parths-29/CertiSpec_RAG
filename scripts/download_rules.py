"""Download the FS Rules 2026 PDF into the ignored data/raw directory."""
from pathlib import Path
from urllib.request import urlopen

URL = "https://www.formulastudent.de/fileadmin/user_upload/all/2026/rules/FS-Rules_2026_v1.0.pdf"
DESTINATION = Path(__file__).resolve().parents[1] / "data" / "raw" / "FS-Rules_2026_v1.0.pdf"


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(URL, timeout=60) as response, DESTINATION.open("wb") as output:
        output.write(response.read())
    print(f"Downloaded {URL} to {DESTINATION}")


if __name__ == "__main__":
    main()
