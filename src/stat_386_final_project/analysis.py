import pandas as pd
#import matplotlib.pyplot as plt

DATA_PATH = "data/clean/final_data.csv"
df = pd.read_csv(DATA_PATH)

print("Rows and columns:", df.shape)
print("Date range:", df["date_local"].min(), "to", df["date_local"].max())
print("Stations:", df["station_id"].nunique())
print("Counties:", df["county"].nunique())
print("PM2.5 readings available:", df["pm25"].notna().sum())
print("Missing PM2.5 readings:", df["pm25"].isna().sum())
print("Negative PM2.5 readings:", (df["pm25"] < 0).sum())

# add to cleaning
df["date_local"] = pd.to_datetime(df["date_local"], errors="coerce")
for column in ["pm25", "nearest_fire_km", "fires_within_100km"]:
    df[column] = pd.to_numeric(df[column], errors="coerce")


analysis = df.loc[
    df["date_local"].dt.month.between(5, 10)
    & df["pm25"].notna()
    & df["nearest_fire_km"].notna()
].copy()

analysis["distance_group"] = pd.cut(
    analysis["nearest_fire_km"],
    bins=[-float("inf"), 25, 100, float("inf")],
    labels=["0–25 km", "Over 25–100 km", "Over 100 km"],
)
analysis["year"] = analysis["date_local"].dt.year
analysis["month"] = analysis["date_local"].dt.month

distance_summary = (
    analysis.groupby("distance_group", observed=False)
    .agg(
        readings=("pm25", "size"),
        mean_pm25=("pm25", "mean"),
        median_pm25=("pm25", "median"),
        stations=("station_id", "nunique"),
    )
    .reset_index()
)

print("\nPM2.5 by distance to nearest active fire:")
print(distance_summary.to_string(index=False))

station_month = (
    analysis.groupby(
        ["station_id", "year", "month", "distance_group"],
        observed=False,
    )
    .agg(
        median_pm25=("pm25", "median"),
        readings=("pm25", "size"),
    )
    .reset_index()
)

station_month = station_month.loc[station_month["readings"] >= 3]

paired = station_month.pivot(
    index=["station_id", "year", "month"],
    columns="distance_group",
    values="median_pm25",
)

paired = paired.dropna(subset=["0–25 km", "Over 100 km"]).copy()
paired["near_minus_far_pm25"] = paired["0–25 km"] - paired["Over 100 km"]

print("\nMatched station-month comparisons:")
print("Station-months with both near and far readings:", len(paired))
if not paired.empty:
    print(
        "Median near-minus-far PM2.5:",
        round(paired["near_minus_far_pm25"].median(), 2),
    )
    print(
        "Mean near-minus-far PM2.5:",
        round(paired["near_minus_far_pm25"].mean(), 2),
    )
    print(
        "Share of matched station-months where near readings were higher:",
        round((paired["near_minus_far_pm25"] > 0).mean(), 3),
    )