# stat_386_final_project

For more details about any function referenced below, see https://hnpeterson8.github.io/stat_386_final_project/documentation.html.

# Tutorial:
Before doing anything with code, go to https://aqs.epa.gov/aqsweb/documents/data_api.html and request an API key by clicking on the sign up button. From there copy the url in the table replacing the email section with your own email. From there you will get an email to verify your email and your own API key. In the repo there is a template `.env` file named `.env.env`. Follow this template to put your own API key and email into your `.env`.

Now that you have the API key set up, you can start pulling the data. Use the `fetch_utah_aqs_daily` function as follows: 
```python
from datetime import date, timedelta
import os
import time
import pandas as pd
import requests
from dotenv import find_dotenv, load_dotenv
from stat_386_final_project.collecting import(
    fetch_utah_aqs_daily
)

load_dotenv(find_dotenv())
utah_air_df = fetch_utah_aqs_daily(start_year = 2024, end_year = 2024) 
utah_air_df.to_csv("data/raw/utah_aqs.csv", index = False)
```
This will grab just the data from 2024 for PM2.5 (two measurements of this), PM10, and Ozone. 

To pull the UDAQ dataset, use the `fetch_udaq_pm25()` function.
The `raw_dir` argument specifies the directory where the raw 
PM2.5 datasets will be saved. Users can specify the range of years 
they want to collect by modifying the `start_year` and `end_year` 
arguments.

Next, use the `fetch_udaq_station_info()` function to pull 
monitoring station information, including station abbreviations, 
station names, and county information. The `output_path` argument 
specifies where the station information will be saved.

```python
from pathlib import Path
from stat_386_final_project.collecting import (
    fetch_udaq_pm25,
    fetch_udaq_station_info,
    build_udaq_dataset
)

raw_dir = Path("data/raw")
clean_dir = Path("data/clean")

raw_dir.mkdir(parents=True, exist_ok=True)
clean_dir.mkdir(parents=True, exist_ok=True)

fetch_udaq_pm25(raw_dir=raw_dir, start_year=2020, end_year=2025)

fetch_udaq_station_info(
    output_path=raw_dir / "udaq_station_info.csv"
)
```

Once both datasets have been collected, use the 
`build_udaq_dataset()` function to clean the UDAQ PM2.5 dataset 
and merge it with the station information.

The `raw_dir` is the directory containing the raw PM2.5 CSV 
files, and `station_filepath` is the file path of the station 
information CSV. Lastly, `output_path` specifies where the 
cleaned dataset will be saved.

```python
build_udaq_dataset(
    raw_dir=raw_dir,
    station_filepath=raw_dir / "udaq_station_info.csv",
    output_path=clean_dir / "udaq_pm25_clean.csv"
)
```

The cleaned dataset contains PM2.5 measurements with their 
corresponding monitoring station and county information and 
will be saved as `data/clean/udaq_pm25_clean.csv`.


WFIGS provides public fire incident records through its ArcGIS API. No API key is required. The pull function downloads incident attributes, such as incident name, discovery date, location, and county, and saves the raw records to `data/raw/regional_fire_incidents_raw.csv`.

The default state list in the pull function is Arizona, California, Colorado, Idaho, Nevada, New Mexico, Utah, and Wyoming. Change the `states` argument if your project uses a different region.

Run these commands from the repository root:

```python
from data_collecting.wfigs_data_pulling import pull_wfigs_incidents
from data_collecting.wfigs_data_cleaning import clean_wfigs_incidents

raw_fires = pull_wfigs_incidents()
fire_incidents = clean_wfigs_incidents()
```

By default, the cleaning function keeps wildfire (`"WF"`) incidents discovered on or after January 1, 2020, and saves them to `data/clean/regional_fire_incidents_clean.csv`. It parses the discovery date, standardizes county FIPS codes, and adds a `fire_date` field for joining with the air-quality data. The pull and cleaning functions overwrite their default output files when run again.


Once all datasets have been collected and saved, on an empty python script run the following code:
```python
from pathlib import Path
import numpy as np
import pandas as pd

from stat_386_final_project.clean import(
    clean_aqs_daily,
    pivot_aqs_wide,
    clean_and_merge_air,
    clean_fires,
    haversine_km,
    add_fire_metrics,
    build_final_dataset
)

def main():
    Path("data/clean").mkdir(parents=True, exist_ok=True)

    raw_aqs = pd.read_csv("data/raw/utah_aqs.csv")
    raw_udaq = pd.read_csv("data/clean/udaq_pm25_clean.csv")
    raw_fires = pd.read_csv("data/clean/regional_fire_incidents_clean.csv")

    final_df = build_final_dataset(raw_aqs, raw_udaq, raw_fires)
    final_df.to_csv("data/clean/final_data.csv", index=False)
    print(f"Saved {len(final_df):,} clean station-day rows to data/clean/final_data.csv")


if __name__ == "__main__":
    main()
```
This code will run all the necessary functions for data cleaning and store them in a sub-folder of the data folder for cleaned data.

For the rest of the analysis, see our [tutorial page!](tutorial.qmd)

# Package Explanation
This GitHub Repo has stores the `stat_386_final_project` package which contains the above functions that scrape, clean, and merge 3 datasets, as well as functions, explained in the tutorial, for EDA and analysis. For details on each function see our [documentation page](documentation.qmd)