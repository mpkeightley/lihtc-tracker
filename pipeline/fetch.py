"""Retrieve the project workbook from the HUD public archive or a local copy. The building-level workbook has different units of observation."""

from __future__ import annotations

import argparse
import logging
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

DEFAULT_HUD_URL = "https://www.huduser.gov/lihtc/lihtcpub.zip"

# huduser.gov's server does not like the default `requests` User-Agent
# (returns an error). A generic desktop-browser UA string is enough to get a
# normal 200 response -- this is not about impersonating a specific browser,
# just not looking like an obviously-scripted client.
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# Candidate names (matched case-insensitively) for the property-level file
# inside HUD's ZIP, in preference order. A real CSV -- if HUD ever ships one
# -- is preferred over the Excel file since it is simpler/faster to parse.
# LIHTCPUB_BIN.xlsx is deliberately absent from this list: it's a different
# schema (building-level, not property-level) and picking it up by accident
# would silently corrupt everything downstream.
PROPERTY_FILE_CANDIDATES = ("lihtcpub.csv", "lihtcpub.xlsx")


def download(url: str, dest_dir: Path) -> Path:
    """Download `url` into `dest_dir`; return the path written.

    Streams to disk rather than loading the whole response into memory first
    -- HUD's ZIP is ~30MB today, but there's no reason to assume it'll stay
    that size as the database grows every year.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = Path(urlparse(url).path).name or "hud_lihtc_release.zip"
    dest_path = dest_dir / filename

    logger.info("Downloading %s -> %s", url, dest_path)
    with requests.get(
        url, headers={"User-Agent": BROWSER_USER_AGENT}, timeout=120, stream=True
    ) as response:
        response.raise_for_status()
        with open(dest_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)

    return dest_path


def extract_property_file(zip_path: Path, out_dir: Path) -> Path:
    """Pull just the property-level data file out of HUD's release ZIP.

    Raises FileNotFoundError -- loudly, listing what *was* found -- if none
    of PROPERTY_FILE_CANDIDATES is present. The alternative (silently
    grabbing whatever file looks close enough) risks quietly extracting the
    wrong schema if HUD ever renames things.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        names_by_lower = {name.lower(): name for name in zf.namelist()}
        for candidate in PROPERTY_FILE_CANDIDATES:
            if candidate in names_by_lower:
                member = names_by_lower[candidate]
                zf.extract(member, path=out_dir)
                return out_dir / member
        all_names = zf.namelist()

    raise FileNotFoundError(
        f"None of the expected property-file names {PROPERTY_FILE_CANDIDATES} "
        f"were found in {zip_path}. Files actually present: {all_names}. "
        "HUD may have renamed or restructured the release -- check "
        "https://www.huduser.gov/portal/datasets/lihtc/property.html by hand "
        "before assuming this pipeline can proceed."
    )


def fetch(source: str, out_dir: Path) -> Path:
    """Get the property-level HUD file onto local disk; return its path."""
    raw_dir = out_dir / "raw"
    parsed = urlparse(source)

    if parsed.scheme in ("http", "https"):
        zip_path = download(source, raw_dir)
    else:
        zip_path = Path(source)
        if not zip_path.exists():
            raise FileNotFoundError(f"Local source not found: {zip_path}")

    if zip_path.suffix.lower() == ".zip":
        return extract_property_file(zip_path, raw_dir / "extracted")

    return zip_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download (or read) HUD's current LIHTC Property Database release."
    )
    parser.add_argument(
        "--source",
        default=DEFAULT_HUD_URL,
        help=(
            "URL to HUD's release ZIP, or a local path to a ZIP / already-"
            f"extracted .csv or .xlsx file. Default: {DEFAULT_HUD_URL}"
        ),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "data",
        help="Directory to store downloaded/extracted files under (default: pipeline/data/)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    path = fetch(args.source, args.out_dir)
    print(path)


if __name__ == "__main__":
    main()
