"""Tests for pipeline/clean.py.

Uses a small (6-row) synthetic fixture at fixtures/sample_lihtc.csv rather
than a real HUD download -- see that file for what each row is designed to
exercise. Real-file verification (row counts, actual null rates on the
~55,000-row current release) is done separately, by hand, and reported
alongside these test results rather than baked into the automated suite --
this suite must stay fast and network-free.
"""

from pathlib import Path

import pandas as pd
import pytest

import clean as clean_module

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_lihtc.csv"


@pytest.fixture
def raw_df() -> pd.DataFrame:
    return clean_module.load_raw(FIXTURE_PATH)


# --- Happy path -------------------------------------------------------------


def test_parses_into_dataframe_with_expected_columns_and_types(raw_df):
    df = clean_module.clean(raw_df)

    for col in clean_module.REQUIRED_COLUMNS:
        assert col in df.columns

    assert df["yr_pis"].dtype == "Int64"
    assert df["yr_alloc"].dtype == "Int64"
    assert df["n_units"].dtype == "Int64"
    assert df["li_units"].dtype == "Int64"
    assert df["n_unitsr"].dtype == df["li_unitr"].dtype == "Int64"
    assert df["latitude"].dtype == "float64"
    assert df["longitude"].dtype == "float64"

    assert len(df) == len(raw_df) == 6


def test_well_formed_row_is_untouched_and_not_flagged(raw_df):
    df = clean_module.clean(raw_df)
    row = df.loc[df["hud_id"] == "CAA20200001"].iloc[0]

    assert row["yr_pis"] == 2020
    assert row["yr_alloc"] == 2018
    assert row["n_units"] == 50
    assert row["li_units"] == 50
    assert row["missing_coordinates"] == False
    assert row["yr_pis_unknown"] == False
    assert row["yr_alloc_unknown"] == False


# --- Edge case: blank year field --------------------------------------------


def test_blank_year_becomes_na_and_is_flagged_not_guessed(raw_df):
    df = clean_module.clean(raw_df)
    row = df.loc[df["hud_id"] == "TXA20190002"].iloc[0]

    assert pd.isna(row["yr_pis"])
    assert row["yr_pis_unknown"] == True
    # yr_alloc *was* populated on this row -- it must not be flagged just
    # because a sibling column was blank.
    assert row["yr_alloc"] == 2017
    assert row["yr_alloc_unknown"] == False


def test_sentinel_year_codes_are_not_mistaken_for_real_years(raw_df):
    """HUD uses 8888/9999 inside the year columns to mean "unknown" -- these
    must never survive cleaning looking like actual years 8888 or 9999."""
    df = clean_module.clean(raw_df)
    row = df.loc[df["hud_id"] == "NYA9999X003"].iloc[0]

    assert pd.isna(row["yr_pis"])
    assert pd.isna(row["yr_alloc"])
    assert row["yr_pis_unknown"] == True
    assert row["yr_alloc_unknown"] == True


# --- Edge case: null/blank lat-long -----------------------------------------


def test_missing_coordinates_are_flagged_for_unassigned_bucket_not_dropped(raw_df):
    df = clean_module.clean(raw_df)

    fully_missing = df.loc[df["hud_id"] == "FLA20210004"].iloc[0]
    partially_missing = df.loc[df["hud_id"] == "WAA20150005"].iloc[0]
    present = df.loc[df["hud_id"] == "CAA20200001"].iloc[0]

    assert fully_missing["missing_coordinates"] == True
    # One missing coordinate is enough to flag the row -- you can't build a
    # point from latitude alone.
    assert partially_missing["missing_coordinates"] == True
    assert present["missing_coordinates"] == False

    # Still present in the cleaned output -- flagged, not removed.
    assert "FLA20210004" in df["hud_id"].values
    assert "WAA20150005" in df["hud_id"].values


def test_blank_unit_counts_become_na_without_crashing(raw_df):
    df = clean_module.clean(raw_df)
    row = df.loc[df["hud_id"] == "COA20220006"].iloc[0]

    assert pd.isna(row["n_units"])
    assert pd.isna(row["li_units"])


# --- Robustness: column-name casing -----------------------------------------


def test_uppercase_hud_style_column_names_are_normalized():
    df = pd.DataFrame(
        {
            "HUD_ID": ["ALA20200099"],
            "PROJ_ST": ["AL"],
            "LATITUDE": [32.36],
            "LONGITUDE": [-86.27],
            "YR_PIS": [2020],
            "YR_ALLOC": [2018],
            "N_UNITS": [40],
            "LI_UNITS": [40],
            "N_UNITSR": [40],
            "LI_UNITR": [40],
        }
    )
    cleaned = clean_module.clean(df)

    assert "hud_id" in cleaned.columns
    assert cleaned.loc[0, "hud_id"] == "ALA20200099"
    assert cleaned.loc[0, "missing_coordinates"] == False


# --- Error path: missing/renamed required field -----------------------------


def test_missing_required_column_fails_loudly_and_names_it():
    df = pd.DataFrame(
        {
            "hud_id": ["ALA20200099"],
            "proj_st": ["AL"],
            "lat": [32.36],  # renamed from "latitude" -- pipeline can't know this
            "longitude": [-86.27],
            "yr_pis": [2020],
            "yr_alloc": [2018],
            "n_units": [40],
            "li_units": [40],
        }
    )

    with pytest.raises(clean_module.MissingRequiredColumnsError) as excinfo:
        clean_module.clean(df)

    assert "latitude" in str(excinfo.value)


def test_missing_multiple_required_columns_names_all_of_them():
    df = pd.DataFrame({"hud_id": ["ALA20200099"], "proj_st": ["AL"]})

    with pytest.raises(clean_module.MissingRequiredColumnsError) as excinfo:
        clean_module.clean(df)

    message = str(excinfo.value)
    for missing_col in ("latitude", "longitude", "yr_pis", "yr_alloc", "n_units", "li_units", "n_unitsr", "li_unitr"):
        assert missing_col in message
