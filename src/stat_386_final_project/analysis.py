import pandas as pd

#import matplotlib.pyplot as plt
from stat_386_final_project.visualization import (
    create_aligned_windows,
    find_exposure_onsets,
)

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



#########################
### A Better Analysis ###
#########################
DATA_PATH = "data/clean/final_data.csv"
df = pd.read_csv(DATA_PATH)

# Station proximity episodes
### (episode after 14 days with no fires within 25km)
events = find_exposure_onsets(
    df,
    date_col="date_local",
    station_col="station_id",
    distance_col="nearest_fire_km",
    threshold=25,
    clean_days=14,
)
print("Proximity Episodes found:", len(events))

windows = create_aligned_windows(
    df,
    events,
    date_col="date_local",
    value_col="pm25",
    station_col="station_id",
    days_before=14,
    days_after=30,
    min_baseline_days=7,
)
print("Episodes with useable windows:", windows["event_id"].nunique())

# Summarize episodes
event_results = []
for event_id, group in windows.groupby("event_id", sort=False):
    # define events
    group = group.sort_values("date")
    event_start = group["event_start"].iloc[0]
    event_end = group["event_end"].iloc[0]
    baseline = group["baseline"].iloc[0]

    during = group.loc[(group["period"] == "During") & group["value"].notna()]
    if during.empty:
        continue
    
    # find peak
    peak = during.loc[during["value"].idxmax()]
    peak_pm25 = peak["value"]
    peak_increase = peak_pm25 - baseline
    days_to_peak = int(peak["relative_day_start"])

    # recovery
    post = group.loc[group["date"] > event_end].sort_values("date")
    recovery_date = pd.NaT

    for i in range(len(post)-2):
        three_days = post.iloc[i: i+3]
        consecutive_days = (
            three_days["date"].diff().dropna().eq(pd.Timedelta(days=1)).all()
        )
        readings_available = three_days["value"].notna().all()
        at_or_below_baseline = (three_days["value"] <= baseline).all()

        if consecutive_days and readings_available and at_or_below_baseline:
            recovery_date = three_days["date"].iloc[0]
            break
    if pd.notna(recovery_date):
        days_to_recover = (recovery_date - event_end).days
    else:
        days_to_recover = pd.NA
        
        # append results
    event_results.append(
        {"event_id": event_id,
        "station_id": group["station"].iloc[0],
        "event_start": event_start,
        "event_end": event_end,
        "baseline_pm25": baseline,
        "peak_pm25": peak_pm25,
        "peak_increase_pm25": peak_increase,
        "days_to_peak": days_to_peak,
        "recovery_date": recovery_date,
        "days_to_recover": days_to_recover,}
    )

event_summary = pd.DataFrame(event_results)
print("Episodes with 1+ PM2.5 reading during episodes:", len(event_summary))

if not event_summary.empty:
    print("Episode-level summary:")
    print(event_summary[
        ["baseline_pm25",
        "peak_pm25",
        "peak_increase_pm25",
        "days_to_peak",
        "days_to_recover",]
        ].describe().round(2))

    recovered = event_summary["days_to_recover"].notna()

    print(f"Recovered within 30 days:"
        f"{recovered.sum()} of {len(event_summary)} episodes")

    if recovered.any():
        print("Median days to recovery:", event_summary.loc[recovered, "days_to_recover"].median())

else:
    print("No episodes had PM2.5 reading during episode.")
     