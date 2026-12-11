"""Clean WFIGS fire incidents and add fields useful for data merges."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import pandas as pd

STATE_CODES = {
    "Arizona": "US-AZ",
    "California": "US-CA",
    "Colorado": "US-CO",
    "Idaho": "US-ID",
    "New Mexico": "US-NM",
    "Nevada": "US-NV",
    "Utah": "US-UT",
    "Wyoming": "US-WY",
}

DEFAULT_CUTOFF_DATE = "2020-01-01"
PERIMETER_ONLY_COLUMNS = [
    "perimeter_feature_count",
    "largest_perimeter_acres",
    "matched_to_perimeter",
]


def _project_root(project_root: str | Path | None = None) -> Path:
    """Return the project root, defaulting to the directory containing this file."""
    return Path(project_root).expanduser().resolve() if project_root else Path(__file__).resolve().parent.parent


def parse_arcgis_dates(values: pd.Series) -> pd.Series:
    """Parse ArcGIS millisecond timestamps and ISO date strings as UTC."""
    values = pd.Series(values, index=values.index)
    numeric_values = pd.to_numeric(values, errors="coerce")
    numeric_dates = pd.to_datetime(
        numeric_values,
        unit="ms",
        utc=True,
        errors="coerce",
    )

    string_values = values.where(numeric_values.isna())
    string_dates = pd.to_datetime(string_values, utc=True, errors="coerce")
    return numeric_dates.fillna(string_dates)


def normalize_county_fips(value: object) -> object:
    """Return a five-character county FIPS code, preserving leading zeros."""
    if pd.isna(value):
        return pd.NA

    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    digits = re.sub(r"\D", "", text)
    if not digits or len(digits) > 5:
        return pd.NA
    return digits.zfill(5)


def _state_codes(states: Iterable[str] | str | None) -> list[str] | None:
    """Convert state names/codes to WFIGS state codes for optional filtering."""
    if states is None:
        return None
    if isinstance(states, str):
        states = [states]
    by_name = {name.casefold(): code for name, code in STATE_CODES.items()}
    by_code = {code.casefold(): code for code in STATE_CODES.values()}
    by_code.update({code[-2:].casefold(): code for code in STATE_CODES.values()})
    codes = []
    for state in states:
        key = str(state).strip().casefold()
        code = by_name.get(key, by_code.get(key))
        if code is None:
            raise ValueError(f"Unknown state {state!r}. Use one of: {', '.join(STATE_CODES)}.")
        if code not in codes:
            codes.append(code)
    if not codes:
        raise ValueError("states cannot be an empty collection; use None for no state filter.")
    return codes


def clean_wfigs_incidents(
    input_path: str | Path | None = None,
    output_path: str | Path | None = None,
    *,
    project_root: str | Path | None = None,
    cutoff_date: str | pd.Timestamp = DEFAULT_CUTOFF_DATE,
    states: Iterable[str] | str | None = None,
    categories: Iterable[str] | str | None = ("WF",),
    verbose: bool = True,
) -> pd.DataFrame:
    """Clean incident rows and overwrite the cleaned incident CSV.

    The defaults keep wildfires discovered on or after 2020-01-01, matching
    the previous cleaning workflow. Pass ``categories=None`` to keep all
    incident categories, or ``states`` to limit the output to selected states.
    Adds ``county_fips``, ``state_fips``, and ``fire_date`` for easier joins.
    ``fire_date`` is the UTC calendar date of ``FireDiscoveryDateTime``.
    """
    root = _project_root(project_root)
    source = (
        Path(input_path).expanduser().resolve()
        if input_path is not None
        else root / "data" / "raw" / "regional_fire_incidents_raw.csv"
    )
    destination = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else root / "data" / "clean" / "regional_fire_incidents_clean.csv"
    )
    if not source.exists():
        raise FileNotFoundError(
            f"Raw incident file not found: {source}. Run data_pulling.pull_incidents() first."
        )

    incidents = pd.read_csv(
        source,
        dtype={"FORID": "string", "POOFips": "string", "POOState": "string"},
    )
    required_columns = {
        "FireDiscoveryDateTime",
        "IncidentTypeCategory",
        "POOFips",
    }
    missing_columns = sorted(required_columns.difference(incidents.columns))
    if missing_columns:
        raise ValueError(f"Raw incident file is missing required columns: {missing_columns}")

    if "OBJECTID" in incidents.columns:
        incidents = incidents.drop_duplicates(subset="OBJECTID", keep="first")

    incidents["FireDiscoveryDateTime"] = parse_arcgis_dates(
        incidents["FireDiscoveryDateTime"]
    )
    cutoff = pd.Timestamp(cutoff_date)
    if cutoff.tzinfo is None:
        cutoff = cutoff.tz_localize("UTC")
    else:
        cutoff = cutoff.tz_convert("UTC")

    incidents = incidents.loc[
        incidents["FireDiscoveryDateTime"].notna()
        & incidents["FireDiscoveryDateTime"].ge(cutoff)
    ].copy()

    if categories is not None:
        if isinstance(categories, str):
            categories = [categories]
        allowed_categories = {str(category).strip().upper() for category in categories}
        category_values = incidents["IncidentTypeCategory"].astype("string").str.strip().str.upper()
        incidents = incidents.loc[category_values.isin(allowed_categories)].copy()

    if "FinalAcres" in incidents.columns:
        incidents["FinalAcres"] = pd.to_numeric(incidents["FinalAcres"], errors="coerce")

    incidents["county_fips"] = incidents["POOFips"].map(normalize_county_fips).astype("string")
    incidents["state_fips"] = incidents["county_fips"].str[:2].astype("string")
    incidents["fire_date"] = (
        incidents["FireDiscoveryDateTime"].dt.strftime("%Y-%m-%d").astype("string")
    )

    selected_states = _state_codes(states)
    if selected_states is not None:
        incidents = incidents.loc[incidents["POOState"].isin(selected_states)].copy()

    # These columns came from the old perimeter join. Remove them rather than
    # leaving misleading empty values in an incidents-only output.
    incidents = incidents.drop(
        columns=[column for column in PERIMETER_ONLY_COLUMNS if column in incidents.columns]
    )
    incidents = incidents.drop(columns=["_join_id"], errors="ignore")

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = destination.with_name(destination.name + ".tmp")
    incidents.to_csv(temporary_path, index=False)
    temporary_path.replace(destination)

    if verbose:
        print(f"Saved cleaned incidents to {destination}")
        print(f"Incident rows: {len(incidents):,}")
        if "POOState" in incidents.columns:
            print("Rows by state:")
            print(incidents["POOState"].value_counts(dropna=False).sort_index().to_string())
    return incidents

if __name__ == "__main__":
    clean_wfigs_incidents()

    