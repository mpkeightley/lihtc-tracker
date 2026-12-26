"""Prepare website data from the HUD release. Apply location reviews and validation before writing records and geographic summaries."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

CREDIT_LABELS = {1: "4%", 2: "9%", 3: "Both", 4: "TCEP"}
TYPE_LABELS = {
    1: "New construction",
    2: "Acquisition and Rehab",
    3: "New construction and A/R",
    4: "Existing",
}

# Columns this export step depends on -- same "fail loudly, by name"
# discipline as the rest of this pipeline (clean.py, spatial_join.py,
# sanity_gate.py).
# Preserve existing CSV keys for reported values. HUD supplies both series.
UNIT_FIELDS = {
    "units": "n_units",
    "liUnits": "li_units",
    "adjustedUnits": "n_unitsr",
    "adjustedLiUnits": "li_unitr",
}

EXPORT_REQUIRED_COLUMNS = [
    "hud_id",
    "project",
    "proj_add",
    "proj_cty",
    "state",
    "county",
    "congressional_district",
    "tract",
    "display_latitude",
    "display_longitude",
    "location_approximate",
    *UNIT_FIELDS.values(),
    "yr_pis",
    "yr_pis_unknown",
    "yr_alloc",
    "yr_alloc_unknown",
    "credit",
    "type",
    "unassigned",
    "near_miss",
]


class MissingExportColumnsError(ValueError):
    """A column this export step depends on is absent from the input."""


def _validate_columns(df: pd.DataFrame) -> None:
    missing = [c for c in EXPORT_REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise MissingExportColumnsError(
            "Cannot export web data -- input is missing required column(s): "
            f"{missing}. This step expects sanity_gate.py's (already-passed) "
            f"input shape, which includes all of: {EXPORT_REQUIRED_COLUMNS}. "
            f"Columns actually found: {sorted(df.columns)}."
        )


def _nullable_int_or_none(value: object) -> int | None:
    """pandas' <NA> / NaN -> JSON null; a real value -> a plain Python int.

    json.dumps chokes on pandas' own NA/NaT sentinels, and would otherwise
    render a real NaN as the non-standard, JSON-illegal token `NaN` -- so
    every nullable numeric column gets funneled through this before export.
    """
    if pd.isna(value):
        return None
    return int(value)


def _str_or_none(value: object) -> str | None:
    """Same problem as `_nullable_int_or_none`, for text columns."""
    if pd.isna(value):
        return None
    return str(value)


def _included(df):
    # Only explicitly reviewed national-only records survive without a state.
    return df.loc[~df["unassigned"] | df.get("national_only", False)]


def build_properties_records(df: pd.DataFrame) -> list[dict]:
    """Convert the included rows into the frontend's JSON shape.

    One dict per property. Field names here are this export step's own
    naming choice (not HUD's raw column names) -- short, frontend-friendly,
    and stable regardless of what HUD calls the underlying column, so a
    future HUD rename only has to be fixed in one place (this function),
    not in every piece of JavaScript that reads properties.json.
    """
    assigned = _included(df)

    records = []
    for row in assigned.itertuples(index=False):
        row = row._asdict()
        records.append(
            {
                "id": row["hud_id"],
                "name": _str_or_none(row["project"]),
                "address": _str_or_none(row["proj_add"]),
                "city": _str_or_none(row["proj_cty"]),
                "state": _str_or_none(row["state"]),
                "county": _str_or_none(row["county"]),
                "district": _str_or_none(row["congressional_district"]),
                "tract": _str_or_none(row["tract"]),
                # display_latitude/display_longitude, NOT raw latitude/
                # longitude -- see EXPORT_REQUIRED_COLUMNS's comment above.
                "lat": None if pd.isna(row["display_latitude"]) else float(row["display_latitude"]),
                "lon": None if pd.isna(row["display_longitude"]) else float(row["display_longitude"]),
                **{key: _nullable_int_or_none(row[col]) for key, col in UNIT_FIELDS.items()},
                "yrPis": _nullable_int_or_none(row["yr_pis"]),
                "yrPisUnknown": bool(row["yr_pis_unknown"]),
                "yrAlloc": _nullable_int_or_none(row["yr_alloc"]),
                "yrAllocUnknown": bool(row["yr_alloc_unknown"]),
                "credit": CREDIT_LABELS.get(int(row["credit"]), "Unknown")
                if pd.notna(row["credit"])
                else None,
                "constructionType": TYPE_LABELS.get(int(row["type"]), "Unknown")
                if pd.notna(row["type"])
                else None,
                "nearMiss": bool(row["near_miss"]),
                # State centers and representative development sites.
                "locationApproximate": bool(row["location_approximate"]),
                **(row["location_review"] if isinstance(row.get("location_review"), dict) else {}),
            }
        )
    return records


def build_meta(df: pd.DataFrame, *, hud_source_url: str) -> dict:
    assigned = _included(df)
    known_pis_years = assigned.loc[~assigned["yr_pis_unknown"], "yr_pis"]

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hudSourceUrl": hud_source_url,
        "totalProperties": int(len(assigned)),
        "unitTotals": {
            key: _nullable_int_or_none(assigned[col].sum(min_count=1))
            for key, col in UNIT_FIELDS.items()
        },
        # A national-only record remains included in the export.
        "excludedUnassignedCount": len(df) - len(assigned),
        "nationalOnlyCount": int(assigned["unassigned"].sum()),
        "locationApproximateCount": int(assigned["location_approximate"].sum()),
        "stateCenterCount": int((assigned["location_approximate"] &
            assigned.get("location_review", pd.Series(index=assigned.index, dtype=object)).isna()).sum()),
        "noPinCount": int(assigned["display_latitude"].isna().sum()),
        "nearMissCount": int(assigned["near_miss"].sum()),
        "minYrPis": int(known_pis_years.min()) if len(known_pis_years) else None,
        "maxYrPis": int(known_pis_years.max()) if len(known_pis_years) else None,
        "boundaryVintage": "119th Congress (Census GENZ2025 cartographic boundary files)",
    }


def export(
    df: pd.DataFrame,
    out_dir: Path,
    *,
    hud_source_url: str,
) -> tuple[Path, Path]:
    """Write properties.json and meta.json into `out_dir`; return their paths.

    `df` must already have passed sanity_gate.run_gate() -- this function
    does not re-run the gate itself (that's main()'s job, below, mirroring
    the rest of this pipeline's "small composable scripts, one per module"
    shape) and trusts its caller not to skip that step.
    """
    _validate_columns(df)
    out_dir.mkdir(parents=True, exist_ok=True)

    properties_path = out_dir / "properties.json"
    meta_path = out_dir / "meta.json"

    properties_path.write_text(
        json.dumps(build_properties_records(df), allow_nan=False, separators=(",", ":"))
    )
    meta_path.write_text(
        json.dumps(build_meta(df, hud_source_url=hud_source_url), indent=2, allow_nan=False)
    )

    return properties_path, meta_path


def export_choropleth(
    df: pd.DataFrame,
    out_dir: Path,
    *,
    state_gdf,
    county_gdf,
    cd_gdf,
) -> tuple[Path, Path, Path]:
    """Write choropleth-state.json, choropleth-county.json, and choropleth-district.json into `out_dir`; return their paths."""
    import aggregate_choropleth  # deferred -- see main()'s own imports below for why

    out_dir.mkdir(parents=True, exist_ok=True)

    state_path = out_dir / "choropleth-state.json"
    county_path = out_dir / "choropleth-county.json"
    district_path = out_dir / "choropleth-district.json"

    state_path.write_text(json.dumps(aggregate_choropleth.build_state_choropleth(df, state_gdf)))
    county_path.write_text(
        json.dumps(aggregate_choropleth.build_county_choropleth(df, county_gdf, state_gdf))
    )
    district_path.write_text(
        json.dumps(aggregate_choropleth.build_district_choropleth(df, cd_gdf, state_gdf))
    )

    return state_path, county_path, district_path


def main() -> None:
    # Deferred imports: this CLI wires together every earlier pipeline
    # module end-to-end, but a caller that only wants export()'s (or
    # export_choropleth()'s) own functions (e.g. a test, or a future
    # notebook) shouldn't have to pay for importing fetch/clean/
    # spatial_join/sanity_gate/aggregate_choropleth at module load time.
    import fetch
    import clean
    import spatial_join
    import location_reviews
    import sanity_gate
    import aggregate_choropleth

    parser = argparse.ArgumentParser(
        description=(
            "Run the full pipeline end-to-end (fetch -> clean -> spatial join -> "
            "sanity gate -> export) and write web/data/properties.json, meta.json, "
            "and the three choropleth-*.json aggregate files. This is the script "
            "the annual refresh actually runs."
        )
    )
    parser.add_argument(
        "--source",
        default=fetch.DEFAULT_HUD_URL,
        help="URL or local path to HUD's release (see fetch.py); default: HUD's live URL",
    )
    parser.add_argument(
        "--pipeline-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "data",
        help="Working directory for intermediate pipeline files (default: pipeline/data/)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "web" / "data",
        help="Directory to write properties.json/meta.json into (default: web/data/)",
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=sanity_gate.DEFAULT_BASELINE_PATH,
        help="Path to the sanity gate's baseline JSON file (default: pipeline/release_baseline.json)",
    )
    args = parser.parse_args()

    raw_path = fetch.fetch(args.source, args.pipeline_dir)
    cleaned = clean.clean_file(raw_path)

    boundary_dir = args.pipeline_dir / "boundaries"
    spatial_join.fetch_boundaries(boundary_dir)
    state_gdf = spatial_join.load_boundary_layer("state", boundary_dir)
    county_gdf = spatial_join.load_boundary_layer("county", boundary_dir)
    cd_gdf = spatial_join.load_boundary_layer("cd119", boundary_dir)
    tract_gdf = spatial_join.load_boundary_layer("tract", boundary_dir)
    geo = spatial_join.assign_geographies(cleaned, state_gdf, county_gdf, cd_gdf, tract_gdf)
    geo = location_reviews.apply_reviews(geo)

    try:
        sanity_gate.run_gate(geo, baseline_path=args.baseline)
    except sanity_gate.SanityGateFailure as exc:
        print(str(exc))
        raise SystemExit(1)

    properties_path, meta_path = export(geo, args.out_dir, hud_source_url=args.source)
    print(f"Wrote {properties_path} and {meta_path}")

    aggregate_choropleth.fetch_choropleth_boundaries(boundary_dir)
    choropleth_state_gdf = aggregate_choropleth.load_choropleth_boundary_layer("state", boundary_dir)
    choropleth_county_gdf = aggregate_choropleth.load_choropleth_boundary_layer("county", boundary_dir)
    choropleth_cd_gdf = aggregate_choropleth.load_choropleth_boundary_layer("cd119", boundary_dir)

    state_path, county_path, district_path = export_choropleth(
        geo,
        args.out_dir,
        state_gdf=choropleth_state_gdf,
        county_gdf=choropleth_county_gdf,
        cd_gdf=choropleth_cd_gdf,
    )
    print(f"Wrote {state_path}, {county_path}, and {district_path}")


if __name__ == "__main__":
    main()
