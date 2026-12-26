"""Reviewed assignments must be reproducible and stop on source changes."""
import pandas as pd
import pytest

from location_reviews import REGISTRY, apply_reviews


def source():
    frame = pd.read_csv(REGISTRY, dtype=str, keep_default_na=False)
    frame["state"] = frame.prior_state
    return frame


def test_review_scope_and_precision():
    raw = source()
    reviewed = apply_reviews(raw).set_index("hud_id")
    assert reviewed.location_review.map(lambda row: row["locationStatus"]).value_counts().to_dict() == {
        "boundary": 3, "site": 4, "shared site": 4, "county only": 1, "national only": 1,
    }
    assert reviewed.national_only.sum() == 1
    assert reviewed.display_latitude.isna().sum() == 2
    assert reviewed.location_approximate.sum() == 8
    assert pd.isna(reviewed.loc["AKA20185005", "state"])
    sd = reviewed.loc["SDA20222001"]
    assert (sd.county_geoid, sd.congressional_district) == ("46121", "SD-AL")
    assert pd.isna(sd.tract) and pd.isna(sd.display_longitude)
    dc = reviewed[reviewed.state == "DC"]
    assert len(dc) == 3
    assert (dc.display_latitude == dc.latitude.astype(float)).all()
    assert (dc.display_longitude == dc.longitude.astype(float)).all()
    assert reviewed.loc["MDA20190007", "location_review"]["hudCity"] == "VIENNA"
    assert reviewed.loc["MDA20190007", "location_review"]["city"] == "ROCKVILLE"
    assert raw.equals(source())


def test_change_requires_review():
    raw = source()
    with pytest.raises(ValueError, match="missing or duplicate"):
        apply_reviews(raw.iloc[1:])
    with pytest.raises(ValueError, match="missing or duplicate"):
        apply_reviews(pd.concat([raw, raw.iloc[:1]], ignore_index=True))
    raw.loc[0, "longitude"] = "0"
    with pytest.raises(ValueError, match="HUD changed longitude"):
        apply_reviews(raw)
