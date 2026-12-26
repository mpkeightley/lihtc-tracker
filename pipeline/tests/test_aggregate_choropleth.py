"""Regression checks for aggregate choropleth."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Polygon

import aggregate_choropleth as ac
import spatial_join as sj

# --- Synthetic boundary layers ------------------------------------------------


@pytest.fixture
def state_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    cc = Polygon([(-97.0, 38.0), (-97.0, 40.0), (-96.0, 40.0), (-96.0, 38.0)])  # zero properties
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "91", "92"],
            "STUSPS": ["AA", "BB", "CC"],
            "NAME": ["State AA", "State BB", "State CC"],
        },
        geometry=[aa, bb, cc],
        crs=sj.POINTS_CRS,
    )


@pytest.fixture
def county_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    cc = Polygon([(-97.0, 38.0), (-97.0, 40.0), (-96.0, 40.0), (-96.0, 38.0)])  # zero properties
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "91", "92"],
            "COUNTYFP": ["001", "001", "001"],
            "GEOID": ["90001", "91001", "92001"],
            "NAMELSAD": ["Alpha County", "Beta County", "Gamma County"],
        },
        geometry=[aa, bb, cc],
        crs=sj.POINTS_CRS,
    )


@pytest.fixture
def cd_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    cc = Polygon([(-97.0, 38.0), (-97.0, 40.0), (-96.0, 40.0), (-96.0, 38.0)])  # zero properties
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "91", "92"],
            "CD119FP": ["01", "01", "01"],
            "GEOID": ["9001", "9101", "9201"],
            "NAMELSAD": ["Congressional District 1"] * 3,
        },
        geometry=[aa, bb, cc],
        crs=sj.POINTS_CRS,
    )


def _row(**overrides) -> dict:
    """A minimal stand-in for one row of spatial_join.py's output -- only the
    columns aggregate_choropleth.py actually reads."""
    base = dict(
        hud_id="X1",
        state="AA",
        county_geoid="90001",
        congressional_district_geoid="9001",
        n_units=3,  # ensure map sums use the separate HUD-adjusted column
        n_unitsr=10,
        li_units=2,
        li_unitr=10,
        unassigned=False,
        location_approximate=False,
    )
    base.update(overrides)
    return base


def _df(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


def _features_by(result: dict, key: str) -> dict:
    return {f["properties"][key]: f["properties"] for f in result["features"]}


def test_unit_totals_use_independent_fields_and_coverage(state_gdf):
    df = _df(_row(), _row(n_unitsr=20, li_units=None), _row(n_unitsr=None, li_units=0))
    state = _features_by(ac.build_state_choropleth(df, state_gdf), "state")["AA"]
    assert state["unitTotal"] == 30 and state["totalKnown"] == 2
    assert state["liUnitTotal"] == 2 and state["liKnown"] == 2


# --- Happy path: counts match a manual groupby --------------------------------


def test_state_choropleth_counts_match_manual_groupby(state_gdf):
    df = _df(
        _row(hud_id="A", state="AA", n_unitsr=10),
        _row(hud_id="B", state="AA", n_unitsr=5),
        _row(hud_id="C", state="BB", county_geoid="91001", congressional_district_geoid="9101", n_unitsr=20),
    )
    result = ac.build_state_choropleth(df, state_gdf)
    features = _features_by(result, "state")

    manual = (
        df.loc[~df["unassigned"]]
        .groupby("state")
        .agg(propertyCount=("hud_id", "size"), unitTotal=("n_unitsr", "sum"))
    )
    assert features["AA"]["propertyCount"] == int(manual.loc["AA", "propertyCount"])
    assert features["AA"]["unitTotal"] == int(manual.loc["AA", "unitTotal"])
    assert features["BB"]["propertyCount"] == int(manual.loc["BB", "propertyCount"])


def test_county_choropleth_counts_match_manual_groupby(state_gdf, county_gdf):
    df = _df(
        _row(hud_id="A", county_geoid="90001", n_unitsr=10),
        _row(hud_id="B", county_geoid="90001", n_unitsr=20),
        _row(hud_id="C", state="BB", county_geoid="91001", congressional_district_geoid="9101", n_unitsr=5),
    )
    result = ac.build_county_choropleth(df, county_gdf, state_gdf)
    features = _features_by(result, "countyGeoid")

    manual = (
        df.loc[~df["unassigned"]]
        .groupby("county_geoid")
        .agg(propertyCount=("hud_id", "size"), unitTotal=("n_unitsr", "sum"))
    )
    assert features["90001"]["propertyCount"] == int(manual.loc["90001", "propertyCount"])
    assert features["90001"]["unitTotal"] == int(manual.loc["90001", "unitTotal"])
    assert features["91001"]["propertyCount"] == int(manual.loc["91001", "propertyCount"])
    # Sum across every polygon must equal the manual groupby's grand total --
    # nothing double-counted, nothing dropped.
    assert sum(f["propertyCount"] for f in features.values()) == int(manual["propertyCount"].sum())


def test_district_choropleth_counts_match_manual_groupby(state_gdf, cd_gdf):
    df = _df(
        _row(hud_id="A", congressional_district_geoid="9001", n_unitsr=10),
        _row(hud_id="B", state="BB", county_geoid="91001", congressional_district_geoid="9101", n_unitsr=7),
        _row(hud_id="C", state="BB", county_geoid="91001", congressional_district_geoid="9101", n_unitsr=3),
    )
    result = ac.build_district_choropleth(df, cd_gdf, state_gdf)
    features = _features_by(result, "districtGeoid")

    manual = (
        df.loc[~df["unassigned"]]
        .groupby("congressional_district_geoid")
        .agg(propertyCount=("hud_id", "size"), unitTotal=("n_unitsr", "sum"))
    )
    assert features["9001"]["propertyCount"] == int(manual.loc["9001", "propertyCount"])
    assert features["9101"]["propertyCount"] == int(manual.loc["9101", "propertyCount"])
    assert features["9101"]["unitTotal"] == int(manual.loc["9101", "unitTotal"])
    assert features["9001"]["district"] == "AA-01"
    assert features["9101"]["district"] == "BB-01"


# --- Edge case: a polygon with zero matching properties still appears --------


def test_county_with_zero_properties_still_appears_with_zero_count(state_gdf, county_gdf):
    df = _df(_row(hud_id="A", county_geoid="90001"))
    result = ac.build_county_choropleth(df, county_gdf, state_gdf)
    features = _features_by(result, "countyGeoid")

    # All three counties present -- Gamma (92001) never appears in `df` at
    # all, and must NOT be silently omitted.
    assert set(features) == {"90001", "91001", "92001"}
    assert features["92001"]["propertyCount"] == 0
    assert features["92001"]["unitTotal"] == 0
    assert features["92001"]["county"] == "Gamma County"


def test_district_with_zero_properties_still_appears_with_zero_count(state_gdf, cd_gdf):
    df = _df(_row(hud_id="A", congressional_district_geoid="9001"))
    result = ac.build_district_choropleth(df, cd_gdf, state_gdf)
    features = _features_by(result, "districtGeoid")

    assert set(features) == {"9001", "9101", "9201"}
    assert features["9201"]["propertyCount"] == 0
    assert features["9201"]["unitTotal"] == 0


def test_state_with_zero_properties_still_appears_with_zero_count(state_gdf):
    df = _df(_row(hud_id="A", state="AA"))
    result = ac.build_state_choropleth(df, state_gdf)
    features = _features_by(result, "state")

    assert set(features) == {"AA", "BB", "CC"}
    assert features["CC"]["propertyCount"] == 0


# --- Edge case: location_approximate excluded from county/district, kept in state


def test_location_approximate_property_counts_toward_state_only(state_gdf, county_gdf, cd_gdf):
    """A property spatial_join.py could only place at the state level (its
    own county_geoid/congressional_district_geoid are NaN -- see
    spatial_join.py's proj_st fallback) must count toward its state's total
    exactly like properties.json includes it, but must NOT inflate any
    county or district polygon's count -- there's genuinely no county/
    district to attribute it to."""
    df = _df(
        _row(
            hud_id="APPROX",
            state="AA",
            county_geoid=pd.NA,
            congressional_district_geoid=pd.NA,
            location_approximate=True,
            unassigned=False,
            n_unitsr=7,
        )
    )

    state_features = _features_by(ac.build_state_choropleth(df, state_gdf), "state")
    assert state_features["AA"]["propertyCount"] == 1
    assert state_features["AA"]["unitTotal"] == 7

    county_features = _features_by(ac.build_county_choropleth(df, county_gdf, state_gdf), "countyGeoid")
    assert all(f["propertyCount"] == 0 for f in county_features.values())

    district_features = _features_by(ac.build_district_choropleth(df, cd_gdf, state_gdf), "districtGeoid")
    assert all(f["propertyCount"] == 0 for f in district_features.values())


# --- Edge case: a fully unassigned property is excluded from every level ----


def test_fully_unassigned_property_excluded_from_every_level(state_gdf, county_gdf, cd_gdf):
    df = _df(_row(hud_id="DROP", unassigned=True))

    state_features = _features_by(ac.build_state_choropleth(df, state_gdf), "state")
    county_features = _features_by(ac.build_county_choropleth(df, county_gdf, state_gdf), "countyGeoid")
    district_features = _features_by(ac.build_district_choropleth(df, cd_gdf, state_gdf), "districtGeoid")

    assert sum(f["propertyCount"] for f in state_features.values()) == 0
    assert sum(f["propertyCount"] for f in county_features.values()) == 0
    assert sum(f["propertyCount"] for f in district_features.values()) == 0


# --- Integration: determinism -------------------------------------------------


def test_choropleth_aggregation_is_deterministic_across_repeated_runs(state_gdf, county_gdf, cd_gdf):
    df = _df(
        _row(hud_id="A"),
        _row(hud_id="B", state="BB", county_geoid="91001", congressional_district_geoid="9101"),
    )

    first = ac.build_county_choropleth(df, county_gdf, state_gdf)
    second = ac.build_county_choropleth(df, county_gdf, state_gdf)
    assert first == second

    first_d = ac.build_district_choropleth(df, cd_gdf, state_gdf)
    second_d = ac.build_district_choropleth(df, cd_gdf, state_gdf)
    assert first_d == second_d

    first_s = ac.build_state_choropleth(df, state_gdf)
    second_s = ac.build_state_choropleth(df, state_gdf)
    assert first_s == second_s


# --- Shape sanity: output is well-formed GeoJSON ------------------------------


def test_build_functions_return_a_feature_collection_with_geometry(state_gdf, county_gdf, cd_gdf):
    df = _df(_row(hud_id="A"))
    for result in (
        ac.build_state_choropleth(df, state_gdf),
        ac.build_county_choropleth(df, county_gdf, state_gdf),
        ac.build_district_choropleth(df, cd_gdf, state_gdf),
    ):
        assert result["type"] == "FeatureCollection"
        assert len(result["features"]) == 3
        for feature in result["features"]:
            assert feature["type"] == "Feature"
            assert feature["geometry"]["type"] == "Polygon"
            assert isinstance(feature["properties"]["propertyCount"], int)
            assert isinstance(feature["properties"]["unitTotal"], int)
