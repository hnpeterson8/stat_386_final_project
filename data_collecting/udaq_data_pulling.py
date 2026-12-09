import requests
from pathlib import Path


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


def main():
    """
    Download UDAQ PM2.5 datasets from 2020 to 2025.
    """

    project_dir = Path(__file__).resolve().parent.parent
    raw_dir = project_dir / "data" / "raw"

    fetch_udaq_pm25(
        raw_dir=raw_dir,
        start_year=2020,
        end_year=2025
    )


if __name__ == "__main__":
    main()