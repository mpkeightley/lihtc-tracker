"""Regression checks for spatial join."""

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Polygon

import spatial_join as sj

# At latitude 39 degrees N, a degree of longitude is roughly
# 111,320 m * cos(39 deg) =~ 86,500 m. Used below to place test points a
# specific, deliberate number of real-world meters away from a polygon edge
# -- rather than an arbitrary-looking degree offset -- so the near-miss
# fixture's intent (well within the 500 m buffer) and the far fixture's
# intent (nowhere close) are both self-explanatory.
METERS_PER_DEGREE_LON_AT_39N = 86_500

# --- Synthetic boundary layers -----------------------------------------------


@pytest.fixture
def state_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    return gpd.GeoDataFrame(
        {"STATEFP": ["90", "91"], "STUSPS": ["AA", "BB"], "NAME": ["State AA", "State BB"]},
        geometry=[aa, bb],
        crs=sj.POINTS_CRS,
    )


@pytest.fixture
def county_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "91"],
            "COUNTYFP": ["001", "001"],
            "GEOID": ["90001", "91001"],
            "NAMELSAD": ["Alpha County", "Beta County"],
        },
        geometry=[aa, bb],
        crs=sj.POINTS_CRS,
    )


@pytest.fixture
def cd_gdf() -> gpd.GeoDataFrame:
    aa = Polygon([(-99.0, 38.0), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 38.0)])
    bb = Polygon([(-98.0, 38.0), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 38.0)])
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "91"],
            "CD119FP": ["01", "01"],
            "GEOID": ["9001", "9101"],
            "NAMELSAD": ["Congressional District 1", "Congressional District 1"],
        },
        geometry=[aa, bb],
        crs=sj.POINTS_CRS,
    )


@pytest.fixture
def tract_gdf() -> gpd.GeoDataFrame:
    """Build two synthetic tract polygons for checking geographic assignments."""
    aa_1 = Polygon([(-99.0, 38.0), (-99.0, 39.5), (-98.0, 39.5), (-98.0, 38.0)])
    aa_2 = Polygon([(-99.0, 39.5), (-99.0, 40.0), (-98.0, 40.0), (-98.0, 39.5)])
    bb_1 = Polygon([(-98.0, 38.0), (-98.0, 39.5), (-97.0, 39.5), (-97.0, 38.0)])
    bb_2 = Polygon([(-98.0, 39.5), (-98.0, 40.0), (-97.0, 40.0), (-97.0, 39.5)])
    return gpd.GeoDataFrame(
        {
            "STATEFP": ["90", "90", "91", "91"],
            "COUNTYFP": ["001", "001", "001", "001"],
            "TRACTCE": ["000100", "000200", "000100", "000200"],
            "GEOID": ["90001000100", "90001000200", "91001000100", "91001000200"],
            "NAMELSAD": [
                "Census Tract 1",
                "Census Tract 2",
                "Census Tract 1",
                "Census Tract 2",
            ],
            "STUSPS": ["AA", "AA", "BB", "BB"],
            "NAMELSADCO": ["Alpha County", "Alpha County", "Beta County", "Beta County"],
        },
        geometry=[aa_1, aa_2, bb_1, bb_2],
        crs=sj.POINTS_CRS,
    )


def _make_df(rows: list[dict]) -> pd.DataFrame:
    """Build a minimal stand-in for clean.py's cleaned output.

    assign_geographies() reads latitude/longitude/missing_coordinates/
    proj_st -- it doesn't need clean.py's full REQUIRED_COLUMNS list -- so
    the test fixture only supplies those, plus a human-readable `label` for
    identifying rows in assertions.

    `proj_st` defaults to <NA> for any row that doesn't specify it: most
    tests in this file exercise the real point-in-polygon join and have no
    interest in the proj_st fallback at all, so leaving it unset must
    reproduce the exact pre-fallback behavior (a row with no usable proj_st
    stays fully unassigned -- see the "no usable proj_st" tests below for
    where that matters).
    """
    df = pd.DataFrame(rows)
    if "proj_st" not in df.columns:
        df["proj_st"] = pd.NA
    return df


# --- Happy path ---------------------------------------------------------------


def test_point_well_inside_a_polygon_is_assigned_that_polygons_geography(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    df = _make_df(
        [{"label": "deep_in_aa", "latitude": 39.0, "longitude": -98.7, "missing_coordinates": False}]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["state"] == "AA"
    assert row["county"] == "Alpha County"
    assert row["county_geoid"] == "90001"
    assert row["congressional_district"] == "AA-01"
    assert row["congressional_district_geoid"] == "9001"

    assert row["unassigned"] == False
    assert row["near_miss"] == False
    assert row["state_unassigned"] == False
    assert row["county_unassigned"] == False
    assert row["cd_unassigned"] == False

    # A row the real join placed successfully is never location_approximate
    # -- display_latitude/display_longitude just mirror its own real,
    # HUD-reported coordinate.
    assert row["location_approximate"] == False
    assert row["display_latitude"] == row["latitude"]
    assert row["display_longitude"] == row["longitude"]


# --- Edge case: point near a shared boundary line ----------------------------


def test_point_near_boundary_resolves_to_exactly_one_side(state_gdf, county_gdf, cd_gdf, tract_gdf):
    # Both points sit a small, deliberate distance from the shared edge at
    # longitude -98.0 -- not exactly on it -- one on each side.
    df = _make_df(
        [
            {"label": "just_aa_side", "latitude": 39.0, "longitude": -98.001, "missing_coordinates": False},
            {"label": "just_bb_side", "latitude": 39.0, "longitude": -97.999, "missing_coordinates": False},
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)

    aa_row = result.loc[result["label"] == "just_aa_side"].iloc[0]
    bb_row = result.loc[result["label"] == "just_bb_side"].iloc[0]

    # Each point lands on exactly one side -- not both, and not neither.
    assert aa_row["state"] == "AA"
    assert aa_row["unassigned"] == False
    assert bb_row["state"] == "BB"
    assert bb_row["unassigned"] == False

    # And it's a clean hit, not a near-miss rescue -- these points are well
    # inside their respective polygons' interiors, just close to the edge.
    assert aa_row["near_miss"] == False
    assert bb_row["near_miss"] == False


# --- Edge case: no polygon anywhere nearby (or no coordinate at all) --------


def test_point_far_from_every_polygon_is_unassigned_not_forced_to_nearest(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    df = _make_df(
        [{"label": "middle_of_nowhere", "latitude": 10.0, "longitude": -50.0, "missing_coordinates": False}]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["unassigned"] == True
    assert row["near_miss"] == False
    assert pd.isna(row["state"])
    assert pd.isna(row["county"])
    assert pd.isna(row["congressional_district"])


def test_missing_coordinates_row_is_unassigned_never_a_near_miss(state_gdf, county_gdf, cd_gdf, tract_gdf):
    df = _make_df(
        [
            {
                "label": "no_coords",
                "latitude": float("nan"),
                "longitude": float("nan"),
                "missing_coordinates": True,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["unassigned"] == True
    assert row["near_miss"] == False
    assert row["state_unassigned"] == True
    assert row["county_unassigned"] == True
    assert row["cd_unassigned"] == True
    assert row["tract_unassigned"] == True


def test_missing_coordinate_row_with_usable_proj_st_is_rescued_to_state_centroid(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    """A row with NO coordinate at all, but a proj_st matching a real state
    in state_gdf, must be rescued into that state at the state level only --
    county/cd stay unassigned (there's no way to know those from proj_st
    alone), and the rescue must be disclosed via location_approximate, never
    silently presented as a real point-in-polygon hit."""
    df = _make_df(
        [
            {
                "label": "no_coords_but_proj_st",
                "latitude": float("nan"),
                "longitude": float("nan"),
                "missing_coordinates": True,
                "proj_st": "AA",
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["state"] == "AA"
    assert row["state_unassigned"] == False
    assert row["location_approximate"] == True
    assert row["unassigned"] == False

    # County/cd/tract remain exactly as the real join already determined --
    # untouched by the fallback, since proj_st carries no county/district/
    # tract information to fall back on.
    assert row["county_unassigned"] == True
    assert row["cd_unassigned"] == True
    assert row["tract_unassigned"] == True
    assert pd.isna(row["county"])
    assert pd.isna(row["congressional_district"])
    assert pd.isna(row["tract"])

    assert pd.isna(row["latitude"])
    assert pd.isna(row["longitude"])

    assert 38.0 <= row["display_latitude"] <= 40.0
    assert -99.0 <= row["display_longitude"] <= -98.0


def test_present_but_unplaceable_coordinate_with_usable_proj_st_is_also_rescued(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    df = _make_df(
        [
            {
                "label": "implausible_but_has_proj_st",
                "latitude": 0.0,
                "longitude": 170.0,
                "missing_coordinates": False,
                "proj_st": "BB",
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["state"] == "BB"
    assert row["state_unassigned"] == False
    assert row["location_approximate"] == True
    assert row["unassigned"] == False
    assert row["county_unassigned"] == True
    assert row["cd_unassigned"] == True
    assert row["tract_unassigned"] == True
    assert pd.isna(row["tract"])

    # The row's own real (if nonsensical) coordinate is untouched...
    assert row["latitude"] == 0.0
    assert row["longitude"] == 170.0
    # ...but display_latitude/display_longitude point at BB's centroid
    # instead, well away from the original implausible coordinate.
    assert 38.0 <= row["display_latitude"] <= 40.0
    assert -98.0 <= row["display_longitude"] <= -97.0


def test_state_unassigned_row_with_no_usable_proj_st_stays_fully_unassigned(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    """If proj_st is missing, blank, or doesn't match any real state, the
    fallback must NOT invent a placement -- the row stays exactly as fully
    unassigned as it was before this fallback existed."""
    df = _make_df(
        [
            {
                "label": "no_coords_no_proj_st",
                "latitude": float("nan"),
                "longitude": float("nan"),
                "missing_coordinates": True,
                "proj_st": pd.NA,
            },
            {
                "label": "no_coords_bad_proj_st",
                "latitude": float("nan"),
                "longitude": float("nan"),
                "missing_coordinates": True,
                "proj_st": "ZZ",  # not a real state/territory code
            },
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)

    for _, row in result.iterrows():
        assert row["state_unassigned"] == True
        assert row["location_approximate"] == False
        assert row["unassigned"] == True
        assert pd.isna(row["state"])
        assert pd.isna(row["display_latitude"])
        assert pd.isna(row["display_longitude"])


def test_state_centroids_land_within_each_states_own_polygon_bounds(state_gdf):
    centroids = sj._state_centroids(state_gdf)

    assert set(centroids) == {"AA", "BB"}

    aa_lat, aa_lon = centroids["AA"]
    assert 38.0 <= aa_lat <= 40.0
    assert -99.0 <= aa_lon <= -98.0

    bb_lat, bb_lon = centroids["BB"]
    assert 38.0 <= bb_lat <= 40.0
    assert -98.0 <= bb_lon <= -97.0


def test_point_just_outside_boundary_within_buffer_is_a_near_miss_not_unassigned(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    # 200 meters east of the BB polygon's eastern edge (longitude -97.0) --
    # comfortably inside the 500 m NEAR_MISS_BUFFER_METERS default, meant to
    # simulate a real waterfront property whose coordinate lands just
    # outside a cb file's simplified/shoreline-clipped edge.
    offset_deg = 200 / METERS_PER_DEGREE_LON_AT_39N
    df = _make_df(
        [
            {
                "label": "just_outside_edge",
                "latitude": 39.0,
                "longitude": -97.0 + offset_deg,
                "missing_coordinates": False,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    # Rescued into BB (the nearest polygon), not left unassigned.
    assert row["state"] == "BB"
    assert row["unassigned"] == False
    # ...but disclosed as a near-miss, not presented as a clean hit.
    assert row["near_miss"] == True
    assert row["state_near_miss"] == True
    assert row["tract"] == "Census Tract 1, Beta County, BB"
    assert row["tract_near_miss"] == True


def test_point_far_outside_buffer_is_unassigned_not_a_false_near_miss(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    # 5 km east of the BB polygon's eastern edge -- ten times the 500 m
    # buffer -- must NOT be rescued; a coordinate this far off is a real
    # miss, not shoreline-generalization noise.
    offset_deg = 5_000 / METERS_PER_DEGREE_LON_AT_39N
    df = _make_df(
        [
            {
                "label": "way_outside_edge",
                "latitude": 39.0,
                "longitude": -97.0 + offset_deg,
                "missing_coordinates": False,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["unassigned"] == True
    assert row["near_miss"] == False


def test_buffer_meters_zero_disables_near_miss_rescue(state_gdf, county_gdf, cd_gdf, tract_gdf):
    offset_deg = 50 / METERS_PER_DEGREE_LON_AT_39N  # 50 m -- would normally be rescued
    df = _make_df(
        [
            {
                "label": "tiny_offset",
                "latitude": 39.0,
                "longitude": -97.0 + offset_deg,
                "missing_coordinates": False,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf, buffer_meters=0)
    row = result.iloc[0]

    assert row["unassigned"] == True
    assert row["near_miss"] == False


# --- Integration: determinism -------------------------------------------------


def test_join_is_deterministic_across_repeated_runs(state_gdf, county_gdf, cd_gdf, tract_gdf):
    offset_deg = 200 / METERS_PER_DEGREE_LON_AT_39N
    df = _make_df(
        [
            {"label": "deep_in_aa", "latitude": 39.0, "longitude": -98.7, "missing_coordinates": False},
            {"label": "just_aa_side", "latitude": 39.0, "longitude": -98.001, "missing_coordinates": False},
            {"label": "just_bb_side", "latitude": 39.0, "longitude": -97.999, "missing_coordinates": False},
            {"label": "near_miss", "latitude": 39.0, "longitude": -97.0 + offset_deg, "missing_coordinates": False},
            {"label": "middle_of_nowhere", "latitude": 10.0, "longitude": -50.0, "missing_coordinates": False},
            {"label": "no_coords", "latitude": float("nan"), "longitude": float("nan"), "missing_coordinates": True},
        ]
    )

    first = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    second = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)

    pd.testing.assert_frame_equal(first, second)


def test_point_well_inside_a_tract_is_assigned_that_tracts_label(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    df = _make_df(
        [
            {
                "label": "deep_in_aa_tract_1",
                "latitude": 38.3,  # south half -- "Tract 1" (see tract_gdf fixture)
                "longitude": -98.7,
                "missing_coordinates": False,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["tract"] == "Census Tract 1, Alpha County, AA"
    assert row["tract_geoid"] == "90001000100"
    assert row["tract_unassigned"] == False
    assert row["tract_near_miss"] == False

    # Still correctly assigned at every other layer too -- tract is an
    # addition, not a replacement.
    assert row["state"] == "AA"
    assert row["county"] == "Alpha County"
    assert row["congressional_district"] == "AA-01"


def test_point_in_the_other_tract_half_gets_that_tracts_own_label(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    """A point on the OTHER side of the tract-only split (north of latitude
    39.5, still deep inside the same state/county/cd polygon) must resolve
    to the other tract, proving this layer's own finer-grained split is
    actually being read, not just inherited from the coarser county split."""
    df = _make_df(
        [
            {
                "label": "deep_in_bb_tract_2",
                "latitude": 39.8,  # north half -- "Tract 2"
                "longitude": -97.5,
                "missing_coordinates": False,
            }
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)
    row = result.iloc[0]

    assert row["tract"] == "Census Tract 2, Beta County, BB"
    assert row["tract_geoid"] == "91001000200"
    assert row["tract_unassigned"] == False
    # Same county/state as a "Tract 1" BB point would get -- tract is a
    # finer subdivision of the same county, not a competing geography.
    assert row["state"] == "BB"
    assert row["county"] == "Beta County"


def test_point_near_tract_split_resolves_to_exactly_one_tract(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    """Mirrors test_point_near_boundary_resolves_to_exactly_one_side, but for
    the tract-only internal split at latitude 39.5 -- a point a small,
    deliberate distance to either side must resolve to exactly one tract,
    not both or neither, while state/county/cd (which have no boundary here)
    are unaffected."""
    df = _make_df(
        [
            {"label": "just_south_of_split", "latitude": 39.499, "longitude": -98.7, "missing_coordinates": False},
            {"label": "just_north_of_split", "latitude": 39.501, "longitude": -98.7, "missing_coordinates": False},
        ]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, tract_gdf)

    south_row = result.loc[result["label"] == "just_south_of_split"].iloc[0]
    north_row = result.loc[result["label"] == "just_north_of_split"].iloc[0]

    assert south_row["tract"] == "Census Tract 1, Alpha County, AA"
    assert north_row["tract"] == "Census Tract 2, Alpha County, AA"
    assert south_row["tract_near_miss"] == False
    assert north_row["tract_near_miss"] == False
    # Both points are still deep inside the same AA state/county polygon --
    # the tract-only split doesn't leak into these other layers.
    assert south_row["state"] == north_row["state"] == "AA"
    assert south_row["county"] == north_row["county"] == "Alpha County"


def test_far_from_every_tract_but_inside_the_state_leaves_tract_unassigned(
    state_gdf, county_gdf, cd_gdf, tract_gdf
):
    """A property whose tract genuinely cannot be determined (here,
    engineered by handing assign_geographies a tract_gdf that doesn't cover
    this point at all) must leave tract/tract_geoid null and
    tract_unassigned True, WITHOUT affecting state/county/cd, which are
    joined against their own, separately-passed boundary layers -- the same
    "flag, don't guess, and don't let one layer's failure bleed into
    another's" discipline every other *_unassigned flag in this module
    already follows."""
    empty_tract_gdf = gpd.GeoDataFrame(
        {
            "STATEFP": [],
            "COUNTYFP": [],
            "TRACTCE": [],
            "GEOID": [],
            "NAMELSAD": [],
            "STUSPS": [],
            "NAMELSADCO": [],
        },
        geometry=[],
        crs=sj.POINTS_CRS,
    )
    df = _make_df(
        [{"label": "deep_in_aa", "latitude": 39.0, "longitude": -98.7, "missing_coordinates": False}]
    )
    result = sj.assign_geographies(df, state_gdf, county_gdf, cd_gdf, empty_tract_gdf)
    row = result.iloc[0]

    assert row["tract_unassigned"] == True
    assert pd.isna(row["tract"])
    assert pd.isna(row["tract_geoid"])
    # State/county/cd are entirely unaffected by tract's empty layer.
    assert row["state"] == "AA"
    assert row["county"] == "Alpha County"
    assert row["congressional_district"] == "AA-01"
    assert row["unassigned"] == False


# --- Unit test: cd119 label formatting ---------------------------------------


def test_format_cd_label_handles_numbered_and_at_large_districts():
    lookup = {"90": "AA"}
    assert sj._format_cd_label("90", "12", lookup) == "AA-12"
    assert sj._format_cd_label("90", "00", lookup) == "AA-AL"
    assert sj._format_cd_label("90", "98", lookup) == "AA-AL"
    assert pd.isna(sj._format_cd_label(float("nan"), "01", lookup))


# --- Unit test: tract label formatting ----------------------------------------


def test_format_tract_label_builds_self_contained_label_and_handles_missing_parts():
    assert (
        sj._format_tract_label("Census Tract 40.02", "Spokane County", "WA")
        == "Census Tract 40.02, Spokane County, WA"
    )
    assert pd.isna(sj._format_tract_label(float("nan"), "Spokane County", "WA"))
    assert pd.isna(sj._format_tract_label("Census Tract 40.02", float("nan"), "WA"))
    assert pd.isna(sj._format_tract_label("Census Tract 40.02", "Spokane County", float("nan")))
