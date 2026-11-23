import pandas as pd
from pathlib import Path
# pull station code information 
# UDAQ station information website
url = "https://air.utah.gov/network/Counties.htm"

# read html tables from the website
tables = pd.read_html(url)
station_df = tables[0]

# check the table
print(station_df.shape)
print(station_df.head())

# save the csv under data/raw
raw_dir = Path(__file__).resolve().parent / "data" / "raw"
raw_dir.mkdir(parents=True, exist_ok=True)

station_df.to_csv(
    raw_dir / "udaq_station_info.csv",
    index=False
)