"""Reviewed assignments applied after the spatial join. Never change HUD source fields."""
from pathlib import Path

import pandas as pd

REGISTRY = Path(__file__).with_name("location_reviews.csv")
SOURCE_FIELDS = ("project", "proj_st", "proj_add", "proj_cty", "proj_zip", "latitude", "longitude")


def apply_reviews(df, path=REGISTRY):
    reviews = pd.read_csv(path, dtype=str, keep_default_na=False).set_index("hud_id")
    if not reviews.index.is_unique or not df.index.is_unique:
        raise ValueError("Duplicate review or data index")
    result = df.copy()
    result["national_only"] = False
    result["location_review"] = pd.Series(index=result.index, dtype=object)
    for key, review in reviews.iterrows():
        matches = df.index[df.hud_id == key]
        if len(matches) != 1:
            raise ValueError(f"Recheck missing or duplicate reviewed project {key}")
        i = matches[0]
        row = df.loc[i]
        for col in SOURCE_FIELDS:
            value = "" if pd.isna(row[col]) else str(row[col])
            if value != review[col]:
                raise ValueError(f"Recheck {key} before export. HUD changed {col}")
        if row.state not in (review.prior_state, review.proj_st):
            raise ValueError(f"Recheck spatial assignment for {key}")
        national = review.status == "national only"
        no_pin = national or review.status == "county only"
        county, cd, tract = review.county_geoid, review.district_geoid, review.tract_geoid
        if (review.status not in ("boundary", "site", "shared site", "county only", "national only")
                or bool(county) != (not national) or bool(cd) != bool(county)
                or bool(tract) != (not no_pin) or bool(review.lat) != bool(tract)
                or bool(review.lon) != bool(tract) or cd[:2] != county[:2]
                or (tract and not tract.startswith(county))):
            raise ValueError(f"Inconsistent assignment for {key}")

        district = tract_label = None
        if cd:
            suffix = "AL" if cd[2:] in ("00", "98") else cd[2:]
            district = f"{review.proj_st}-{suffix}"
        if tract:
            number = str(int(tract[5:9])) + ("" if tract.endswith("00") else "." + tract[-2:])
            tract_label = f"Census Tract {number}, {review.county}, {review.proj_st}"

        fields = dict(
            state=None if national else review.proj_st,
            county=review.county or None, county_geoid=county or None,
            congressional_district=district, congressional_district_geoid=cd or None,
            tract=tract_label, tract_geoid=tract or None,
            display_latitude=None if no_pin else float(review.lat),
            display_longitude=None if no_pin else float(review.lon),
            national_only=national, unassigned=national, near_miss=False,
            state_unassigned=national, county_unassigned=not county,
            cd_unassigned=not cd, tract_unassigned=not tract,
            location_approximate=review.status in ("site", "shared site"),
            location_review=dict(
                locationStatus=review.status, locationReason=review.reason,
                locationSource=review.source, locationReviewed=review.reviewed,
                hudLat=float(row.latitude), hudLon=float(row.longitude),
                hudState=row.proj_st, hudAddress=row.proj_add, hudCity=row.proj_cty,
                hudZip=review.proj_zip, address=review.address or None, city=review.city or None,
            ),
        )
        for layer in ("state", "county", "cd", "tract"):
            fields[layer + "_near_miss"] = False
        for field, value in fields.items():
            result.at[i, field] = value
    return result
