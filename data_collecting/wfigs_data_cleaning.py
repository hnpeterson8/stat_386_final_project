from pathlib import Path
import json
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

INCIDENTS_RAW = RAW_DIR / "regional_fire_incidents_raw.csv"
PERIMETERS_RAW = RAW_DIR / "regional_fire_perimeters_raw.geojson"

INCIDENTS_CLEAN = CLEAN_DIR / "regional_fire_incidents_clean.csv"
PERIMETERS_CLEAN = CLEAN_DIR / "regional_fire_perimeters_clean.geojson"

CUTOFF_DATE = pd.Timestamp("2020-01-01", tz="UTC")

def parse_arcgis_dates(values):
    """Convert ArcGIS millisecond timestamps, or date strings, to UTC datetimes."""
    numeric_values = pd.to_numeric(values, errors="coerce")
    dates = pd.to_datetime(
        numeric_values,
        unit="ms",
        utc=True,
        errors="coerce",
    )

    # Also handle any values that were stored as date strings.
    string_values = values.where(numeric_values.isna())
    string_dates = pd.to_datetime(string_values, utc=True, errors="coerce")

    return dates.fillna(string_dates)

def normalize_id(value):
    """Normalize IDs so braces and letter case don't prevent a match."""
    if pd.isna(value):
        return pd.NA

    return str(value).strip().strip("{}").lower()

# Clean Incident

incidents = pd.read_csv(INCIDENTS_RAW)

# Remove duplicate records while retaining rows with missing FORID values.
if "OBJECTID" in incidents.columns:
    incidents = incidents.drop_duplicates(subset="OBJECTID")

incidents["FireDiscoveryDateTime"] = parse_arcgis_dates(
    incidents["FireDiscoveryDateTime"]
)

# Keep only incidents with a known discovery date on or after 2020-01-01.
incidents = incidents[
    incidents["FireDiscoveryDateTime"].ge(CUTOFF_DATE)
].copy()

incidents = incidents[
    incidents["IncidentTypeCategory"] == "WF"
].copy()

incidents["FinalAcres"] = pd.to_numeric(
    incidents["FinalAcres"],
    errors="coerce",
)

incidents["_join_id"] = incidents["FORID"].map(normalize_id)



# Clean perimeter
with PERIMETERS_RAW.open(encoding="utf-8") as file:
    perimeter_collection = json.load(file)

perimeter_features = perimeter_collection.get("features", [])
perimeter_rows = [
    feature.get("properties", {})
    for feature in perimeter_features
]

perimeters = pd.DataFrame(perimeter_rows)

if "poly_FORID" not in perimeters.columns:
    raise ValueError(
        "The raw perimeter file has no poly_FORID field. "
        "Add 'poly_FORID' to the perimeter_fields in the collection script "
        "and recollect the perimeter data."
    )

# Remove duplicate perimeter records.
if "OBJECTID" in perimeters.columns:
    perimeters = perimeters.drop_duplicates(subset="OBJECTID")

perimeters["attr_FireDiscoveryDateTime"] = parse_arcgis_dates(
    perimeters["attr_FireDiscoveryDateTime"]
)

# Keep perimeter records for fires discovered on or after 2020-01-01.
perimeters = perimeters[
    perimeters["attr_FireDiscoveryDateTime"].ge(CUTOFF_DATE)
].copy()

if "poly_Acres_AutoCalc" in perimeters.columns:
    perimeters["poly_Acres_AutoCalc"] = pd.to_numeric(
        perimeters["poly_Acres_AutoCalc"],
        errors="coerce",
    )

perimeters["_join_id"] = perimeters["poly_FORID"].map(normalize_id)


# Summarize perimeters by FORID so multiple perimeter features don't
# multiply incident rows in the CSV.
matched_perimeters = perimeters.dropna(subset=["_join_id"])

perimeter_summary = matched_perimeters.groupby("_join_id").agg(
    perimeter_feature_count=("OBJECTID", "count"),
    largest_perimeter_acres=("poly_Acres_AutoCalc", "max"),
)

incidents = incidents.merge(
    perimeter_summary,
    how="left",
    left_on="_join_id",
    right_index=True,
)

incidents["perimeter_feature_count"] = (
    incidents["perimeter_feature_count"]
    .fillna(0)
    .astype(int)
)

incidents["matched_to_perimeter"] = incidents["perimeter_feature_count"] > 0

# Keep the incident ID even when no perimeter matches.
incidents = incidents.drop(columns="_join_id")
incidents.to_csv(INCIDENTS_CLEAN, index=False)



# Join and Save cleaned data
clean_features = []

for feature in perimeter_features:
    properties = feature.get("properties", {})
    discovery_date = parse_arcgis_dates(
        pd.Series([properties.get("attr_FireDiscoveryDateTime")])
    ).iloc[0]

    if pd.notna(discovery_date) and discovery_date >= CUTOFF_DATE:
        clean_features.append(feature)

clean_collection = {
    "type": "FeatureCollection",
    "features": clean_features,
}

with PERIMETERS_CLEAN.open("w", encoding="utf-8") as file:
    json.dump(clean_collection, file)

print(f"Saved cleaned incidents: {INCIDENTS_CLEAN}")
print(f"Incident rows: {len(incidents)}")
print(f"Matched to a perimeter: {incidents['matched_to_perimeter'].sum()}")
print(f"Saved cleaned perimeter GeoJSON: {PERIMETERS_CLEAN}")
print(f"Perimeter features: {len(clean_features)}")