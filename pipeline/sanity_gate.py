"""Validate property totals, missing assignments, coordinate bounds and unit counts before export. A failed run must leave the baseline unchanged."""

from __future__ import annotations

import argparse
import dataclasses
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

UNIT_COLUMNS = ["n_units", "li_units", "n_unitsr", "li_unitr"]
GATE_REQUIRED_COLUMNS = [
    "hud_id",
    *UNIT_COLUMNS,
    "latitude",
    "longitude",
    "missing_coordinates",
    "location_approximate",
    "unassigned",
]


class MissingRequiredGateColumnsError(ValueError):
    """A column this gate depends on is absent from the input DataFrame."""


def validate_columns(df: pd.DataFrame) -> None:
    missing = [c for c in GATE_REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise MissingRequiredGateColumnsError(
            "Cannot run the sanity gate -- input is missing required column(s): "
            f"{missing}. This gate expects geographic assignment output, which "
            f"includes all of: {GATE_REQUIRED_COLUMNS}. Columns actually found: "
            f"{sorted(df.columns)}. Did you pass in cleaned output "
            "instead, before the spatial join added `unassigned`?"
        )


ROW_COUNT_MIN_RATIO = 0.90
ROW_COUNT_MAX_RATIO = 1.25

LATITUDE_MIN = 13.0
LATITUDE_MAX = 72.0
LONGITUDE_MIN = -180.0
LONGITUDE_MAX = -64.0
PACIFIC_TERRITORY_LONGITUDE_MIN = 140.0
PACIFIC_TERRITORY_LONGITUDE_MAX = 150.0

SEED_BASELINE_ROW_COUNT = 55_345
SEED_BASELINE_UNASSIGNED_COUNT = 2_277
SEED_UNASSIGNED_RATE_CEILING = 0.07
SEED_BASELINE_INVERTED_UNIT_COUNT = 439
SEED_INVERTED_UNIT_RATE_CEILING = 0.02

DEFAULT_BASELINE_PATH = Path(__file__).resolve().parent / "release_baseline.json"


@dataclass(frozen=True)
class Baseline:

    row_count: int
    unassigned_count: int
    unassigned_rate_ceiling: float
    inverted_unit_count: int
    inverted_unit_rate_ceiling: float
    is_seeded: bool = False


DEFAULT_SEED_BASELINE = Baseline(
    row_count=SEED_BASELINE_ROW_COUNT,
    unassigned_count=SEED_BASELINE_UNASSIGNED_COUNT,
    unassigned_rate_ceiling=SEED_UNASSIGNED_RATE_CEILING,
    inverted_unit_count=SEED_BASELINE_INVERTED_UNIT_COUNT,
    inverted_unit_rate_ceiling=SEED_INVERTED_UNIT_RATE_CEILING,
    is_seeded=True,
)


def load_baseline(path: Path, seed_baseline: Baseline = DEFAULT_SEED_BASELINE) -> Baseline:
    """Read the baseline file, or fall back to `seed_baseline` if it's missing, empty, or unparseable."""
    if path.exists():
        try:
            raw = json.loads(path.read_text())
            if raw:
                return Baseline(
                    row_count=int(raw["row_count"]),
                    unassigned_count=int(raw["unassigned_count"]),
                    unassigned_rate_ceiling=float(raw["unassigned_rate_ceiling"]),
                    inverted_unit_count=int(raw["inverted_unit_count"]),
                    inverted_unit_rate_ceiling=float(raw["inverted_unit_rate_ceiling"]),
                    is_seeded=False,
                )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, OSError):
            pass  # fall through -- treated the same as "no file at all"
    return dataclasses.replace(seed_baseline, is_seeded=True)


def save_baseline(
    path: Path,
    *,
    row_count: int,
    unassigned_count: int,
    unassigned_rate_ceiling: float,
    inverted_unit_count: int,
    inverted_unit_rate_ceiling: float,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "row_count": row_count,
        "unassigned_count": unassigned_count,
        "unassigned_rate_ceiling": unassigned_rate_ceiling,
        "inverted_unit_count": inverted_unit_count,
        "inverted_unit_rate_ceiling": inverted_unit_rate_ceiling,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": (
            f"Written by sanity_gate.py after a passing gate run on {row_count:,} rows."
        ),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")


# ---------------------------------------------------------------------------
# Individual checks. Each returns a CheckResult -- run_gate() below collects
# all of them (rather than stopping at the first failure) so a human sees
# every problem in one pass, not one check failure per pipeline re-run.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def _negative_unit_mask(df: pd.DataFrame) -> pd.Series:
    return df[UNIT_COLUMNS].lt(0).any(axis=1)


def _inverted_unit_mask(df: pd.DataFrame) -> pd.Series:
    n, li = df["n_units"], df["li_units"]
    return n.notna() & li.notna() & (li > n)


def _implausible_coordinate_mask(df: pd.DataFrame) -> pd.Series:
    """True for rows with a present-but-implausible coordinate."""
    lat, lon = df["latitude"], df["longitude"]
    lat_ok = lat.between(LATITUDE_MIN, LATITUDE_MAX)
    lon_ok = lon.between(LONGITUDE_MIN, LONGITUDE_MAX) | lon.between(
        PACIFIC_TERRITORY_LONGITUDE_MIN, PACIFIC_TERRITORY_LONGITUDE_MAX
    )
    plausible = lat_ok & lon_ok
    already_disclosed = df["missing_coordinates"] | df["location_approximate"]
    return (~already_disclosed) & (~plausible)


def _describe_rows(df: pd.DataFrame, mask: pd.Series, describe_row, limit: int = 10) -> str:
    """Shared "list up to `limit` offending rows by hud_id, note how many more" formatter."""
    bad = df.loc[mask]
    examples = [describe_row(row) for _, row in bad.head(limit).iterrows()]
    more = f" (+{len(bad) - limit:,} more)" if len(bad) > limit else ""
    return "; ".join(examples) + more


def check_row_count(row_count: int, baseline: Baseline) -> CheckResult:
    lo = baseline.row_count * ROW_COUNT_MIN_RATIO
    hi = baseline.row_count * ROW_COUNT_MAX_RATIO
    passed = lo <= row_count <= hi
    source = (
        "the seeded baseline (no usable prior-release baseline file found)"
        if baseline.is_seeded
        else "the previously-published release's baseline"
    )
    detail = (
        f"{row_count:,} rows vs {source} of {baseline.row_count:,} rows -- allowed "
        f"range is {ROW_COUNT_MIN_RATIO:.0%} to {ROW_COUNT_MAX_RATIO:.0%} of that "
        f"({lo:,.0f}-{hi:,.0f} rows)"
    )
    return CheckResult("row_count", passed, detail)


def check_negative_unit_counts(df: pd.DataFrame) -> CheckResult:
    mask = _negative_unit_mask(df)
    if not mask.any():
        return CheckResult(
            "negative_unit_counts", True, "no negative reported or adjusted counts found"
        )

    def describe(row: pd.Series) -> str:
        parts = [f"{col}={row[col]}" for col in UNIT_COLUMNS
                 if pd.notna(row[col]) and row[col] < 0]
        return f"{row['hud_id']} ({', '.join(parts)})"

    count = int(mask.sum())
    detail = f"{count:,} row(s) with a negative unit count: " + _describe_rows(df, mask, describe)
    return CheckResult("negative_unit_counts", False, detail)


def check_inverted_unit_rate(df: pd.DataFrame, baseline: Baseline) -> CheckResult:
    mask = _inverted_unit_mask(df)
    count = int(mask.sum())
    rate = count / len(df) if len(df) else 0.0
    passed = rate <= baseline.inverted_unit_rate_ceiling
    seeded_note = " [seeded ceiling]" if baseline.is_seeded else ""

    if passed:
        detail = (
            f"{count:,}/{len(df):,} rows ({rate:.2%}) have li_units > n_units, within "
            f"the {baseline.inverted_unit_rate_ceiling:.2%} ceiling{seeded_note}. "
            "The data retain the original HUD values for "
            "these records."
        )
    else:

        def describe(row: pd.Series) -> str:
            return f"{row['hud_id']} (li_units={row['li_units']} > n_units={row['n_units']})"

        detail = (
            f"{count:,}/{len(df):,} rows ({rate:.2%}) have li_units > n_units -- above "
            f"the {baseline.inverted_unit_rate_ceiling:.2%} ceiling{seeded_note}, a real "
            "spike rather than the ordinary baseline level of this known quirk: "
            + _describe_rows(df, mask, describe)
        )
    return CheckResult("inverted_unit_rate", passed, detail)


def check_coordinate_bounds(df: pd.DataFrame) -> CheckResult:
    mask = _implausible_coordinate_mask(df)
    if not mask.any():
        return CheckResult(
            "coordinate_bounds",
            True,
            "all non-missing, non-location_approximate coordinates fall within plausible "
            f"US-plus-territories bounds (lat {LATITUDE_MIN}-{LATITUDE_MAX}; lon "
            f"{LONGITUDE_MIN}-{LONGITUDE_MAX} or {PACIFIC_TERRITORY_LONGITUDE_MIN}-"
            f"{PACIFIC_TERRITORY_LONGITUDE_MAX})",
        )

    def describe(row: pd.Series) -> str:
        return f"{row['hud_id']} ({row['latitude']}, {row['longitude']})"

    count = int(mask.sum())
    detail = (
        f"{count:,} row(s) with a present-but-implausible coordinate (excluding rows "
        "already flagged missing_coordinates or location_approximate): "
        + _describe_rows(df, mask, describe)
    )
    return CheckResult("coordinate_bounds", False, detail)


def check_unassigned_rate(df: pd.DataFrame, baseline: Baseline) -> CheckResult:
    count = int(df["unassigned"].sum())
    rate = count / len(df) if len(df) else 0.0
    passed = rate <= baseline.unassigned_rate_ceiling
    seeded_note = " [seeded ceiling]" if baseline.is_seeded else ""
    detail = (
        f"{count:,}/{len(df):,} rows ({rate:.2%}) unassigned vs ceiling "
        f"{baseline.unassigned_rate_ceiling:.2%}{seeded_note} "
        f"(prior-release baseline: {baseline.unassigned_count:,} unassigned)"
    )
    return CheckResult("unassigned_rate", passed, detail)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


class SanityGateFailure(Exception):
    """Raised when one or more checks fail."""

    def __init__(self, failed_checks: list[CheckResult]):
        self.failed_checks = failed_checks
        lines = "\n".join(f"  - [{c.name}] {c.detail}" for c in failed_checks)
        message = (
            "Sanity gate FAILED -- refusing to publish (this is a hard, "
            "deploy-blocking gate, not a warning). Failing check(s):\n" + lines
        )
        super().__init__(message)


def run_gate(
    df: pd.DataFrame,
    baseline_path: Path = DEFAULT_BASELINE_PATH,
    seed_baseline: Baseline | None = None,
) -> list[CheckResult]:
    """Run every check; raise SanityGateFailure if any failed, otherwise update the baseline file and return the (all-passing) CheckResults."""
    validate_columns(df)
    baseline = load_baseline(baseline_path, seed_baseline or DEFAULT_SEED_BASELINE)
    row_count = len(df)

    results = [
        check_row_count(row_count, baseline),
        check_negative_unit_counts(df),
        check_inverted_unit_rate(df, baseline),
        check_coordinate_bounds(df),
        check_unassigned_rate(df, baseline),
    ]

    failed = [r for r in results if not r.passed]
    if failed:
        raise SanityGateFailure(failed)

    save_baseline(
        baseline_path,
        row_count=row_count,
        unassigned_count=int(df["unassigned"].sum()),
        unassigned_rate_ceiling=baseline.unassigned_rate_ceiling,
        inverted_unit_count=int(_inverted_unit_mask(df).sum()),
        inverted_unit_rate_ceiling=baseline.inverted_unit_rate_ceiling,
    )
    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run validation checks on the spatially joined "
            "output. Exits non-zero and names the failing check(s) if "
            "the data falls outside plausible bounds; on success, updates the "
            "baseline file for next time."
        )
    )
    parser.add_argument(
        "input", type=Path, help="Path to spatial_join.py's output (a Parquet file)"
    )
    parser.add_argument(
        "--baseline",
        type=Path,
        default=DEFAULT_BASELINE_PATH,
        help=f"Path to the baseline JSON file this gate reads and updates (default: {DEFAULT_BASELINE_PATH})",
    )
    args = parser.parse_args()

    df = pd.read_parquet(args.input)

    try:
        results = run_gate(df, baseline_path=args.baseline)
    except SanityGateFailure as exc:
        print(str(exc))
        raise SystemExit(1)

    print(f"Sanity gate PASSED for {len(df):,} rows -- safe to publish.")
    for r in results:
        print(f"  [{r.name}] OK -- {r.detail}")
    print(f"Baseline updated at {args.baseline}")


if __name__ == "__main__":
    main()
