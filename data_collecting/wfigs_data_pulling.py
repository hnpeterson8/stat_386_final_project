from pathlib import Path
import json
import pandas as pd
import requests

# WFIGS ArcGIS REST services
INCIDENT_QUERY_URL = (
    "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
    "InFORM_FireOccurrence_Public/FeatureServer/0/query"
)

PERIMETER_QUERY_URL = (
    "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
    "WFIGS_Interagency_Perimeters/FeatureServer/0/query"
)

# State FIPS codes
STATE_FIPS = {
    "California": "06",
    "Arizona": "04",
    "Nevada": "32",
    "Wyoming": "56",
    "Idaho": "16",
    "Colorado": "08",
    "Utah": "49",
}

STATE_BOXES = {
    "California": (-124.5, 32.4, -114.1, 42.1),
    "Arizona": (-114.9, 31.2, -109.0, 37.1),
    "Nevada": (-120.1, 35.0, -114.0, 42.1),
    "Wyoming": (-111.1, 40.9, -104.0, 45.1),
    "Idaho": (-117.3, 41.9, -111.0, 49.1),
    "Colorado": (-109.1, 36.9, -102.0, 41.1),
    "Utah": (-114.1, 36.9, -109.0, 42.1),
}

# Create output files
incident_file = Path("data/raw/regional_fire_incidents_raw.csv")
perimeter_file = Path("data/raw/regional_fire_perimeters_raw.geojson")

page_size = 1000
session = requests.Session()

def has_state_fips(value):
    """Return true if county FIPS code is Utah or nearby state"""
    if value is None or pd.isna(value):
        return False

    fips = str(value).strip()

    if fips.endswith(".0"):
        fips = fips[:-2]

    fips = fips.zfill(5)
    return fips[:2] in STATE_FIPS.values()

def get_pages(query_url, bbox, out_fields, return_geo, output_format="json"):
    """Request matching features in batches"""
    xmin, ymin, xmax, ymax = bbox
    offset = 0

    while True:
        params = {
            "geometry": json.dumps({
            "xmin": xmin,
            "ymin": ymin,
            "xmax": xmax,
            "ymax": ymax,
        }),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": out_fields,
        "returnGeometry": str(return_geo).lower(),
        "outSR": 4326,
        "orderByFields": "OBJECTID ASC",
        "resultOffset": offset,
        "resultRecordCount": page_size,
        "f": output_format,
        }

        response = session.get(query_url, params=params, timeout=60)
        response.raise_for_status()
        result = response.json()

        if "error" in result:
            raise RuntimeError(result["error"])

        features = result.get("features", [])
        if not features:
            break

        yield features
        offset += len(features)

        if len(features) < page_size:
            break

incident_fields = ",".join([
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
])

Path(incident_file).unlink(missing_ok=True)
seen_incident_ids = set()

# for state_name, bbox in STATE_BOXES.items():
#     print(f"Requesting incident records near {state_name}...")

#     for page in get_pages(
#         query_url=INCIDENT_QUERY_URL,
#         bbox=bbox,
#         out_fields=incident_fields,
#         return_geo=False,
#     ):
#         rows = []

#         for feature in page:
#             attributes = feature.get("attributes", {})
#             object_id = attributes.get("OBJECTID")

#             # Bounding boxes overlap, so avoid writing the same record twice.
#             if object_id in seen_incident_ids:
#                 continue
#             seen_incident_ids.add(object_id)

#             if has_state_fips(attributes.get("POOFips")):
#                 rows.append(attributes)

#         if rows:
#             pd.DataFrame(rows).to_csv(
#                 incident_file,
#                 mode="a",
#                 header=not incident_file.exists(),
#                 index=False,
#             )

# print(f"Saved incident records to {incident_file}")

perimeter_fields = ",".join([
    "OBJECTID",
    "poly_IncidentName",
    "poly_IRWINID",
    "poly_FORID",
    "poly_Acres_AutoCalc",
    "poly_GISAcres",
    "attr_POOFips",
    "attr_POOState",
    "attr_FireDiscoveryDateTime",
    "attr_ContainmentDateTime",
    "attr_FinalAcres",
    "attr_IncidentName",
    "attr_IrwinID",
])

Path(perimeter_file).unlink(missing_ok=True)
seen_perimeter_ids = set()
first_feature = True

with open(perimeter_file, "w", encoding="utf-8") as output_file:
    output_file.write('{"type": "FeatureCollection", "features": [')

    for state_name, bbox in STATE_BOXES.items():
        print(f"Requesting perimeters near {state_name}...")

        for page in get_pages(
            query_url=PERIMETER_QUERY_URL,
            bbox=bbox,
            out_fields=perimeter_fields,
            return_geo=True,
            output_format="geojson",
        ):
            for feature in page:
                properties = feature.get("properties", {})
                object_id = properties.get("OBJECTID")

                # Bounding boxes overlap, so avoid writing duplicates.
                if object_id in seen_perimeter_ids:
                    continue
                seen_perimeter_ids.add(object_id)

                if not has_state_fips(properties.get("attr_POOFips")):
                    continue

                if not first_feature:
                    output_file.write(",")

                json.dump(feature, output_file)
                first_feature = False

    output_file.write("]}")

print(f"Saved perimeter records to {perimeter_file}")
