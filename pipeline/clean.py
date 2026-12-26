"""Normalize HUD field names, data types and missing values. Preserve separate project records and original coordinates."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

# Columns this pipeline actually reads and depends on downstream (the
# spatial join, and state/county/district counts) -- not every column HUD
# publishes (the real file has 80). Any other column is passed through
# untouched; one of *these* going missing is a stop-the-pipeline error.
REQUIRED_COLUMNS = [
    "hud_id",  # unique property identifier
    "proj_st",  # 2-letter state postal code -- backbone of state-level counts
    "latitude",
    "longitude",
    "yr_pis",  # year placed in service
    "yr_alloc",  # year tax credits were allocated
    "n_units",  # total units, as reported by the housing finance agency
    "li_units",  # total low-income units, as reported by the housing finance agency
    "n_unitsr",  # HUD-adjusted total used for display
    "li_unitr",  # HUD-adjusted low-income count, for comparison only
]

# HUD uses two special codes for uncertain years in
# the year column, rather than leaving it blank (see the HUD data
# dictionary's YR_PIS entry):
#   8888 = placed-in-service status not confirmed
#   9999 = confirmed placed in service, but the year itself is missing
# YR_ALLOC uses the same two codes. Left alone, either would masquerade as a
# real year (imagine a "properties by year" chart with a spike at 8888) --
# so both get converted to <NA>, with a companion boolean column recording
# *that* the year was unknown rather than just letting it vanish into NaN
# indistinguishably from a plain blank cell.
YEAR_UNKNOWN_CODES = {8888, 9999}


class MissingRequiredColumnsError(ValueError):
    """A column this pipeline depends on is absent (or was renamed) in the input."""


def load_raw(path: Path) -> pd.DataFrame:
    """Read a HUD workbook or a CSV test fixture. Use Calamine for HUD workbook compatibility."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return pd.read_csv(path)

    if suffix in (".xlsx", ".xls"):
        # engine="calamine" (a Rust-backed reader), not the pandas default
        # of openpyxl: openpyxl 3.1.5 -- the latest release as of this
        # writing -- fails to open HUD's real LIHTCPUB.xlsx with
        #   TypeError: WorksheetProperties.__init__() got an unexpected
        #   keyword argument 'synchVertical'
        # a worksheet-view property that whatever tool HUD used to produce
        # this workbook writes, which openpyxl's XML parser doesn't
        # recognize yet. calamine parses the same file without complaint.
        return pd.read_excel(path, engine="calamine")

    raise ValueError(
        f"Don't know how to read {path} -- unsupported file extension {suffix!r}. "
        "Expected .csv, .xlsx, or .xls."
    )


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Lowercase and strip whitespace from column headers.

    Why: HUD's PDF data dictionary and its actual xlsx export disagree with
    each other on letter-casing (see this module's top-of-file NOTE).
    Normalizing once, here, lets the rest of the pipeline refer to columns
    by one canonical lowercase name no matter which casing convention
    today's file happens to use.
    """
    return df.rename(columns=lambda c: str(c).strip().lower())


def validate_columns(df: pd.DataFrame) -> None:
    """Raise, by name, if a column this pipeline depends on is missing.

    This is the main defense against HUD silently renaming a field in a
    future annual release: fail here with a message a human can act on,
    rather than silently proceeding with a dataset that's quietly missing
    (or misinterpreting) a whole column.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise MissingRequiredColumnsError(
            "HUD release is missing (or has renamed) required column(s): "
            f"{missing}. This pipeline expects (after lowercasing) all of: "
            f"{REQUIRED_COLUMNS}. Columns actually found: {sorted(df.columns)}. "
            "Per this project's rule against silently guessing about HUD's "
            "schema: stop here, check the new column name against HUD's "
            "current data dictionary "
            "(https://www.huduser.gov/portal/datasets/lihtc/property.html), "
            "and update REQUIRED_COLUMNS (and any code referencing the old "
            "name) in pipeline/clean.py accordingly."
        )


def _clean_year_column(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Coerce one year column to nullable-int, separating out HUD's sentinels.

    Returns (years, unknown_flag):
      years        -- Int64 (nullable). Real years only. Blank cells,
                       non-numeric junk, and the two sentinel codes
                       (YEAR_UNKNOWN_CODES) all become <NA>.
      unknown_flag -- bool. True everywhere `years` ended up <NA> -- i.e.
                       wherever the source was blank/unparseable OR HUD
                       explicitly marked it unknown/unconfirmed. This is the
                       "documented behavior, not silently coerced to a wrong
                       year" the pipeline is required to provide.
    """
    numeric = pd.to_numeric(series, errors="coerce")  # blank / non-numeric -> NaN
    is_sentinel = numeric.isin(YEAR_UNKNOWN_CODES)
    years = numeric.where(~is_sentinel)  # sentinel codes -> NaN too
    years = years.astype("Int64")
    unknown_flag = years.isna()
    return years, unknown_flag


def _clean_unit_column(series: pd.Series) -> pd.Series:
    """Coerce a unit-count column to nullable-int; blank/non-numeric -> <NA>.

    Unlike the year fields, HUD's data dictionary defines no sentinel codes
    for missing unit counts -- a blank cell here just means "not reported,"
    so a plain numeric coercion is all that's needed.
    """
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_column_names(df)
    validate_columns(df)
    df = df.copy()

    df["yr_pis"], df["yr_pis_unknown"] = _clean_year_column(df["yr_pis"])
    df["yr_alloc"], df["yr_alloc_unknown"] = _clean_year_column(df["yr_alloc"])

    for column in ("n_units", "li_units", "n_unitsr", "li_unitr"):
        df[column] = _clean_unit_column(df[column])

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    # The flag the (later) spatial-join unit needs: True means "there's no
    # usable coordinate here" -- route to the unassigned bucket instead of
    # trying (and failing) to build a Point geometry from a NaN.
    df["missing_coordinates"] = df["latitude"].isna() | df["longitude"].isna()

    return df


def clean_file(path: Path) -> pd.DataFrame:
    """Convenience wrapper: load + clean in one call."""
    return clean(load_raw(path))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clean a raw HUD LIHTC property file and write a Parquet output."
    )
    parser.add_argument("input", type=Path, help="Path to the raw HUD file (.csv or .xlsx)")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output Parquet path (default: <input>_clean.parquet next to the input file)",
    )
    args = parser.parse_args()

    df = clean_file(args.input)

    out_path = args.out or args.input.with_name(args.input.stem + "_clean.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False)

    print(f"Cleaned {len(df):,} rows -> {out_path}")
    print(f"  missing_coordinates: {int(df['missing_coordinates'].sum()):,}")
    print(f"  yr_pis_unknown:      {int(df['yr_pis_unknown'].sum()):,}")
    print(f"  yr_alloc_unknown:    {int(df['yr_alloc_unknown'].sum()):,}")


if __name__ == "__main__":
    main()
