from pathlib import Path
import pandas as pd
import re
import requests


def fetch_udaq_pm25(raw_dir, start_year=2020, end_year=2025):
    """
    Download yearly PM2.5 datasets from the UDAQ website.

    Parameters:
        raw_dir (str or Path): Directory to save downloaded CSV files.
        start_year (int): First year to download.
        end_year (int): Last year to download (inclusive).

    Returns:
        list: Paths to the downloaded CSV files.
    """

    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)

    if start_year > end_year:
        raise ValueError("start_year must not exceed end_year.")

    downloaded_files = []

    for year in range(start_year, end_year + 1):
        # UDAQ data archive URL
        url = f"https://air.utah.gov/dataarchive/{year}-PM2.5.csv"

        # Download the CSV file
        response = requests.get(url, timeout=60)
        response.raise_for_status()

        # Save the CSV under raw_dir
        filepath = raw_dir / f"{year}-PM2.5.csv"
        filepath.write_bytes(response.content)

        downloaded_files.append(filepath)

        print(f"Saved: {filepath}")

    return downloaded_files


def fetch_udaq_station_info(output_path=None):
    """
    Retrieve station information from the UDAQ website.

    Parameters:
        output_path (str or Path, optional):
            Path to save the station information CSV.

    Returns:
        pd.DataFrame: UDAQ station information.
    """

    # UDAQ station information website
    url = "https://air.utah.gov/network/Counties.htm"

    # Read HTML tables from the website
    tables = pd.read_html(url)
    station_df = tables[0]

    # Check the table
    print(station_df.shape)
    print(station_df.head())

    # Save the CSV if an output path is provided
    if output_path is not None:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        station_df.to_csv(output_path, index=False)

        print(f"Saved: {output_path}")

    return station_df


def clean_udaq_pm25(raw_dir):
    """
    Clean and combine yearly UDAQ PM2.5 datasets.

    Parameters:
        raw_dir (str or Path): Directory containing raw PM2.5 CSV files.

    Returns:
        pd.DataFrame: Combined PM2.5 data in long format.
    """

    raw_dir = Path(raw_dir)
    files = sorted(raw_dir.glob("*-PM2.5.csv"))

    if not files:
        raise FileNotFoundError("No PM2.5 CSV files found.")

    all_data = []

    for file in files:
        df = pd.read_csv(file)

        # Identify the date column
        date_col = df.columns[0]

        # Convert dates with different formats
        dates = pd.to_datetime(df[date_col], format="mixed", errors="coerce")

        # Identify metadata rows
        metadata_rows = dates.isna()
        metadata = df.loc[metadata_rows]

        print(file.name, "Metadata rows:", len(metadata))

        # Check expected metadata structure
        if len(metadata) not in (0, 2):
            raise ValueError(f"Unexpected metadata in {file.name}")

        station_info = []

        for col in df.columns[1:]:
            # Separate station code and measurement method
            match = re.fullmatch(r"([A-Z0-9]+)[ -](MC(?:-CO2?)?)", col)

            if match:
                station = match.group(1)
                method = match.group(2)

            else:
                # Remove pandas suffix such as .1
                station = re.sub(r"\.\d+$", "", col)

                # Get method from the first metadata row
                method = metadata.iloc[0][col] if len(metadata) == 2 else None

            station_info.append(
                {"station_column": col, "station": station, "method": method}
            )

        # Remove metadata rows
        df = df.loc[~metadata_rows].copy()

        # Standardize date column
        df = df.rename(columns={date_col: "datetime"})
        df["datetime"] = dates.loc[~metadata_rows]

        # Convert wide format to long format
        df_long = df.melt(
            id_vars="datetime", var_name="station_column", value_name="pm25"
        )

        # Join station information
        station_df = pd.DataFrame(station_info)

        df_long = df_long.merge(
            station_df, on="station_column", how="left", validate="many_to_one"
        )

        # Convert PM2.5 to numeric
        df_long["pm25"] = pd.to_numeric(df_long["pm25"], errors="coerce")

        # Add year from filename
        df_long["year"] = int(file.name[:4])

        all_data.append(df_long)

    # Combine all years
    combined = pd.concat(all_data, ignore_index=True)

    return combined


def clean_udaq_station_info(filepath):
    """
    Clean UDAQ station information.

    Parameters:
        filepath (str or Path): Path to station information CSV.

    Returns:
        pd.DataFrame: Cleaned station lookup table.
    """

    station_lookup = pd.read_csv(filepath)

    # Extract station code after the dash
    station_lookup["station"] = station_lookup["Station Name"].str.extract(
        r"-\s*([A-Z0-9]+)\s*$"
    )

    # Use the original value when it only contains station code
    station_lookup["station"] = station_lookup["station"].fillna(
        station_lookup["Station Name"].where(
            station_lookup["Station Name"].str.fullmatch(r"[A-Z0-9]+")
        )
    )

    # Extract station name without station code
    station_lookup["station_name"] = (
        station_lookup["Station Name"]
        .str.replace(r"\s*-\s*[A-Z0-9]+\s*$", "", regex=True)
        .str.strip()
    )

    # Keep relevant columns
    station_lookup_cleaned = station_lookup[
        ["station", "County", "station_name"]
    ].copy()

    # Rename county column
    station_lookup_cleaned = station_lookup_cleaned.rename(columns={"County": "county"})

    # Clean county names
    station_lookup_cleaned["county"] = (
        station_lookup_cleaned["county"]
        .str.replace(r"\s+County", "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )

    return station_lookup_cleaned


def build_udaq_dataset(raw_dir, station_filepath, output_path=None):
    """
    Build a cleaned UDAQ PM2.5 dataset.

    Parameters:
        raw_dir (str or Path): Directory containing PM2.5 CSV files.
        station_filepath (str or Path): Station information CSV path.
        output_path (str or Path, optional): Path to save cleaned data.

    Returns:
        pd.DataFrame: Cleaned PM2.5 data with station information.
    """

    # Clean PM2.5 data
    combined = clean_udaq_pm25(raw_dir)

    # Clean station information
    station_lookup = clean_udaq_station_info(station_filepath)

    # Merge location information
    combined = combined.merge(
        station_lookup, on="station", how="left", validate="many_to_one"
    )

    # Check missing values before cleaning
    print("Missing values before cleaning:")
    print(combined.isna().sum())

    # Drop observations with missing PM2.5
    combined = combined.dropna(subset=["pm25"]).copy()

    # Add county information for missing stations
    # Sources:
    # https://air.utah.gov/ceilometer.php
    # https://air.utah.gov/network/docs/2021AirMonitoringNetworkPlan.pdf

    missing_counties = {"HA": "Salt Lake", "UT": "Salt Lake", "IP": "Salt Lake"}

    combined["county"] = combined["county"].fillna(
        combined["station"].map(missing_counties)
    )

    # Add station names for missing stations
    missing_names = {
        "HA": "Hawthorne",
        "UT": "Air Monitoring Center",
        "IP": "Inland Port",
    }

    combined["station_name"] = combined["station_name"].fillna(
        combined["station"].map(missing_names)
    )

    # Check stations without county information
    print("Stations without county information:")

    print(combined.loc[combined["county"].isna(), "station"].unique())

    # Check remaining missing values
    print("Missing values after cleaning:")
    print(combined.isna().sum())

    # Check final shape
    print("Final shape:", combined.shape)

    # Check duplicates
    print(
        "Duplicates:",
        combined.duplicated(subset=["datetime", "year", "station_column"]).sum(),
    )

    # Save cleaned data
    if output_path is not None:
        output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        combined.to_csv(output_path, index=False)

        print(f"Saved: {output_path}")

    return combined
