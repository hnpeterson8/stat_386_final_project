"""Download regional WFIGS fire-incident records as a CSV.

This module intentionally downloads incident attributes only. It does not
request or save fire-perimeter geometries.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd
import requests

INCIDENT_QUERY_URL = (
    "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
    "InFORM_FireOccurrence_Public/FeatureServer/0/query"
)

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

# Keep the states used by the earlier regional collection script. Pass a
# different list to pull_wfigs_incidents() to change the region for a project.
DEFAULT_STATES = tuple(STATE_CODES)

INCIDENT_FIELDS = (
    "OBJECTID",
    "FORID",
    "IncidentName",
    "IncidentTypeKind",
    "IncidentTypeCategory",
    "FireDiscoveryDateTime",
    "ContainmentDateTime",
    "FireOutDateTime",
    "FinalAcres",
    "InitialLatitude",
    "InitialLongitude",
    "POOFips",
    "POOState",
    "POOCounty",
)

DEFAULT_PAGE_SIZE = 1000
MAX_PAGE_SIZE = 2000


def _project_root(project_root: str | Path | None = None) -> Path:
    """Return the project root, defaulting to the directory containing this file."""
    return Path(project_root).expanduser().resolve() if project_root else Path(__file__).resolve().parent.parent


def _state_codes(states: Iterable[str] | str | None) -> list[str] | None:
    """Convert state names/codes to the POOState values used by WFIGS."""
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
            valid = ", ".join(STATE_CODES)
            raise ValueError(f"Unknown state {state!r}. Use a state name or one of: {valid}.")
        if code not in codes:
            codes.append(code)
    if not codes:
        raise ValueError("states cannot be an empty collection; use None for all states.")
    return codes


def _where_clause(states: list[str] | None) -> str:
    """Build a fixed, safely quoted ArcGIS SQL state filter."""
    if states is None:
        return "1=1"
    quoted_codes = ", ".join(f"'{code}'" for code in states)
    return f"POOState IN ({quoted_codes})"


def _request_page(
    session: requests.Session,
    *,
    states: list[str] | None,
    offset: int,
    page_size: int,
    timeout: int,
) -> dict:
    params = {
        "where": _where_clause(states),
        "outFields": ",".join(INCIDENT_FIELDS),
        "returnGeometry": "false",
        "orderByFields": "OBJECTID ASC",
        "resultOffset": offset,
        "resultRecordCount": page_size,
        "f": "json",
    }
    response = session.get(INCIDENT_QUERY_URL, params=params, timeout=timeout)
    response.raise_for_status()
    result = response.json()
    if "error" in result:
        raise RuntimeError(f"WFIGS query failed: {result['error']}")
    return result


def fetch_wfigs_incidents(
    states: Iterable[str] | str | None = DEFAULT_STATES,
    *,
    page_size: int = DEFAULT_PAGE_SIZE,
    timeout: int = 60,
    session: requests.Session | None = None,
    verbose: bool = True,
) -> pd.DataFrame:
    """Fetch incident attributes for selected states and return a DataFrame.

    ``states`` accepts state names (for example ``"Utah"``) or WFIGS codes
    (for example ``"US-UT"``). Use ``None`` to query all states. The API call
    uses server-side state filtering and paginates results without requesting
    any geometry.
    """
    if not 1 <= page_size <= MAX_PAGE_SIZE:
        raise ValueError(f"page_size must be between 1 and {MAX_PAGE_SIZE}.")

    selected_states = _state_codes(states)
    request_session = session or requests.Session()
    rows: list[dict] = []
    seen_ids: set[object] = set()
    offset = 0
    page_number = 0

    while True:
        result = _request_page(
            request_session,
            states=selected_states,
            offset=offset,
            page_size=page_size,
            timeout=timeout,
        )
        features = result.get("features", [])
        if not features:
            break

        page_number += 1
        for feature in features:
            attributes = feature.get("attributes", {})
            object_id = attributes.get("OBJECTID")
            if object_id is not None:
                if object_id in seen_ids:
                    continue
                seen_ids.add(object_id)
            rows.append(attributes)

        if verbose:
            print(f"Downloaded page {page_number}: {len(features)} records")

        offset += len(features)
        if len(features) < page_size and not result.get("exceededTransferLimit", False):
            break

    incidents = pd.DataFrame(rows, columns=INCIDENT_FIELDS)
    if verbose:
        state_label = ", ".join(selected_states) if selected_states else "all states"
        print(f"Downloaded {len(incidents):,} incidents for {state_label}.")
    return incidents


def pull_wfigs_incidents(
    states: Iterable[str] | str | None = DEFAULT_STATES,
    *,
    output_path: str | Path | None = None,
    project_root: str | Path | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
    timeout: int = 60,
    session: requests.Session | None = None,
    verbose: bool = True,
) -> pd.DataFrame:
    """Fetch incidents and overwrite the raw CSV after a successful download.

    By default, writes ``data/raw/regional_fire_incidents_raw.csv`` beneath
    ``project_root`` (or beside this module's project directory). The existing
    file is left untouched if the API request fails before the download ends.
    """
    incidents = fetch_wfigs_incidents(
        states=states,
        page_size=page_size,
        timeout=timeout,
        session=session,
        verbose=verbose,
    )

    destination = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else _project_root(project_root) / "data" / "raw" / "regional_fire_incidents_raw.csv"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = destination.with_name(destination.name + ".tmp")
    incidents.to_csv(temporary_path, index=False)
    temporary_path.replace(destination)

    if verbose:
        print(f"Saved raw incidents to {destination}")
    return incidents


if __name__ == "__main__":
    pull_wfigs_incidents()
