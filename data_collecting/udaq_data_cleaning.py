from pathlib import Path
from stat_386_final_project.collecting import build_udaq_dataset


def main():
    """
    Run the complete UDAQ data cleaning workflow.
    """

    # Locate project directories
    project_dir = Path(__file__).resolve().parent.parent

    raw_dir = project_dir / "data" / "raw"
    clean_dir = project_dir / "data" / "clean"

    # Build and save the cleaned dataset
    combined = build_udaq_dataset(
        raw_dir=raw_dir,
        station_filepath=raw_dir / "udaq_station_info.csv",
        output_path=clean_dir / "udaq_pm25_clean.csv",
    )

    # Preview the final dataset
    print(combined.head())


if __name__ == "__main__":
    main()
