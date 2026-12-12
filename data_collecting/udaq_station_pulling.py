from pathlib import Path
from stat_386_final_project.collecting import fetch_udaq_station_info


def main():
    """
    Retrieve and save UDAQ station information.
    """

    project_dir = Path(__file__).resolve().parent.parent
    raw_dir = project_dir / "data" / "raw"

    fetch_udaq_station_info(output_path=raw_dir / "udaq_station_info.csv")


if __name__ == "__main__":
    main()
