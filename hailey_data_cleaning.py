import pandas as pd

data = pd.read_csv("data/raw/utah_aqs_2020_2026.csv")

# what locations do we have?
data.groupby("cbsa").nunique()
# we have readings from Cedar City, Heber, Logan, Ogden/Clearfield, Price, Provo/Orem, SLC, St. George, and Vernal

# how many parameters and dates do we have?
data.groupby(["date_local", "parameter"]).nunique()
# 8390 

data.shape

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
