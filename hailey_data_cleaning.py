import pandas as pd

data = pd.read_csv("data/raw/utah_aqs_2020_2026.csv")

# what locations do we have?
data.groupby("cbsa").nunique()
# we have readings from Cedar City, Heber, Logan, Ogden/Clearfield, Price, Provo/Orem, SLC, St. George, and Vernal

# how many parameters and dates do we have?
data.groupby(["date_local", "parameter"]).nunique()
# 8390 

#data.shape

data["site_number"].isna().sum()

data[["aqi", "parameter", "method"]].isna().sum()

# convert date to datetime type rather than string
data["date_local"] = pd.to_datetime(data["date_local"])

# check missing values across ALL 32 columns (sorted highest to lowest)
na_summary = data.isna().sum()
print(na_summary[na_summary > 0].sort_values(ascending=False))

# check the main measurement column ('arithmetic_mean') and dates
print(
    data[["date_local", "arithmetic_mean", "first_max_value", "aqi"]]
    .isna()
    .sum()
)


# See which parameter codes have missing AQI values
print(
    data.groupby(["parameter_code", "parameter", "sample_duration"])[
        ["arithmetic_mean", "aqi"]
    ].count()
)


## only keep the needed columns
keep_cols = [
    # Temporal
    "date_local",
    # Spatial & Joining Keys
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
    # Sensor & Pollutant Identifiers
    "poc",
    "parameter_code",
    "parameter",
    "sample_duration",
    "units_of_measure",
    # Measurements & Wildfire Flags
    "arithmetic_mean",
    "first_max_value",
    "first_max_hour",
    "aqi",
    "event_type",
]
data_clean = data[keep_cols].copy()

valid_durations = [
    "24 HOUR",
    "24-HR BLK AVG",
    "8-HR RUN AVG BEGIN HOUR",
]

data_clean = data_clean[
    data_clean["sample_duration"].isin(valid_durations)
].copy()

# pad state_code (2 digits) and county_code (3 digits) with leading zeros -> e.g., "49035"
data_clean["fips"] = (
    data_clean["state_code"].astype(str).str.zfill(2)
    + data_clean["county_code"].astype(str).str.zfill(3)
)

# unique station identifier -> e.g., "49-035-3006"
data_clean["station_id"] = (
    data_clean["fips"] + "-" + data_clean["site_number"].astype(str).str.zfill(4)
)

data_clean["arithmetic_mean"].isna().sum()


# Group by station, date, and pollutant to collapse duplicate POC sensors
daily_station = data_clean.groupby(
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
    aqi=("aqi", "max"),  # Regulatory daily AQI uses the highest reading
    event_type=("event_type", "first"),
)

# daily_station.shape

# save off the daily_station readings
daily_station.to_csv("data/clean/utah_aqs_2020_2026.csv")


air1 = pd.read_csv("data/clean/utah_aqs_2020_2026.csv")

air2 = pd.read_csv("data/clean/udaq_pm25_clean.csv")

fires = pd.read_csv("data/clean/regional_fire_incidents_clean.csv")

## cleaning first to remove rows for time windows that aren't in all 3 datasets




# time window
start_date = max(
    air1["date_local"].min(),
    air2["datetime"].min(),
    fires["FireDiscoveryDateTime"].min(),
)

end_date = min(
    air1["date_local"].max(),
    air2["datetime"].max(),
    fires["FireDiscoveryDateTime"].max(),
)

air1 = air1[air1["date_local"].between(start_date, end_date)].copy()
air2 = air2[air2["datetime"].between(start_date, end_date)].copy()
fires = fires[fires["FireDiscoveryDateTime"].between(start_date, end_date)].copy()

# normalize the dates
air1["date_local"] = pd.to_datetime(
    air1["date_local"], errors="coerce"
).dt.normalize()

air2["date_local"] = pd.to_datetime(
    air2["datetime"], errors="coerce"
).dt.normalize()

fires["FireDiscoveryDateTime"] = pd.to_datetime(
    fires["FireDiscoveryDateTime"], errors="coerce"
).dt.normalize()

# get air1 to wide format
# combine the two PM2.5 parameter codes in air1 (or keep 88101 primary, 88502 backup)
param_map = {
    "PM2.5 - Local Conditions": "pm25",
    "Acceptable PM2.5 AQI & Speciation Mass": "pm25",
    "PM10 Total 0-10um STP": "pm10",
    "Ozone": "ozone",
}
air1["pollutant"] = air1["parameter"].map(param_map)

# collapse duplicate POCs / durations and pivot air1 to wide format (1 row = 1 station-day)
air1_wide = (
    air1.groupby(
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

# Flatten column names -> e.g., 'arithmetic_mean_pm25', 'arithmetic_mean_ozone', 'aqi_pm25'
air1_wide.columns = [
    f"{col[0]}_{col[1]}" if col[1] else col[0] for col in air1_wide.columns
]


## clean the names of air2 to match things in air1
name_fixes = {
    "Copperview": "Copper View",
    "Rose Park": "ROSE PARK",
    "Brigham City": "Brigham City #3",
    "Bountiful #2": "Bountiful Viewmont",
}
air2["station_name_clean"] = air2["station_name"].replace(name_fixes)

# map station_id and fips from air1 onto air2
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

# for the 3 stations only in air2 (Magna, Air Monitoring Center, ZZ),
# use their cleaned station_name as a fallback ID so they don't merge on NaN
air2["station_id"] = air2["station_id"].fillna(air2["station_name_clean"])

# outer merge on ['date_local', 'station_id']
# matching stations get combined side-by-side; unique stations get stacked
air_combined = pd.merge(
    air1_wide,
    air2,
    on=["date_local", "station_id"],
    how="outer",
    suffixes=("_air1", "_air2"),
)

# clean up duplicate county columns
air_combined["county"] = air_combined["county_air1"].combine_first(air_combined["county_air2"])
air_combined["fips"] = air_combined["fips_air1"].combine_first(air_combined["fips_air2"])
air_combined["pm25"] = air_combined["arithmetic_mean_pm25"].combine_first(
    air_combined["pm25"]
)
# drop the unused columns
air_combined = air_combined.drop(
    columns=[
        "arithmetic_mean_pm25",
        "pm25_col_in_air2",
        "county_air1",
        "county_air2",
        "fips_air1",
        "fips_air2",
    ],
    errors="ignore",
)
