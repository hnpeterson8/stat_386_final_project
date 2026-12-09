from pathlib import Path
import numpy as np
import pandas as pd


def clean_aqs_daily(raw_aqs):
    """filter raw EPA AQS data to standard daily regulatory durations, build FIPS/station IDs,
    and aggregate duplicate POC sensors to 1 row per station-date-pollutant."""
    keep_cols = [
        "date_local",
        "state_code",
        "county_code",
        "county",
        "cbsa_code",
        "cbsa",
        "city",
        "site_number",
        "local_site_name",
        "latitude",
        "longitude",
        "poc",
        "parameter_code",
        "parameter",
        "sample_duration",
        "units_of_measure",
        "arithmetic_mean",
        "first_max_value",
        "first_max_hour",
        "aqi",
        "event_type",
    ]
    valid_durations = ["24 HOUR", "24-HR BLK AVG", "8-HR RUN AVG BEGIN HOUR"]

    df = raw_aqs[keep_cols].copy()
    df = df[df["sample_duration"].isin(valid_durations)].copy()

    df["date_local"] = pd.to_datetime(
        df["date_local"], errors="coerce"
    ).dt.normalize()
    df["fips"] = (
        df["state_code"].astype(str).str.zfill(2)
        + df["county_code"].astype(str).str.zfill(3)
    )
    df["station_id"] = (
        df["fips"] + "-" + df["site_number"].astype(str).str.zfill(4)
    )

    daily_station = df.groupby(
        [
            "date_local",
            "fips",
            "county",
            "cbsa",
            "city",
            "station_id",
            "local_site_name",
            "latitude",
            "longitude",
            "parameter_code",
            "parameter",
            "units_of_measure",
        ],
        as_index=False,
        dropna=False,
    ).agg(
        arithmetic_mean=("arithmetic_mean", "mean"),
        first_max_value=("first_max_value", "max"),
        aqi=("aqi", "max"),
        event_type=("event_type", "first"),
    )

    return daily_station


def pivot_aqs_wide(daily_aqs):
    """pivot daily AQS pollutant rows into wide format (1 row = 1 station-day)
    and preserve EPA exceptional event flags."""
    
    df = daily_aqs.copy()
    param_map = {
        "PM2.5 - Local Conditions": "pm25",
        "Acceptable PM2.5 AQI & Speciation Mass": "pm25",
        "PM10 Total 0-10um STP": "pm10",
        "Ozone": "ozone",
    }
    df["pollutant"] = df["parameter"].map(param_map)

    # Collapse EPA exceptional event flags per station-day before pivoting
    epa_events = df.groupby(["date_local", "station_id"], as_index=False).agg(
        event_type=("event_type", "first"),
        epa_event_flag=(
            "event_type",
            lambda s: s.notna().any() and (s != "No Events").any(),
        ),
    )

    wide = (
        df.groupby(
            [
                "date_local",
                "station_id",
                "fips",
                "county",
                "local_site_name",
                "latitude",
                "longitude",
                "pollutant",
            ],
            as_index=False,
            dropna=False,
        )
        .agg(arithmetic_mean=("arithmetic_mean", "mean"), aqi=("aqi", "max"))
        .pivot(
            index=[
                "date_local",
                "station_id",
                "fips",
                "county",
                "local_site_name",
                "latitude",
                "longitude",
            ],
            columns="pollutant",
            values=["arithmetic_mean", "aqi"],
        )
        .reset_index()
    )

    wide.columns = [
        f"{col[0]}_{col[1]}" if col[1] else col[0] for col in wide.columns
    ]

    wide = pd.merge(
        wide, epa_events, on=["date_local", "station_id"], how="left"
    )
    wide["epa_event_flag"] = wide["epa_event_flag"].fillna(False)

    return wide


def clean_and_merge_air(air1_wide, raw_udaq):
    """standardize UDAQ station names, map station IDs from AQS, aggregate hourly readings
    to daily means, and outer-merge both air datasets into a single station-day table. """
    air2 = raw_udaq.copy()
    air2["date_local"] = pd.to_datetime(
        air2["datetime"], errors="coerce"
    ).dt.normalize()

    name_fixes = {
        "Copperview": "Copper View",
        "Rose Park": "ROSE PARK",
        "Brigham City": "Brigham City #3",
        "Bountiful #2": "Bountiful Viewmont",
    }
    air2["station_name_clean"] = air2["station_name"].replace(name_fixes)

    station_lookup = (
        air1_wide[["local_site_name", "county", "fips", "station_id"]]
        .drop_duplicates(subset=["local_site_name", "county"])
        .assign(
            name_key=lambda d: d["local_site_name"].str.strip().str.lower(),
            county_key=lambda d: d["county"].str.strip().str.lower(),
        )
    )

    air2 = (
        air2.assign(
            name_key=lambda d: d["station_name_clean"].str.strip().str.lower(),
            county_key=lambda d: d["county"].str.strip().str.lower(),
        )
        .merge(
            station_lookup[["name_key", "county_key", "station_id", "fips"]],
            on=["name_key", "county_key"],
            how="left",
        )
        .drop(columns=["name_key", "county_key"])
    )

    air2["station_id"] = air2["station_id"].fillna(air2["station_name_clean"])

    air2_daily = air2.groupby(
        ["date_local", "station_id", "station_name_clean", "county", "fips"],
        as_index=False,
        dropna=False,
    ).agg(pm25=("pm25", "mean"))

    combined = pd.merge(
        air1_wide,
        air2_daily,
        on=["date_local", "station_id"],
        how="outer",
        suffixes=("_air1", "_air2"),
    )

    # Coalesce overlapping columns
    combined["county"] = combined["county_air1"].combine_first(
        combined["county_air2"]
    )
    combined["fips"] = combined["fips_air1"].combine_first(
        combined["fips_air2"]
    )
    combined["pm25"] = combined["arithmetic_mean_pm25"].combine_first(
        combined["pm25"]
    )
    combined["epa_event_flag"] = combined["epa_event_flag"].fillna(False)

    combined = combined.drop(
        columns=[
            "arithmetic_mean_pm25",
            "county_air1",
            "county_air2",
            "fips_air1",
            "fips_air2",
        ],
        errors="ignore",
    )

    # Backfill station metadata across dates, remove test station 'ZZ', and add Salt Lake coords
    for col in ["latitude", "longitude", "local_site_name"]:
        combined[col] = combined.groupby("station_id")[col].transform("first")

    combined = combined[combined["station_id"] != "ZZ"].copy()

    extra_coords = {
        "Magna": (40.7091, -112.1016),
        "Air Monitoring Center": (40.7364, -111.8722),
    }
    for station, (lat, lon) in extra_coords.items():
        combined.loc[
            combined["station_id"] == station, ["latitude", "longitude"]
        ] = [lat, lon]

    return combined


def clean_fires(raw_fires):
    """standardize fire discovery dates (timezone-naive midnight) and numeric coordinates."""
    fires = raw_fires.copy()
    fires["discovery_date"] = (
        pd.to_datetime(fires["FireDiscoveryDateTime"], errors="coerce")
        .dt.tz_localize(None)
        .dt.normalize()
    )
    fires["latitude"] = pd.to_numeric(
        fires["InitialLatitude"], errors="coerce"
    )
    fires["longitude"] = pd.to_numeric(
        fires["InitialLongitude"], errors="coerce"
    )
    return fires


def haversine_km(lat1, lon1, lat2, lon2):
    """calculate great-circle distance in kilometers between lat/lon coordinates."""
    r = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)

    a = (
        np.sin(dphi / 2.0) ** 2
        + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2.0) ** 2
    )
    return 2 * r * np.arcsin(np.sqrt(a))


def add_fire_metrics(
    air_df, fires_df, fire_name_col="IncidentName", window_days=7, radius_km=100
):
    """attach nearest fire distance, fire name, and nearby fire count to each station-day."""
    air = air_df.sort_values("date_local").reset_index(drop=True).copy()
    fires_clean = fires_df.dropna(
        subset=["discovery_date", "latitude", "longitude"]
    ).copy()

    nearest_km = []
    nearest_name = []
    fires_nearby_count = []

    for current_date, group in air.groupby("date_local", sort=False):
        active = fires_clean[
            (fires_clean["discovery_date"] <= current_date)
            & (
                fires_clean["discovery_date"]
                >= current_date - pd.Timedelta(days=window_days)
            )
        ]

        if active.empty or group["latitude"].isna().all():
            nearest_km.extend([np.nan] * len(group))
            nearest_name.extend([None] * len(group))
            fires_nearby_count.extend([0] * len(group))
            continue

        s_lat = group["latitude"].to_numpy()[:, None]
        s_lon = group["longitude"].to_numpy()[:, None]
        f_lat = active["latitude"].to_numpy()[None, :]
        f_lon = active["longitude"].to_numpy()[None, :]

        dists = haversine_km(s_lat, s_lon, f_lat, f_lon)

        min_idx = np.argmin(dists, axis=1)
        nearest_km.extend(dists[np.arange(len(group)), min_idx])
        nearest_name.extend(active[fire_name_col].to_numpy()[min_idx])
        fires_nearby_count.extend((dists <= radius_km).sum(axis=1))

    air["nearest_fire_km"] = nearest_km
    air["nearest_fire_name"] = nearest_name
    air["fires_within_100km"] = fires_nearby_count
    air["nearby_fire_flag"] = air["fires_within_100km"] > 0

    return air


def build_final_dataset(raw_aqs, raw_udaq, raw_fires):
    """end-to-end pipeline: clean all 3 datasets, align to their overlapping date window,
    merge air monitors, and attach wildfire proximity metrics."""
    # clean and combine aqs and udaq
    daily_aqs = clean_aqs_daily(raw_aqs)
    air1_wide = pivot_aqs_wide(daily_aqs)
    air_combined = clean_and_merge_air(air1_wide, raw_udaq)
    # clean fires
    fires = clean_fires(raw_fires)

    # Filter to exact overlapping timeframe across air and fire datasets
    start_date = max(
        air_combined["date_local"].min(), fires["discovery_date"].min()
    )
    end_date = min(
        air_combined["date_local"].max(), fires["discovery_date"].max()
    )

    air_trimmed = air_combined[
        air_combined["date_local"].between(start_date, end_date)
    ].copy()
    fires_trimmed = fires[
        fires["discovery_date"].between(start_date, end_date)
    ].copy()

    # final dataset has the fire metrics added in
    final_df = add_fire_metrics(air_trimmed, fires_trimmed)

    # Integrity checks
    assert len(final_df) == len(air_trimmed), (
        "Row count changed during fire merge!"
    )
    assert not final_df.duplicated(subset=["date_local", "station_id"]).any(), (
        "Duplicate station-days found!"
    )

    return final_df


def main():
    Path("data/clean").mkdir(parents=True, exist_ok=True)

    raw_aqs = pd.read_csv("data/raw/utah_aqs_2020_2026.csv")
    raw_udaq = pd.read_csv("data/clean/udaq_pm25_clean.csv")
    raw_fires = pd.read_csv("data/clean/regional_fire_incidents_clean.csv")

    final_df = build_final_dataset(raw_aqs, raw_udaq, raw_fires)
    final_df.to_csv("data/clean/final_data.csv", index=False)
    print(f"Saved {len(final_df):,} clean station-day rows to data/clean/final_data.csv")


if __name__ == "__main__":
    main()