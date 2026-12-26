"""Aggregate property and unit counts using the same geographic keys as the map. The browser uses simplified 1:5,000,000 outlines for display."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import geopandas as gpd
import pandas as pd

import spatial_join as sj

logger = logging.getLogger(__name__)

LARGE_FILE_WARNING_BYTES = 5_000_000

OUTPUT_CRS = "EPSG:4326"


CHOROPLETH_BOUNDARY_LAYERS = {
    "state": {
        "url": f"{sj.BOUNDARY_BASE_URL}/cb_2025_us_state_5m.zip",
        "shp_name": "cb_2025_us_state_5m.shp",
        "required_columns": ["STATEFP", "STUSPS", "NAME"],
    },
    "county": {
        "url": f"{sj.BOUNDARY_BASE_URL}/cb_2025_us_county_5m.zip",
        "shp_name": "cb_2025_us_county_5m.shp",
        "required_columns": ["STATEFP", "COUNTYFP", "GEOID", "NAMELSAD"],
    },
    "cd119": {
        "url": f"{sj.BOUNDARY_BASE_URL}/cb_2025_us_cd119_5m.zip",
        "shp_name": "cb_2025_us_cd119_5m.shp",
        "required_columns": ["STATEFP", "CD119FP", "GEOID", "NAMELSAD"],
    },
}


def fetch_choropleth_boundaries(
    out_dir: Path = sj.DEFAULT_BOUNDARY_DIR, force: bool = False
) -> dict:
    """Download/unzip this module's own (coarser) boundary layers.

    A thin wrapper around spatial_join.fetch_boundaries() -- reuses that
    function's download/extract/idempotency logic verbatim rather than a
    second, hand-rolled copy of it, passing CHOROPLETH_BOUNDARY_LAYERS
    instead of that module's own BOUNDARY_LAYERS. Extracts into the SAME
    `out_dir` tree spatial_join.py already uses (e.g.
    extracted/county/cb_2025_us_county_5m.shp, sitting alongside that same
    directory's own cb_2025_us_county_500k.shp) -- both this module's and
    spatial_join.py's boundary files end up visible together, since they're
    two different files, not the same key overwritten twice.
    """
    return sj.fetch_boundaries(out_dir, force=force, layers=CHOROPLETH_BOUNDARY_LAYERS)


def load_choropleth_boundary_layer(
    name: str, boundary_dir: Path = sj.DEFAULT_BOUNDARY_DIR
) -> gpd.GeoDataFrame:
    """Load one of this module's own (coarser) boundary layers by name
    ("state", "county", or "cd119" -- CHOROPLETH_BOUNDARY_LAYERS's keys).

    Thin wrapper around spatial_join.load_boundary_layer(), same reasoning
    as fetch_choropleth_boundaries() above: reuse the validated-load path
    (including its "fail loudly, by name, if Census renames a column"
    behavior), just pointed at this module's own layer specs.
    """
    return sj.load_boundary_layer(name, boundary_dir, layers=CHOROPLETH_BOUNDARY_LAYERS)


# Known counts distinguish a sum of zero from a group with no data.
UNIT_METRICS = ["unitTotal", "liUnitTotal", "totalKnown", "liKnown"]


def _aggregate_counts(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Count properties, units and known unit values within each assigned geography."""
    assigned = df.loc[~df["unassigned"]]
    grouped = assigned.groupby(group_col).agg(
        propertyCount=("hud_id", "size"),
        unitTotal=("n_unitsr", "sum"),
        liUnitTotal=("li_units", "sum"),
        totalKnown=("n_unitsr", "count"),
        liKnown=("li_units", "count"),
    )
    grouped["unitTotal"] = grouped["unitTotal"].fillna(0)
    return grouped.reset_index()


def _merge_onto_boundary(
    boundary_gdf: gpd.GeoDataFrame,
    counts_df: pd.DataFrame,
    boundary_key: str,
    count_key: str,
) -> gpd.GeoDataFrame:
    """Keep every boundary, including polygons with zero properties."""
    merged = boundary_gdf.merge(counts_df, left_on=boundary_key, right_on=count_key, how="left")
    merged["propertyCount"] = merged["propertyCount"].fillna(0).astype(int)
    for key in UNIT_METRICS:
        merged[key] = merged[key].fillna(0).astype(int)
    return merged


def _to_geojson_dict(gdf: gpd.GeoDataFrame, columns: list[str], layer_name: str) -> dict:
    """Reproject to WGS 84 and log the uncompressed GeoJSON size."""
    out = gpd.GeoDataFrame(gdf[columns + ["geometry"]], geometry="geometry", crs=gdf.crs)
    out = out.to_crs(OUTPUT_CRS)
    geojson_str = out.to_json()
    size_bytes = len(geojson_str.encode("utf-8"))

    log = logger.warning if size_bytes > LARGE_FILE_WARNING_BYTES else logger.info
    log(
        "choropleth-%s.json: %d polygon(s), %d bytes (%.1f MB) raw GeoJSON%s",
        layer_name,
        len(out),
        size_bytes,
        size_bytes / 1_000_000,
        " -- display file exceeds 5 MB"
        if size_bytes > LARGE_FILE_WARNING_BYTES
        else "",
    )

    return json.loads(geojson_str)


def build_state_choropleth(df: pd.DataFrame, state_gdf: gpd.GeoDataFrame) -> dict:
    """Attach state counts to the simplified display boundaries."""
    counts = _aggregate_counts(df, "state")
    merged = _merge_onto_boundary(state_gdf, counts, boundary_key="STUSPS", count_key="state")
    # counts_df's own "state" column (the group key) and state_gdf's "STUSPS"
    # now both carry the same value on every row -- drop the former before
    # renaming the latter to "state", or the rename below would collide with
    # a column of that name that already exists (GeoDataFrame.to_json()
    # refuses to serialize duplicate column names).
    merged = merged.drop(columns=["state"]).rename(columns={"STUSPS": "state", "NAME": "name"})
    return _to_geojson_dict(merged, ["state", "name", "propertyCount", *UNIT_METRICS], "state")


def build_county_choropleth(
    df: pd.DataFrame, county_gdf: gpd.GeoDataFrame, state_gdf: gpd.GeoDataFrame
) -> dict:
    """Match county identifiers to display polygons, retaining counties without projects."""
    counts = _aggregate_counts(df, "county_geoid")
    merged = _merge_onto_boundary(county_gdf, counts, boundary_key="GEOID", count_key="county_geoid")
    statefp_to_stusps = sj.build_statefp_to_stusps(state_gdf)
    merged["state"] = merged["STATEFP"].map(statefp_to_stusps)
    merged = merged.rename(columns={"GEOID": "countyGeoid", "NAMELSAD": "county"})
    return _to_geojson_dict(
        merged, ["countyGeoid", "county", "state", "propertyCount", *UNIT_METRICS], "county"
    )


def build_district_choropleth(
    df: pd.DataFrame, cd_gdf: gpd.GeoDataFrame, state_gdf: gpd.GeoDataFrame
) -> dict:
    """One feature per congressional district polygon, every one of cd_gdf's polygons included."""
    counts = _aggregate_counts(df, "congressional_district_geoid")
    merged = _merge_onto_boundary(
        cd_gdf, counts, boundary_key="GEOID", count_key="congressional_district_geoid"
    )
    statefp_to_stusps = sj.build_statefp_to_stusps(state_gdf)
    merged["district"] = [
        sj._format_cd_label(fp, num, statefp_to_stusps)
        for fp, num in zip(merged["STATEFP"], merged["CD119FP"])
    ]
    merged = merged.rename(columns={"GEOID": "districtGeoid"})
    return _to_geojson_dict(
        merged, ["districtGeoid", "district", "propertyCount", *UNIT_METRICS], "district"
    )
