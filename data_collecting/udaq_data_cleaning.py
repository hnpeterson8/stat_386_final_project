import pandas as pd
from pathlib import Path
import re

project_dir = Path(__file__).resolve().parent.parent
raw_dir = project_dir / "data" / "raw"
files = sorted(raw_dir.glob("*-PM2.5.csv"))

all_data = []

for file in files:
    df = pd.read_csv(file)

    # date column is the first column
    date_col = df.columns[0]

    # convert dates with different formats
    dates = pd.to_datetime(df[date_col], format="mixed", errors="coerce")

    # identify metadata
    metadata_rows = dates.isna()
    metadata = df.loc[metadata_rows]

    print(file.name, "Metadata rows:", len(metadata))

    # check the expected metadata structure
    if len(metadata) not in (0, 2):
        raise ValueError(f"Unexpected metadata in {file.name}")

    station_info = []

    for col in df.columns[1:]:
        # seperate the column code with station and method
        # for years that have those combined as a column
        match = re.fullmatch(r"([A-Z0-9]+)[ -](MC(?:-CO2?)?)", col)

        if match:
            station = match.group(1)
            method = match.group(2)

        else:
            # remove pandas suffix such as .1
            station = re.sub(r"\.\d+$", "", col)

            # get method from the first metadata row
            method = metadata.iloc[0][col] if len(metadata) == 2 else None
            # get unit from the second metadata row
            if len(metadata) == 2:
                unit = metadata.iloc[1][col]
            else:
                unit = None

        station_info.append(
            {"station_column": col, "station": station, "method": method}
        )

    # remove metadata rows
    df = df.loc[~metadata_rows].copy()

    # rename all the date column to "datetime"
    df = df.rename(columns={date_col: "datetime"})
    df["datetime"] = dates.loc[~metadata_rows]

    # convert wide format to long format
    # so that we can keep all different number of columns we have for each years
    df_long = df.melt(id_vars="datetime", var_name="station_column", value_name="pm25")

    # join station information
    station_df = pd.DataFrame(station_info)

    df_long = df_long.merge(
        station_df, on="station_column", how="left", validate="many_to_one"
    )

    # convert PM2.5 to numeric
    df_long["pm25"] = pd.to_numeric(df_long["pm25"], errors="coerce")

    # add year from file name
    df_long["year"] = int(file.name[:4])
    # add to the all_data
    all_data.append(df_long)

# combine all years
combined = pd.concat(all_data, ignore_index=True)

print(combined.shape)
print(combined.head())


###################################################################
## Clean station info data
# read station lookup
station_lookup = pd.read_csv(raw_dir / "udaq_station_info.csv")

# extract station code after the dash using regex
station_lookup["station"] = station_lookup["Station Name"].str.extract(
    r"-\s*([A-Z0-9]+)\s*$"
)
#or use the name itself when it only contains station code
station_lookup["station"] = station_lookup["station"].fillna(
    station_lookup["Station Name"].where(
        station_lookup["Station Name"].str.fullmatch(r"[A-Z0-9]+")
    )
)

# keep only the station name before the dash using regex and save it into station_name
station_lookup["station_name"] = (
    station_lookup["Station Name"]
    .str.replace(r"\s*-\s*[A-Z0-9]+\s*$", "", regex=True)
    .str.strip()
)

# Keep only county and station
station_lookup_cleaned = station_lookup.loc[:,["station", "County","station_name"]]

# make county column lowercase
station_lookup_cleaned = station_lookup_cleaned.rename(columns={"County": "county"})

# merge location information
combined = combined.merge(
    station_lookup_cleaned, on="station", how="left", validate="many_to_one"
)

###############################################################
## Check the missing values and shape

# check the shape and missing data
print(combined.shape)
print(combined.info())
print(combined.head())
print("Missing data: ", combined.isna().sum())

# drop rows that have pm25 missing because PM2.5 is the value we need
combined = combined.dropna(subset="pm25").copy()


# check stations without location information
print(
    combined.loc[combined["county"].isna(), "station"].unique()
)

# clean county names using regex, removing double space and word "County"
combined["county"] = (
    combined["county"]
    .str.replace(r"\s+County", "", regex=True)
    .str.strip()
)

print(combined["county"].unique())
# Add county for stations missing from the current directory
# For additional station info, I looked up: https://air.utah.gov/ceilometer.php 
# https://air.utah.gov/network/docs/2021AirMonitoringNetworkPlan.pdf?utm_source=chatgpt.com
missing_counties = {
    "HA": "Salt Lake",
    "UT": "Salt Lake",
    "IP": "Salt Lake"
}

combined["county"] = combined["county"].fillna(
    combined["station"].map(missing_counties)
)

missing_names = {
    "HA": "Hawthorne",
    "UT": "Air Monitoring Center",
    "IP": "Inland Port"
}

combined["station_name"] = combined["station_name"].fillna(
    combined["station"].map(missing_names)
)
print("Missing data: ", combined.isna().sum())

# look at the shape of the final dataset
print("Final shape:", combined.shape)

# check duplicates
print("Duplicates:", combined.duplicated(
    subset=["datetime", "year", "station_column"]
).sum())

# save cleaned data to CSV
clean_dir = Path(__file__).resolve().parent.parent / "data" / "clean"

combined.to_csv(clean_dir / "udaq_pm25_clean.csv", index=False)
