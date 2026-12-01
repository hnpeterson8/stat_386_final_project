from datetime import date, timedelta
import os
import time
import pandas as pd
import requests
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())


def fetch_utah_aqs_daily(
    start_year: int,
    end_year: int,
    # 88101 - PM2.5 FRM/FEM Mass (standard monitors)
    # 88502 - PM2.5 Acceptable AQI and Speciation Mass
    # 81102 - PM10
    # 44201 - Ozone
    param_codes: str = "88101,88502,81102,44201",
    # utah state code is 49
    state_fips: str = "49",
) -> pd.DataFrame: # output will be a pandas data frame
    """Fetch daily air quality data from the EPA AQS API across a range of years.

    Args:
        start_year: First year to fetch (e.g., 2020).
        end_year: Last year to fetch, inclusive (e.g., 2024).
        param_codes: Comma-separated 5-digit AQS parameter codes.
        state_fips: 2-digit state FIPS code ('49' for Utah).
    """
    # retrieve API key info from .env
    email = os.getenv("EPA_AQS_EMAIL")
    api_key = os.getenv("EPA_AQS_KEY")

    # stop if email or api_key isn't in .env
    if not email or not api_key:
        raise ValueError(
            "Missing EPA_AQS_EMAIL or EPA_AQS_KEY in your .env file."
        )

    # site URL we are scraping from
    base_url = "https://aqs.epa.gov/data/api/dailyData/byState"
    # initialize empty list to store results
    all_years = []

    # so we can get as up to date info as possible
    today = date.today()
    yesterday_str = (today - timedelta(days = 1)).strftime("%Y%m%d")

    # loop through each year individually
    # EPA restricts requests to 1 calendar year at a time
    for year in range(start_year, end_year + 1):
        # stop if trying to pull future dates
        if year > today.year:
            print(f"Skipping {year}: year is in the future")
            continue
        
        # if querying the current year, cap end date at yesterday and otherwise use December 31st
        if year == today.year:
            end_date = yesterday_str
        else:
            end_date = f"{year}1231"
        
        params = {
            "email": email,
            "key": api_key,
            "param": param_codes,
            # dates in YYYYMMDD format
            "bdate": f"{year}0101", # jan 1st
            "edate": end_date, # dec 31st
            "state": state_fips,
        }

        print(f"Requesting Utah AQS data for {year}...")
        response = requests.get(base_url, params=params, timeout=180)
        response.raise_for_status() # break if server returns an HTTP error (400 or 500)

        # parse JSON reponse and extract the list of records under the "Data" key
        payload = response.json()
        records = payload.get("Data", [])

        if records:
            # flatten JSON list of dictionaries to tabular data frame
            df_year = pd.json_normalize(records)
            # append to list
            all_years.append(df_year)
            # sanity check print
            print(f"  -> Retrieved {len(df_year):,} rows for {year}")
        else:
            # in case of no records being returned
            print(f"  -> No records returned for {year}: {payload.get('Header')}")

        # polite 5 second pause (EPA asks for at least 5 seconds)
        time.sleep(5)

    # returns an empty data frame if nothing was collected in any year
    if not all_years:
        return pd.DataFrame()

    # stack all yearly data frames vertically and reset row index numbers (0 to N-1)
    return pd.concat(all_years, ignore_index=True)

def main():
    # for the python package just grab through 2024!!!
    utah_air_df = fetch_utah_aqs_daily(2020, 2026) 
    utah_air_df.to_csv("data/raw/utah_aqs_2020_2026.csv", index = False)

if __name__ == "__main__":
    main()
