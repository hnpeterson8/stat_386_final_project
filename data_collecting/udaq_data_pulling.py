from pathlib import Path
from stat_386_final_project.collecting import fetch_udaq_pm25


def main():
    """
    Download UDAQ PM2.5 datasets from 2020 to 2025.
    """

    project_dir = Path(__file__).resolve().parent.parent
    raw_dir = project_dir / "data" / "raw"

    fetch_udaq_pm25(raw_dir=raw_dir, start_year=2020, end_year=2025)


if __name__ == "__main__":
    main()
