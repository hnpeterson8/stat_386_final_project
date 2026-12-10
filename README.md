# stat_386_final_project

For more details about any function referenced below, see https://hnpeterson8.github.io/stat_386_final_project/documentation.html.

# Tutorial:
Before doing anything with code, go to https://aqs.epa.gov/aqsweb/documents/data_api.html and request an API key by clicking on the sign up button. From there copy the url in the table replacing the email section with your own email. From there you will get an email to verify your email and your own API key. In the repo there is a template `.env` file named `.env.env`. Follow this template to put your own API key and email into your `.env`.

Now that you have the API key set up, you can start pulling the data. Use the `fetch_utah_aqs_daily` function as follows: `fetch_utah_aqs_daily(start_year = 2024, end_year = 2024)`. This will grab just the data from 2024 for PM2.5 (two measurements of this), PM10, and Ozone. 

GETTING THE OTHER 2 DATASETS!!!

Once all datasets have been collected and saved, on an empty python script run the following code:
```python
from pathlib import Path
import numpy as np
import pandas as pd

def main():
    Path("data/clean").mkdir(parents=True, exist_ok=True)

    raw_aqs = pd.read_csv("data/raw/utah_aqs_2020_2026.csv")
    raw_udaq = pd.read_csv("data/clean/udaq_pm25_clean.csv")
    raw_fires = pd.read_csv("data/clean/regional_fire_incidents_clean.csv")

    final_df = build_final_dataset(raw_aqs, raw_udaq, raw_fires)
    final_df.to_csv("data/clean/final_data.csv", index=False)
    print(f"Saved {len(final_df):,} clean station-day rows to data/clean/final_data.csv")


if __name__ == "__main__":
    main()
```
This code will run all the necessary functions for data cleaning and store them in a sub-folder of the data folder for cleaned data.
