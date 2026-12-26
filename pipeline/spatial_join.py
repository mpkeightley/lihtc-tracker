"""Assign Census geographies using 1:500,000 boundaries. Preserve source coordinates separately from estimated display locations."""

from __future__ import annotations

import argparse
import logging
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import geopandas as gpd
import pandas as pd

logger = logging.getLogger(__name__)


BOUNDARY_BASE_URL = "https://www2.census.gov/geo/tiger/GENZ2025/shp"

BOUNDARY_LAYERS = {
    "state": {
        "url": f"{BOUNDARY_BASE_URL}/cb_2025_us_state_500k.zip",
        "shp_name": "cb_2025_us_state_500k.shp",
        "required_columns": ["STATEFP", "STUSPS", "NAME"],
    },
    "county": {
        "url": f"{BOUNDARY_BASE_URL}/cb_2025_us_county_500k.zip",
        "shp_name": "cb_2025_us_county_500k.shp",
        "required_columns": ["STATEFP", "COUNTYFP", "GEOID", "NAMELSAD"],
    },
    "cd119": {
        "url": f"{BOUNDARY_BASE_URL}/cb_2025_us_cd119_500k.zip",
        "shp_name": "cb_2025_us_cd119_500k.shp",
        "required_columns": ["STATEFP", "CD119FP", "GEOID", "NAMELSAD"],
    },
    "tract": {
        "url": f"{BOUNDARY_BASE_URL}/cb_2025_us_tract_500k.zip",
        "shp_name": "cb_2025_us_tract_500k.shp",
        "required_columns": [
            "STATEFP",
            "COUNTYFP",
            "TRACTCE",
            "GEOID",
            "NAMELSAD",
            "STUSPS",
            "NAMELSADCO",
        ],
    },
}

DEFAULT_BOUNDARY_DIR = Path(__file__).resolve().parent / "data" / "boundaries"

POINTS_CRS = "EPSG:4269"

DISTANCE_CRS = "EPSG:5070"

NEAR_MISS_BUFFER_METERS = 500.0


class MissingBoundaryColumnsError(ValueError):
    """A column this module depends on is absent (or was renamed) in a Census boundary file."""


# ---------------------------------------------------------------------------
# Fetching + loading the boundary files
# ---------------------------------------------------------------------------


def fetch_boundaries(
    out_dir: Path = DEFAULT_BOUNDARY_DIR,
    force: bool = False,
    layers: dict | None = None,
) -> dict[str, Path]:
    """Download and unzip boundary layers, if not already on disk."""
    # Imported lazily, not at module top, so that importing spatial_join.py
    # (e.g. from a test that only exercises the pure-Python join logic on
    # synthetic fixtures) never requires the `requests` package or a working
    # network connection -- only actually calling fetch_boundaries() does.
    from fetch import download

    layers = BOUNDARY_LAYERS if layers is None else layers

    paths: dict[str, Path] = {}
    for name, spec in layers.items():
        extracted_dir = out_dir / "extracted" / name
        shp_path = extracted_dir / spec["shp_name"]

        if shp_path.exists() and not force:
            logger.info("%s: already extracted at %s, skipping download", name, shp_path)
            paths[name] = shp_path
            continue

        zip_dir = out_dir / "raw"
        zip_filename = Path(urlparse(spec["url"]).path).name
        zip_path = zip_dir / zip_filename
        if not zip_path.exists() or force:
            zip_path = download(spec["url"], zip_dir)

        extracted_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extracted_dir)

        paths[name] = shp_path

    return paths


def load_boundary_layer(
    name: str,
    boundary_dir: Path = DEFAULT_BOUNDARY_DIR,
    layers: dict | None = None,
) -> gpd.GeoDataFrame:
    """Read a boundary file and check that it provides the required Census columns."""
    layers = BOUNDARY_LAYERS if layers is None else layers
    spec = layers[name]
    shp_path = boundary_dir / "extracted" / name / spec["shp_name"]
    gdf = gpd.read_file(shp_path)

    missing = [c for c in spec["required_columns"] if c not in gdf.columns]
    if missing:
        raise MissingBoundaryColumnsError(
            f"Census '{name}' boundary file is missing (or has renamed) expected "
            f"column(s): {missing}. This module expects all of: "
            f"{spec['required_columns']}. Columns actually found: "
            f"{sorted(gdf.columns)}. Census may have changed its cartographic "
            "boundary file schema -- check "
            "https://www.census.gov/geographies/mapping-files/time-series/geo/"
            "cartographic-boundary.html by hand before assuming this pipeline "
            "can proceed, then update BOUNDARY_LAYERS (or CHOROPLETH_BOUNDARY_LAYERS "
            "in pipeline/aggregate_choropleth.py, if `name` came from there)."
        )

    return gdf.reset_index(drop=True)


# ---------------------------------------------------------------------------
# The join itself
# ---------------------------------------------------------------------------


def _match_polygon_index(
    points: gpd.GeoDataFrame,
    polygons: gpd.GeoDataFrame,
    buffer_meters: float,
) -> tuple[pd.Series, pd.Series]:
    # Predicate "within" (strict interior), not "intersects": a point sitting
    # exactly on a shared edge between two adjacent polygons is `within`
    # *neither* of them, so it can never double-match two states/counties/
    # districts at once. That's the correct behavior for the "resolves to
    # exactly one side, not both or neither" requirement -- a point that
    # lands squarely inside one polygon and doesn't touch the shared edge at
    # all matches only that one; a point that genuinely does sit on the line
    # (vanishingly rare with real float coordinates, but not impossible)
    # correctly falls through to the near-miss step below instead of being
    # arbitrarily credited to whichever polygon happens to come first.
    exact = gpd.sjoin(
        points[["geometry"]], polygons[["geometry"]], how="left", predicate="within"
    )
    # A clean Census cb layer shouldn't have overlapping polygons, but
    # nothing *enforces* that here -- if a point ever did match more than
    # one polygon, keep the first match deterministically (rather than,
    # say, whatever order the spatial index happened to return them in)
    # so re-running the join can never produce a different answer.
    exact = exact[~exact.index.duplicated(keep="first")]
    # Force the result back into points' own index and order -- sjoin's
    # output order isn't part of its documented contract, and every caller
    # of this function needs a guarantee it lines up 1:1 with `points`.
    exact = exact.reindex(points.index)

    matched = exact["index_right"]
    near_miss = pd.Series(False, index=points.index)

    unmatched_mask = matched.isna()
    if buffer_meters > 0 and unmatched_mask.any():
        # Only reproject + search the (typically small) unmatched subset --
        # everything that already matched exactly is left alone.
        pts_unmatched = points.loc[unmatched_mask, ["geometry"]].to_crs(DISTANCE_CRS)
        polys_proj = polygons[["geometry"]].to_crs(DISTANCE_CRS)

        nearest = gpd.sjoin_nearest(
            pts_unmatched,
            polys_proj,
            how="left",
            distance_col="_dist_m",
            max_distance=buffer_meters,
        )
        # Deterministic tie-break for the (rare) case of two polygons at
        # numerically equal distance: sort by distance, then by the
        # candidate polygon's own positional index, so the outcome never
        # depends on the internal traversal order of whatever spatial index
        # sjoin_nearest builds -- re-running the join must always agree.
        nearest = nearest.sort_values(["_dist_m", "index_right"])
        nearest = nearest[~nearest.index.duplicated(keep="first")]

        found = nearest["index_right"].dropna()
        matched.loc[found.index] = found
        near_miss.loc[found.index] = True

    return matched, near_miss


def _lookup(polygons: gpd.GeoDataFrame, matched_position: pd.Series, column: str) -> pd.Series:
    """Pull one attribute column from whichever polygon each point matched.

    `matched_position` is `_match_polygon_index`'s first return value --
    `polygons`' own positional index per point, NaN where nothing matched.
    """
    out = pd.Series(pd.NA, index=matched_position.index, dtype="object")
    hit = matched_position.dropna()
    if len(hit):
        out.loc[hit.index] = polygons.loc[hit.astype(int).to_numpy(), column].to_numpy()
    return out


def build_statefp_to_stusps(state_gdf: gpd.GeoDataFrame) -> dict:
    """Build the {STATEFP: STUSPS} lookup used to stitch a 2-letter postal
    code onto a layer (cd119, county) that only carries the state's numeric
    FIPS code, not its own postal abbreviation.

    Factored out here (rather than each call site building the same
    `dict(zip(state_gdf["STATEFP"], state_gdf["STUSPS"]))` inline) since
    this exact one-liner used to be duplicated three times: once in this
    module's own assign_geographies() (for _format_cd_label below) and once
    in each of aggregate_choropleth.py's build_county_choropleth() and
    build_district_choropleth(). All three now call this single function
    instead.
    """
    return dict(zip(state_gdf["STATEFP"], state_gdf["STUSPS"]))


def _format_cd_label(statefp: object, district_fp: object, statefp_to_stusps: dict) -> object:
    """Combine state abbreviation and district code to form a unique label."""
    if pd.isna(statefp) or pd.isna(district_fp):
        return pd.NA
    stusps = statefp_to_stusps.get(statefp, f"FIPS{statefp}")
    code = str(district_fp)
    return f"{stusps}-AL" if code in ("00", "98") else f"{stusps}-{code}"


def _format_tract_label(namelsad: object, namelsadco: object, stusps: object) -> object:
    if pd.isna(namelsad) or pd.isna(namelsadco) or pd.isna(stusps):
        return pd.NA
    return f"{namelsad}, {namelsadco}, {stusps}"


def _state_centroids(state_gdf: gpd.GeoDataFrame) -> dict[str, tuple[float, float]]:
    """Compute each state/territory's approximate geographic center, once, keyed by its 2-letter STUSPS code."""
    projected_geometry = state_gdf.geometry.to_crs(DISTANCE_CRS)
    centroids_projected = projected_geometry.centroid
    centroids_geo = centroids_projected.to_crs(POINTS_CRS)
    return {
        stusps: (point.y, point.x)  # (latitude, longitude)
        for stusps, point in zip(state_gdf["STUSPS"], centroids_geo)
    }


def _assign_layer(
    points: gpd.GeoDataFrame,
    polygons: gpd.GeoDataFrame,
    columns: dict[str, str],
    buffer_meters: float,
) -> dict[str, pd.Series]:
    """Join `points` against one boundary layer and pull out named attributes.

    `columns` maps {output_name: polygon_column_name}, e.g.
    {"county": "NAMELSAD", "county_geoid": "GEOID"}. Returns a dict with one
    Series per output_name plus two bookkeeping Series -- "_unassigned" and
    "_near_miss" -- all aligned to `points.index`.
    """
    polygons = polygons.reset_index(drop=True)  # guarantee 0..n-1 positional index
    matched_position, near_miss = _match_polygon_index(points, polygons, buffer_meters)

    result = {name: _lookup(polygons, matched_position, col) for name, col in columns.items()}
    result["_unassigned"] = matched_position.isna()
    result["_near_miss"] = near_miss
    return result


def assign_geographies(
    df: pd.DataFrame,
    state_gdf: gpd.GeoDataFrame,
    county_gdf: gpd.GeoDataFrame,
    cd_gdf: gpd.GeoDataFrame,
    tract_gdf: gpd.GeoDataFrame,
    buffer_meters: float = NEAR_MISS_BUFFER_METERS,
) -> pd.DataFrame:
    df = df.copy()

    joinable = df.index[~df["missing_coordinates"]]

    out_cols: dict[str, pd.Series] = {
        "state": pd.Series(pd.NA, index=df.index, dtype="object"),
        "county": pd.Series(pd.NA, index=df.index, dtype="object"),
        "county_geoid": pd.Series(pd.NA, index=df.index, dtype="object"),
        "congressional_district": pd.Series(pd.NA, index=df.index, dtype="object"),
        "congressional_district_geoid": pd.Series(pd.NA, index=df.index, dtype="object"),
        "tract": pd.Series(pd.NA, index=df.index, dtype="object"),
        "tract_geoid": pd.Series(pd.NA, index=df.index, dtype="object"),
        "state_unassigned": pd.Series(True, index=df.index, dtype="bool"),
        "county_unassigned": pd.Series(True, index=df.index, dtype="bool"),
        "cd_unassigned": pd.Series(True, index=df.index, dtype="bool"),
        "tract_unassigned": pd.Series(True, index=df.index, dtype="bool"),
        "state_near_miss": pd.Series(False, index=df.index, dtype="bool"),
        "county_near_miss": pd.Series(False, index=df.index, dtype="bool"),
        "cd_near_miss": pd.Series(False, index=df.index, dtype="bool"),
        "tract_near_miss": pd.Series(False, index=df.index, dtype="bool"),
    }

    if len(joinable):
        points = gpd.GeoDataFrame(
            index=joinable,
            geometry=gpd.points_from_xy(
                df.loc[joinable, "longitude"], df.loc[joinable, "latitude"]
            ),
            crs=POINTS_CRS,
        )

        state_res = _assign_layer(points, state_gdf, {"state": "STUSPS"}, buffer_meters)
        out_cols["state"].loc[joinable] = state_res["state"]
        out_cols["state_unassigned"].loc[joinable] = state_res["_unassigned"]
        out_cols["state_near_miss"].loc[joinable] = state_res["_near_miss"]

        county_res = _assign_layer(
            points, county_gdf, {"county": "NAMELSAD", "county_geoid": "GEOID"}, buffer_meters
        )
        out_cols["county"].loc[joinable] = county_res["county"]
        out_cols["county_geoid"].loc[joinable] = county_res["county_geoid"]
        out_cols["county_unassigned"].loc[joinable] = county_res["_unassigned"]
        out_cols["county_near_miss"].loc[joinable] = county_res["_near_miss"]

        cd_res = _assign_layer(
            points,
            cd_gdf,
            {
                "_cd_statefp": "STATEFP",
                "_cd_number": "CD119FP",
                "congressional_district_geoid": "GEOID",
            },
            buffer_meters,
        )
        # Build the human-readable "CA-12" label using the STATE layer's own
        # STATEFP -> STUSPS mapping (not this point's own `state` result
        # above) -- keeping the cd label self-consistent with cd119's own
        # STATEFP is what lets a mismatch between the state and cd119
        # layers (a real data anomaly, however rare) surface as a visibly
        # odd label rather than being silently papered over by borrowing
        # the state layer's separately-computed answer for this same point.
        statefp_to_stusps = build_statefp_to_stusps(state_gdf)
        out_cols["congressional_district"].loc[joinable] = pd.Series(
            [
                _format_cd_label(fp, num, statefp_to_stusps)
                for fp, num in zip(cd_res["_cd_statefp"], cd_res["_cd_number"])
            ],
            index=joinable,
        )
        out_cols["congressional_district_geoid"].loc[joinable] = cd_res[
            "congressional_district_geoid"
        ]
        out_cols["cd_unassigned"].loc[joinable] = cd_res["_unassigned"]
        out_cols["cd_near_miss"].loc[joinable] = cd_res["_near_miss"]

        tract_res = _assign_layer(
            points,
            tract_gdf,
            {
                "_tract_namelsad": "NAMELSAD",
                "_tract_namelsadco": "NAMELSADCO",
                "_tract_stusps": "STUSPS",
                "tract_geoid": "GEOID",
            },
            buffer_meters,
        )
        out_cols["tract"].loc[joinable] = pd.Series(
            [
                _format_tract_label(namelsad, namelsadco, stusps)
                for namelsad, namelsadco, stusps in zip(
                    tract_res["_tract_namelsad"],
                    tract_res["_tract_namelsadco"],
                    tract_res["_tract_stusps"],
                )
            ],
            index=joinable,
        )
        out_cols["tract_geoid"].loc[joinable] = tract_res["tract_geoid"]
        out_cols["tract_unassigned"].loc[joinable] = tract_res["_unassigned"]
        out_cols["tract_near_miss"].loc[joinable] = tract_res["_near_miss"]

    for name, series in out_cols.items():
        df[name] = series


    df["display_latitude"] = df["latitude"]
    df["display_longitude"] = df["longitude"]
    df["location_approximate"] = False

    state_centroids = _state_centroids(state_gdf)
    rescuable = df["state_unassigned"] & df["proj_st"].isin(set(state_centroids))

    if rescuable.any():
        rescued_proj_st = df.loc[rescuable, "proj_st"]
        df.loc[rescuable, "state"] = rescued_proj_st
        df.loc[rescuable, "state_unassigned"] = False
        df.loc[rescuable, "location_approximate"] = True
        # county / county_unassigned / congressional_district / cd_unassigned /
        # tract / tract_unassigned are deliberately NOT touched here -- they
        # stay exactly what the real join already determined (almost
        # certainly still unassigned, since a bad/missing coordinate can't
        # be placed at the county, district, or tract level either, and
        # proj_st carries no county/district/tract information to fall back
        # on even if it could).
        lat_by_state = {stusps: lat for stusps, (lat, _lon) in state_centroids.items()}
        lon_by_state = {stusps: lon for stusps, (_lat, lon) in state_centroids.items()}
        df.loc[rescuable, "display_latitude"] = rescued_proj_st.map(lat_by_state)
        df.loc[rescuable, "display_longitude"] = rescued_proj_st.map(lon_by_state)

    df["unassigned"] = df["state_unassigned"]

    df["near_miss"] = (
        df["state_near_miss"] | df["county_near_miss"] | df["cd_near_miss"] | df["tract_near_miss"]
    )

    return df


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Join the cleaned HUD LIHTC file against current-vintage Census "
            "boundary files to assign state/county/congressional "
            "district/census tract."
        )
    )
    parser.add_argument(
        "input", type=Path, help="Path to clean.py's cleaned output (a Parquet file)"
    )
    parser.add_argument(
        "--boundary-dir",
        type=Path,
        default=DEFAULT_BOUNDARY_DIR,
        help=f"Directory boundary files are (or will be) stored under (default: {DEFAULT_BOUNDARY_DIR})",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output Parquet path (default: <input>_geo.parquet next to the input file)",
    )
    parser.add_argument(
        "--buffer-meters",
        type=float,
        default=NEAR_MISS_BUFFER_METERS,
        help=f"Near-miss buffer distance in meters (default: {NEAR_MISS_BUFFER_METERS})",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    fetch_boundaries(args.boundary_dir)
    state_gdf = load_boundary_layer("state", args.boundary_dir)
    county_gdf = load_boundary_layer("county", args.boundary_dir)
    cd_gdf = load_boundary_layer("cd119", args.boundary_dir)
    tract_gdf = load_boundary_layer("tract", args.boundary_dir)

    df = pd.read_parquet(args.input)
    result = assign_geographies(
        df, state_gdf, county_gdf, cd_gdf, tract_gdf, buffer_meters=args.buffer_meters
    )

    out_path = args.out or args.input.with_name(args.input.stem + "_geo.parquet")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(out_path, index=False)

    n = len(result)
    print(f"Joined {n:,} rows -> {out_path}")
    print(f"  unassigned (no usable state-level placement): {int(result['unassigned'].sum()):,} ({result['unassigned'].mean():.2%})")
    print(f"  location_approximate (proj_st fallback rescued these into their state): {int(result['location_approximate'].sum()):,}")
    print(f"  near_miss:  {int(result['near_miss'].sum()):,}")
    print(f"    state_unassigned:  {int(result['state_unassigned'].sum()):,}")
    print(f"    county_unassigned: {int(result['county_unassigned'].sum()):,}")
    print(f"    cd_unassigned:     {int(result['cd_unassigned'].sum()):,}")
    print(f"    tract_unassigned:  {int(result['tract_unassigned'].sum()):,}")


if __name__ == "__main__":
    main()
