"""Tests for export_web_data.py.

These exercise export()/build_properties_records()/build_meta() directly
against a small synthetic DataFrame -- no real pipeline run, no network,
matching the offline-fixture pattern already used in test_clean.py,
test_spatial_join.py, and test_sanity_gate.py.
"""

from __future__ import annotations

import json

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Polygon

import export_web_data as ewd


def _row(**overrides) -> dict:
    base = dict(
        hud_id="AAA20200001",
        project="Test Apartments",
        proj_add="123 Main St",
        proj_cty="Springfield",
        state="IL",
        county="Sangamon County",
        congressional_district="IL-13",
        tract="Census Tract 12.02, Sangamon County, IL",
        # display_latitude/display_longitude -- spatial_join.py's own "where
        # to plot this" answer -- default to the same value a normal,
        # precisely-placed row's real coordinate would have. A
        # location_approximate row (see below) overrides these to something
        # else (a state centroid, in the real pipeline) to prove the export
        # step reads these columns, not raw latitude/longitude.
        display_latitude=39.78,
        display_longitude=-89.65,
        location_approximate=False,
        n_units=50,
        li_units=50,
        n_unitsr=50,
        li_unitr=50,
        yr_pis=2020,
        yr_pis_unknown=False,
        yr_alloc=2018,
        yr_alloc_unknown=False,
        credit=2,
        type=1,
        unassigned=False,
        near_miss=False,
    )
    base.update(overrides)
    return base


def _df(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


def test_happy_path_row_becomes_a_frontend_shaped_record():
    df = _df(_row())
    records = ewd.build_properties_records(df)
    assert records == [
        {
            "id": "AAA20200001",
            "name": "Test Apartments",
            "address": "123 Main St",
            "city": "Springfield",
            "state": "IL",
            "county": "Sangamon County",
            "district": "IL-13",
            "tract": "Census Tract 12.02, Sangamon County, IL",
            "lat": 39.78,
            "lon": -89.65,
            "units": 50,
            "liUnits": 50,
            "adjustedUnits": 50,
            "adjustedLiUnits": 50,
            "yrPis": 2020,
            "yrPisUnknown": False,
            "yrAlloc": 2018,
            "yrAllocUnknown": False,
            "credit": "9%",
            "constructionType": "New construction",
            "nearMiss": False,
            "locationApproximate": False,
        }
    ]


def test_unit_fields_preserve_missing_zero_and_adjustments():
    df = _df(
        _row(n_units=220, n_unitsr=330, li_units=330, li_unitr=330),
        _row(n_units=31, n_unitsr=31, li_units=0, li_unitr=31),
        _row(n_units=pd.NA, n_unitsr=12, li_units=pd.NA, li_unitr=12),
        _row(unassigned=True),
    )
    records = ewd.build_properties_records(df)
    assert [(r["units"], r["adjustedUnits"], r["liUnits"], r["adjustedLiUnits"])
            for r in records] == [(220, 330, 330, 330), (31, 31, 0, 31), (None, 12, None, 12)]
    assert ewd.build_meta(df, hud_source_url="test")["unitTotals"] == {
        "units": 251, "adjustedUnits": 373, "liUnits": 330, "adjustedLiUnits": 373,
    }


def test_unassigned_row_is_excluded_from_properties_but_counted_in_meta():
    df = _df(_row(hud_id="KEEP"), _row(hud_id="DROP", unassigned=True))
    records = ewd.build_properties_records(df)
    assert [r["id"] for r in records] == ["KEEP"]

    meta = ewd.build_meta(df, hud_source_url="https://example.test/hud.zip")
    assert meta["totalProperties"] == 1
    assert meta["excludedUnassignedCount"] == 1


def test_location_approximate_row_is_included_and_uses_display_coordinates():
    """A row spatial_join.py could only place at the state level (via its
    proj_st fallback -- unassigned=False, location_approximate=True) must
    still be INCLUDED in properties.json (unlike a fully unassigned row),
    plotted at display_latitude/display_longitude (a state centroid, in the
    real pipeline), and flagged so the frontend can tell it apart from a
    precisely-placed property."""
    df = _df(
        _row(
            hud_id="APPROX1",
            state="AS",
            county=None,
            congressional_district=None,
            tract=None,
            display_latitude=-14.3,
            display_longitude=-170.7,
            location_approximate=True,
            unassigned=False,
        )
    )
    records = ewd.build_properties_records(df)
    assert len(records) == 1
    record = records[0]
    assert record["locationApproximate"] is True
    assert record["lat"] == -14.3
    assert record["lon"] == -170.7
    assert record["state"] == "AS"
    # County/district/tract genuinely unknown for a state-level-only
    # placement -- exported as null, same as any other missing text field
    # (see spatial_join.py: proj_st carries no county/district/tract
    # information for this fallback to use).
    assert record["county"] is None
    assert record["district"] is None
    assert record["tract"] is None

    meta = ewd.build_meta(df, hud_source_url="https://example.test/hud.zip")
    assert meta["totalProperties"] == 1
    assert meta["excludedUnassignedCount"] == 0
    assert meta["locationApproximateCount"] == 1


def test_credit_and_type_codes_map_to_human_labels():
    df = _df(
        _row(hud_id="A", credit=1, type=2),
        _row(hud_id="B", credit=2, type=1),
        _row(hud_id="C", credit=3, type=3),
        _row(hud_id="D", credit=4, type=4),
    )
    records = {r["id"]: r for r in ewd.build_properties_records(df)}
    assert records["A"]["credit"] == "4%"
    assert records["A"]["constructionType"] == "Acquisition and Rehab"
    assert records["B"]["credit"] == "9%"
    assert records["C"]["credit"] == "Both"
    assert records["D"]["credit"] == "TCEP"
    assert records["D"]["constructionType"] == "Existing"


def test_unknown_year_is_null_not_a_misleading_number():
    df = _df(_row(yr_pis=pd.NA, yr_pis_unknown=True))
    records = ewd.build_properties_records(df)
    assert records[0]["yrPis"] is None
    assert records[0]["yrPisUnknown"] is True


def test_missing_unit_counts_become_json_null_not_nan_token():
    df = _df(_row(n_units=pd.NA, li_units=pd.NA))
    records = ewd.build_properties_records(df)
    # json.dumps must not choke on this, and must not emit the illegal
    # bare `NaN` token -- round-tripping through json.dumps is the real test.
    encoded = json.dumps(records)
    assert "NaN" not in encoded
    decoded = json.loads(encoded)
    assert decoded[0]["units"] is None
    assert decoded[0]["liUnits"] is None


def test_meta_year_range_ignores_unknown_years():
    df = _df(
        _row(hud_id="A", yr_pis=2005, yr_pis_unknown=False),
        _row(hud_id="B", yr_pis=2020, yr_pis_unknown=False),
        _row(hud_id="C", yr_pis=pd.NA, yr_pis_unknown=True),
    )
    meta = ewd.build_meta(df, hud_source_url="https://example.test/hud.zip")
    assert meta["minYrPis"] == 2005
    assert meta["maxYrPis"] == 2020


def test_blank_text_field_becomes_json_null_not_a_bare_nan_token():
    df = _df(_row(project=pd.NA, proj_add=pd.NA, proj_cty=pd.NA))
    records = ewd.build_properties_records(df)
    encoded = json.dumps(records, allow_nan=False)  # must not raise
    assert "NaN" not in encoded
    decoded = json.loads(encoded)
    assert decoded[0]["name"] is None
    assert decoded[0]["address"] is None
    assert decoded[0]["city"] is None


def test_property_record_includes_tract_field():
    df = _df(_row(tract="Census Tract 12.02, Sangamon County, IL"))
    records = ewd.build_properties_records(df)
    assert records[0]["tract"] == "Census Tract 12.02, Sangamon County, IL"


def test_missing_tract_becomes_json_null_not_a_bare_nan_token():
    """A location_approximate (or otherwise tract_unassigned) row has no
    usable tract -- same _str_or_none nullable-text handling as county/
    district, not a special case."""
    df = _df(_row(tract=pd.NA))
    records = ewd.build_properties_records(df)
    encoded = json.dumps(records, allow_nan=False)  # must not raise
    assert "NaN" not in encoded
    assert json.loads(encoded)[0]["tract"] is None


def test_missing_required_column_fails_loudly_and_names_it():
    df = _df(_row()).drop(columns=["project"])
    with pytest.raises(ewd.MissingExportColumnsError, match="project"):
        ewd._validate_columns(df)


def test_export_writes_both_files(tmp_path):
    df = _df(_row(), _row(hud_id="UNASSIGNED", unassigned=True))
    properties_path, meta_path = ewd.export(
        df, tmp_path, hud_source_url="https://example.test/hud.zip"
    )

    assert properties_path == tmp_path / "properties.json"
    assert meta_path == tmp_path / "meta.json"

    properties = json.loads(properties_path.read_text())
    meta = json.loads(meta_path.read_text())

    assert len(properties) == 1
    assert meta["totalProperties"] == 1
    assert meta["excludedUnassignedCount"] == 1
    assert meta["locationApproximateCount"] == 0
    assert meta["boundaryVintage"] == "119th Congress (Census GENZ2025 cartographic boundary files)"
    assert meta["hudSourceUrl"] == "https://example.test/hud.zip"


def test_export_choropleth_writes_three_files_matching_meta_totals(tmp_path):
    df = _df(
        _row(hud_id="A", state="IL", county_geoid="17167", congressional_district_geoid="1713"),
        _row(hud_id="B", state="IL", county_geoid="17167", congressional_district_geoid="1713"),
        _row(hud_id="UNASSIGNED", unassigned=True),
    )

    world = Polygon([(-90.0, 37.0), (-90.0, 42.0), (-87.0, 42.0), (-87.0, 37.0)])
    state_gdf = gpd.GeoDataFrame(
        {"STATEFP": ["17"], "STUSPS": ["IL"], "NAME": ["Illinois"]},
        geometry=[world],
        crs="EPSG:4269",
    )
    county_gdf = gpd.GeoDataFrame(
        {"STATEFP": ["17"], "COUNTYFP": ["167"], "GEOID": ["17167"], "NAMELSAD": ["Sangamon County"]},
        geometry=[world],
        crs="EPSG:4269",
    )
    cd_gdf = gpd.GeoDataFrame(
        {"STATEFP": ["17"], "CD119FP": ["13"], "GEOID": ["1713"], "NAMELSAD": ["Congressional District 13"]},
        geometry=[world],
        crs="EPSG:4269",
    )

    _, meta_path = ewd.export(df, tmp_path, hud_source_url="https://example.test/hud.zip")
    state_path, county_path, district_path = ewd.export_choropleth(
        df, tmp_path, state_gdf=state_gdf, county_gdf=county_gdf, cd_gdf=cd_gdf
    )

    assert state_path == tmp_path / "choropleth-state.json"
    assert county_path == tmp_path / "choropleth-county.json"
    assert district_path == tmp_path / "choropleth-district.json"

    meta = json.loads(meta_path.read_text())

    def _total(path):
        geojson = json.loads(path.read_text())
        return sum(f["properties"]["propertyCount"] for f in geojson["features"])

    assert meta["totalProperties"] == 2
    assert _total(state_path) == meta["totalProperties"]
    assert _total(county_path) == meta["totalProperties"]
    assert _total(district_path) == meta["totalProperties"]
