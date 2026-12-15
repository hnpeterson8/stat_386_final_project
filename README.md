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

To pull the UDAQ dataset, use the 'fetch_udaq_pm25' function as follows: `fetch_udaq_pm25(raw_dir=raw_dir,start_year=2020,end_year=2025)`, where raw_dir is the path in which the data will be saved. Then, use the `'fetch_udaq_station_info'` to pull the information of the station abbreviation information: `fetch_udaq_station_info(output_path=raw_dir / "udaq_station_info.csv")`, where the output path will be the path where the data will be saved.

Next, you can clean the data using the `'build_udaq_dataset'` to clean the station information from the UDAQ PM 2.5 dataset: `build_udaq_dataset(raw_dir=raw_dir, station_filepath=raw_dir / "udaq_station_info.csv",output_path=clean_dir / "udaq_pm25_clean.csv")`. The raw_dir is the directory containing raw PM2.5 CSV files. The station_filepath is the directory containing the station information data. Lastly, the output path is where the cleaned data will be saved.

GETTING THE FIRE DATASET!!!!!!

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