import pandas as pd
from pathlib import Path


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


def main():
    """
    Retrieve and save UDAQ station information.
    """

    project_dir = Path(__file__).resolve().parent.parent
    raw_dir = project_dir / "data" / "raw"

    fetch_udaq_station_info(
        output_path=raw_dir / "udaq_station_info.csv"
    )


if __name__ == "__main__":
    main()