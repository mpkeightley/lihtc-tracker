"""Tests for pipeline/sanity_gate.py.

Uses small, hand-built synthetic DataFrames throughout -- never the real,
55,345-row current HUD release -- so this suite stays fast (real-data
verification is done separately, by hand, and reported alongside these
results, same discipline as test_clean.py and test_spatial_join.py).

A note on baseline scale: sanity_gate.py's real, production seed baseline
(DEFAULT_SEED_BASELINE) is calibrated to the actual current HUD release
(55,345 rows). A 5- or 10-row synthetic test DataFrame obviously can't be
compared against a 55,345-row baseline's ratio-based row-count range -- so
every test below builds its OWN small Baseline (via the `seed_baseline`
parameter run_gate()/load_baseline() accept for exactly this reason) sized
to match its own synthetic data. This tests the same *mechanism* production
code uses -- it just points that mechanism at numbers that make sense for a
five-row fixture instead of a fifty-thousand-row one.
"""

from pathlib import Path

import pandas as pd
import pytest

import sanity_gate as sg


def _make_df(rows: list[dict]) -> pd.DataFrame:
    """Build a minimal stand-in for spatial_join.py's output: just the
    columns sanity_gate.py's GATE_REQUIRED_COLUMNS actually reads."""
    return pd.DataFrame(rows)


def _good_row(hud_id: str, **overrides) -> dict:
    """One plausible, fully-clean row -- every test starts from copies of
    this and overrides only the field(s) it cares about, so a test reads as
    "here's what's different about this row" rather than restating every
    column every time."""
    row = {
        "hud_id": hud_id,
        "n_units": 50,
        "li_units": 50,
        "n_unitsr": 50,
        "li_unitr": 50,
        "latitude": 39.0,
        "longitude": -98.0,
        "missing_coordinates": False,
        "location_approximate": False,
        "unassigned": False,
    }
    row.update(overrides)
    return row


# --- Happy path ---------------------------------------------------------------


def test_all_checks_pass_and_baseline_is_updated_with_this_runs_numbers(tmp_path):
    df = _make_df([_good_row(f"AAA{i:04d}") for i in range(10)])
    baseline_path = tmp_path / "release_baseline.json"
    seed = sg.Baseline(
        row_count=10,
        unassigned_count=0,
        unassigned_rate_ceiling=0.07,
        inverted_unit_count=0,
        inverted_unit_rate_ceiling=0.02,
        is_seeded=True,
    )

    results = sg.run_gate(df, baseline_path=baseline_path, seed_baseline=seed)

    assert all(r.passed for r in results)
    assert {r.name for r in results} == {
        "row_count",
        "negative_unit_counts",
        "inverted_unit_rate",
        "coordinate_bounds",
        "unassigned_rate",
    }

    assert baseline_path.exists()
    saved = sg.load_baseline(baseline_path)
    assert saved.is_seeded is False
    assert saved.row_count == 10
    assert saved.unassigned_count == 0
    assert saved.unassigned_rate_ceiling == 0.07
    assert saved.inverted_unit_rate_ceiling == 0.02


# --- Happy path: first-ever run, no baseline file yet ------------------------


@pytest.mark.parametrize("missing_baseline_setup", ["no_file", "empty_file", "corrupt_file"])
def test_first_ever_run_falls_back_to_seeded_baseline_instead_of_crashing(
    tmp_path, missing_baseline_setup
):
    baseline_path = tmp_path / "release_baseline.json"
    if missing_baseline_setup == "empty_file":
        baseline_path.write_text("")
    elif missing_baseline_setup == "corrupt_file":
        baseline_path.write_text("{not valid json")
    # "no_file": leave baseline_path un-created entirely.

    # A small dataset deliberately sized well outside what a real 55,345-row
    # production seed baseline would ever accept -- proving the *injected*
    # small seed_baseline (not the production DEFAULT_SEED_BASELINE) is what
    # actually got used.
    df = _make_df([_good_row(f"AAA{i:04d}") for i in range(8)])
    seed = sg.Baseline(
        row_count=8,
        unassigned_count=0,
        unassigned_rate_ceiling=0.5,
        inverted_unit_count=0,
        inverted_unit_rate_ceiling=0.5,
        is_seeded=True,
    )

    results = sg.run_gate(df, baseline_path=baseline_path, seed_baseline=seed)
    assert all(r.passed for r in results)

    row_count_result = next(r for r in results if r.name == "row_count")
    assert "seeded baseline" in row_count_result.detail


def test_default_seed_baseline_matches_the_real_current_hud_release():
    assert sg.DEFAULT_SEED_BASELINE.row_count == 55_345
    assert sg.DEFAULT_SEED_BASELINE.unassigned_count == 2_277
    assert sg.DEFAULT_SEED_BASELINE.is_seeded is True


# --- Error path: negative or inverted unit counts ----------------------------


@pytest.mark.parametrize("field", ["n_units", "li_units", "n_unitsr", "li_unitr"])
def test_negative_unit_count_fails_the_gate_and_names_the_row(tmp_path, field):
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(_good_row("BADROW001", **{field: -5}))
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    failed_names = {c.name for c in excinfo.value.failed_checks}
    assert "negative_unit_counts" in failed_names
    assert "BADROW001" in str(excinfo.value)


def test_inverted_unit_count_spike_fails_the_gate(tmp_path):
    """A single li_units > n_units row in a 10-row synthetic dataset is a
    10% rate -- far above the 2% production ceiling (and above the loose
    50% ceiling used elsewhere in this file), so this exercises the ceiling
    with a tight, deliberately-low seed rather than relying on the
    production default."""
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(_good_row("INVERTED01", n_units=10, li_units=60))
    df = _make_df(rows)
    seed = sg.Baseline(
        row_count=10,
        unassigned_count=0,
        unassigned_rate_ceiling=0.5,
        inverted_unit_count=0,
        inverted_unit_rate_ceiling=0.02,  # matches the real production ceiling
        is_seeded=True,
    )

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    failed_names = {c.name for c in excinfo.value.failed_checks}
    assert "inverted_unit_rate" in failed_names
    assert "INVERTED01" in str(excinfo.value)


def test_inverted_unit_count_within_ceiling_is_tolerated_as_a_known_quirk(tmp_path):
    rows = [_good_row(f"AAA{i:04d}") for i in range(99)]
    rows.append(_good_row("KNOWNQUIRK01", n_units=10, li_units=11))  # 1/100 = 1%
    df = _make_df(rows)
    seed = sg.Baseline(
        row_count=100,
        unassigned_count=0,
        unassigned_rate_ceiling=0.5,
        inverted_unit_count=1,
        inverted_unit_rate_ceiling=0.02,  # 1% is under this 2% ceiling
        is_seeded=True,
    )

    results = sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)
    assert all(r.passed for r in results)


# --- Error path: coordinate bounds -------------------------------------------


def test_coordinate_wildly_outside_bounds_fails_the_gate(tmp_path):
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(_good_row("OFFPLANET1", latitude=0.0, longitude=170.0))
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    failed_names = {c.name for c in excinfo.value.failed_checks}
    assert "coordinate_bounds" in failed_names
    assert "OFFPLANET1" in str(excinfo.value)


def test_missing_coordinates_row_is_not_flagged_by_the_bounds_check(tmp_path):
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(
        _good_row(
            "NOCOORDS01",
            latitude=float("nan"),
            longitude=float("nan"),
            missing_coordinates=True,
        )
    )
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    results = sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)
    coord_result = next(r for r in results if r.name == "coordinate_bounds")
    assert coord_result.passed is True


def test_location_approximate_row_is_not_flagged_by_the_bounds_check(tmp_path):
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(
        _good_row(
            "ASA20140015",
            latitude=0.0,
            longitude=170.22,
            location_approximate=True,
        )
    )
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    results = sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)
    coord_result = next(r for r in results if r.name == "coordinate_bounds")
    assert coord_result.passed is True


def test_implausible_coordinate_without_location_approximate_still_fails(tmp_path):
    """The flip side of the test above: a genuinely NEW, undisclosed
    implausible coordinate (location_approximate still False, e.g. because
    it had no usable proj_st to fall back to) must still fail loudly --
    this fallback must never become a silent escape hatch for a real, new
    anomaly this check exists to catch."""
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(
        _good_row(
            "NEWBADROW1",
            latitude=0.0,
            longitude=170.22,
            location_approximate=False,
        )
    )
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    failed_names = {c.name for c in excinfo.value.failed_checks}
    assert "coordinate_bounds" in failed_names
    assert "NEWBADROW1" in str(excinfo.value)


@pytest.mark.parametrize(
    "latitude,longitude",
    [
        (13.5, -144.85),  # real Guam-shaped coordinate: lat < 17, negative lon
        (15.18, 145.75),  # real Northern-Mariana-Islands-shaped coordinate: positive lon
        (17.8, -64.8),  # real US-Virgin-Islands-shaped coordinate: lon east of -65
    ],
)
def test_real_territory_shaped_coordinates_are_not_false_flagged(tmp_path, latitude, longitude):
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(_good_row("TERRITORY1", latitude=latitude, longitude=longitude))
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    results = sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)
    coord_result = next(r for r in results if r.name == "coordinate_bounds")
    assert coord_result.passed is True


# --- Error path: row count and unassigned-rate spikes ------------------------


def test_row_count_far_below_baseline_fails_the_gate(tmp_path):
    df = _make_df([_good_row(f"AAA{i:04d}") for i in range(3)])  # 3, vs a baseline of 100
    seed = sg.Baseline(100, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    assert "row_count" in {c.name for c in excinfo.value.failed_checks}


def test_row_count_far_above_baseline_fails_the_gate(tmp_path):
    df = _make_df([_good_row(f"AAA{i:04d}") for i in range(1000)])  # 1000, vs a baseline of 100
    seed = sg.Baseline(100, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    assert "row_count" in {c.name for c in excinfo.value.failed_checks}


def test_unassigned_spike_far_above_ceiling_fails_the_gate(tmp_path):
    rows = [_good_row(f"AAA{i:04d}") for i in range(5)]
    rows += [_good_row(f"BBB{i:04d}", unassigned=True) for i in range(5)]  # 50% unassigned
    df = _make_df(rows)
    seed = sg.Baseline(
        row_count=10,
        unassigned_count=0,
        unassigned_rate_ceiling=0.07,  # matches the real production ceiling
        inverted_unit_count=0,
        inverted_unit_rate_ceiling=0.5,
        is_seeded=True,
    )

    with pytest.raises(sg.SanityGateFailure) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json", seed_baseline=seed)

    assert "unassigned_rate" in {c.name for c in excinfo.value.failed_checks}


def test_failing_gate_does_not_write_or_modify_the_baseline_file(tmp_path):
    baseline_path = tmp_path / "b.json"
    rows = [_good_row(f"AAA{i:04d}") for i in range(9)]
    rows.append(_good_row("BADROW001", n_units=-1))
    df = _make_df(rows)
    seed = sg.Baseline(10, 0, 0.5, 0, 0.5, is_seeded=True)

    with pytest.raises(sg.SanityGateFailure):
        sg.run_gate(df, baseline_path=baseline_path, seed_baseline=seed)

    assert not baseline_path.exists()


# --- Error path: missing/renamed required column -----------------------------


def test_missing_required_column_fails_loudly_and_names_it(tmp_path):
    df = pd.DataFrame({"hud_id": ["AAA0001"], "n_units": [10]})  # missing li_units, lat, etc.

    with pytest.raises(sg.MissingRequiredGateColumnsError) as excinfo:
        sg.run_gate(df, baseline_path=tmp_path / "b.json")

    assert "li_units" in str(excinfo.value)
    assert "latitude" in str(excinfo.value)
