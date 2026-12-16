from pathlib import Path

import pandas as pd

from stat_386_final_project.visualization import (
    create_aligned_windows,
    find_exposure_onsets,
)


def _prepare_data(
    df: pd.DataFrame,
    date_col: str,
    station_col: str,
    value_col: str,
    distance_col: str,
) -> pd.DataFrame:
    """Copy the input and standardize columns used by the analyses."""
    required = {date_col, station_col, value_col, distance_col}
    missing = sorted(required - set(df.columns))

    if missing:
        raise ValueError(f"Dataframe is missing required columns: {missing}")

    data = df.copy()
    data[date_col] = pd.to_datetime(data[date_col], errors="coerce")
    data[value_col] = pd.to_numeric(data[value_col], errors="coerce")
    data[distance_col] = pd.to_numeric(data[distance_col], errors="coerce")

    return data


def summarize_distance_groups(
    df: pd.DataFrame,
    date_col: str = "date_local",
    station_col: str = "station_id",
    value_col: str = "pm25",
    distance_col: str = "nearest_fire_km",
    months: tuple[int, ...] = (5, 6, 7, 8, 9, 10),
    min_readings: int = 3,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Summarize PM2.5 by distance to the nearest active fire.

    The first returned dataframe gives overall summaries for three distance
    groups. The second gives near-minus-far differences within the same
    station, year, and month. Only May through October are included by default.

    Parameters
    ----------
    df
        Station-day air-quality dataframe.
    date_col, station_col, value_col, distance_col
        Names of the date, station, PM2.5, and fire-distance columns.
    months
        Months to include in the distance-group analysis.
    min_readings
        Minimum number of readings required in each distance group of a
        station-month before that station-month is included in the comparison.

    Returns
    -------
    tuple[pandas.DataFrame, pandas.DataFrame]
        ``(distance_summary, matched_station_months)``.
    """
    if min_readings < 1:
        raise ValueError("min_readings must be at least 1.")

    data = _prepare_data(df, date_col, station_col, value_col, distance_col)

    analysis = data.loc[
        data[date_col].dt.month.isin(months)
        & data[value_col].notna()
        & data[distance_col].notna()
    ].copy()

    labels = ["0–25 km", "Over 25–100 km", "Over 100 km"]
    analysis["distance_group"] = pd.cut(
        analysis[distance_col],
        bins=[-float("inf"), 25, 100, float("inf")],
        labels=labels,
    )
    analysis["year"] = analysis[date_col].dt.year
    analysis["month"] = analysis[date_col].dt.month

    distance_summary = (
        analysis.groupby("distance_group", observed=False)
        .agg(
            readings=(value_col, "size"),
            mean_pm25=(value_col, "mean"),
            median_pm25=(value_col, "median"),
            stations=(station_col, "nunique"),
        )
        .reset_index()
    )

    station_month = (
        analysis.groupby(
            [station_col, "year", "month", "distance_group"],
            observed=False,
        )
        .agg(
            median_pm25=(value_col, "median"),
            readings=(value_col, "size"),
        )
        .reset_index()
    )
    station_month = station_month.loc[
        station_month["readings"] >= min_readings
    ]

    paired = station_month.pivot(
        index=[station_col, "year", "month"],
        columns="distance_group",
        values="median_pm25",
    )

    paired = paired.dropna(subset=["0–25 km", "Over 100 km"]).copy()
    paired["near_minus_far_pm25"] = (
        paired["0–25 km"] - paired["Over 100 km"]
    )

    return distance_summary, paired


def analyze_proximity_events(
    df: pd.DataFrame,
    date_col: str = "date_local",
    station_col: str = "station_id",
    value_col: str = "pm25",
    distance_col: str = "nearest_fire_km",
    distance_threshold_km: float = 25,
    clean_days: int = 14,
    days_before: int = 14,
    days_after: int = 30,
    min_baseline_days: int = 7,
    recovery_consecutive_days: int = 3,
    recovery_tolerance: float = 0.0,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Summarize PM2.5 response around station-level fire-proximity episodes.

    An episode is a period when a station is within the specified distance
    threshold of an active fire, following the required number of known
    unexposed days. Recovery is the first run of consecutive measured calendar
    days after the episode ends with PM2.5 at or below the episode's baseline
    plus ``recovery_tolerance``.

    Parameters
    ----------
    df
        Station-day air-quality dataframe.
    date_col, station_col, value_col, distance_col
        Names of the date, station, PM2.5, and fire-distance columns.
    distance_threshold_km
        Distance defining an exposed station-day.
    clean_days
        Required known unexposed days before a new episode.
    days_before
        Calendar days before episode start used to calculate the baseline.
    days_after
        Calendar days after episode end searched for recovery.
    min_baseline_days
        Minimum measured PM2.5 readings required in the baseline window.
    recovery_consecutive_days
        Number of consecutive measured days required to count as recovered.
    recovery_tolerance
        Optional amount above baseline allowed for recovery, in PM2.5 units.
        The default, 0, requires readings at or below baseline.

    Returns
    -------
    tuple[pandas.DataFrame, pandas.DataFrame, pandas.DataFrame]
        ``(events, windows, event_summary)``. The summary has one row per
        episode with at least one PM2.5 reading during the episode.
    """
    if recovery_consecutive_days < 1:
        raise ValueError("recovery_consecutive_days must be at least 1.")

    data = _prepare_data(df, date_col, station_col, value_col, distance_col)

    events = find_exposure_onsets(
        data,
        date_col=date_col,
        station_col=station_col,
        distance_col=distance_col,
        threshold=distance_threshold_km,
        clean_days=clean_days,
    )

    summary_columns = [
        "event_id",
        "station_id",
        "event_start",
        "event_end",
        "baseline_pm25",
        "peak_pm25",
        "peak_increase_pm25",
        "days_to_peak",
        "recovery_date",
        "days_to_recover",
    ]

    if events.empty:
        return events, pd.DataFrame(), pd.DataFrame(columns=summary_columns)

    windows = create_aligned_windows(
        data,
        events,
        date_col=date_col,
        value_col=value_col,
        station_col=station_col,
        days_before=days_before,
        days_after=days_after,
        min_baseline_days=min_baseline_days,
    )

    event_results = []

    for event_id, group in windows.groupby("event_id", sort=False):
        group = group.sort_values("date")

        event_start = group["event_start"].iloc[0]
        event_end = group["event_end"].iloc[0]
        baseline = group["baseline"].iloc[0]

        during = group.loc[
            (group["period"] == "During") & group["value"].notna()
        ]

        # Skip episodes without a measured PM2.5 value during the episode.
        if during.empty:
            continue

        peak = during.loc[during["value"].idxmax()]
        peak_pm25 = peak["value"]
        peak_increase = peak_pm25 - baseline
        days_to_peak = int(peak["relative_day_start"])

        post = group.loc[group["date"] > event_end].sort_values("date")
        recovery_date = pd.NaT
        days_to_recover = float("nan")
        recovery_limit = baseline + recovery_tolerance

        for i in range(len(post) - recovery_consecutive_days + 1):
            recovery_run = post.iloc[i : i + recovery_consecutive_days]

            consecutive_dates = (
                recovery_run["date"]
                .diff()
                .dropna()
                .eq(pd.Timedelta(days=1))
                .all()
            )
            readings_available = recovery_run["value"].notna().all()
            at_or_below_baseline = (
                recovery_run["value"] <= recovery_limit
            ).all()

            if consecutive_dates and readings_available and at_or_below_baseline:
                recovery_date = recovery_run["date"].iloc[0]
                days_to_recover = (recovery_date - event_end).days
                break

        # Append once per episode, after the recovery-day search.
        event_results.append(
            {
                "event_id": event_id,
                "station_id": group["station"].iloc[0],
                "event_start": event_start,
                "event_end": event_end,
                "baseline_pm25": baseline,
                "peak_pm25": peak_pm25,
                "peak_increase_pm25": peak_increase,
                "days_to_peak": days_to_peak,
                "recovery_date": recovery_date,
                "days_to_recover": days_to_recover,
            }
        )

    event_summary = pd.DataFrame.from_records(
        event_results,
        columns=summary_columns,
    )

    if event_summary["event_id"].duplicated().any():
        raise RuntimeError("Expected one summary row per event_id.")

    return events, windows, event_summary


def analysis_main(data_path: str | Path = "data/clean/final_data.csv") -> None:
    """Run both analyses on the project's prepared dataset and print results."""
    df = pd.read_csv(data_path)

    distance_summary, paired = summarize_distance_groups(df)
    events, windows, event_summary = analyze_proximity_events(df)

    print("PM2.5 by distance to nearest active fire:")
    print(distance_summary.round(2).to_string(index=False))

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
            "Share where near readings were higher:",
            round((paired["near_minus_far_pm25"] > 0).mean(), 3),
        )

    print(f"\nProximity episodes found: {events['event_id'].nunique()}")
    print(f"Episodes with usable windows: {windows['event_id'].nunique()}")
    print("Episodes with PM2.5 readings during them:", len(event_summary))

    if not event_summary.empty:
        metrics = [
            "baseline_pm25",
            "peak_pm25",
            "peak_increase_pm25",
            "days_to_peak",
            "days_to_recover",
        ]
        print("\nEpisode-level summary:")
        print(event_summary[metrics].describe().round(2))

        recovered = event_summary["days_to_recover"].notna()
        print(
            "\nRecovered within the post-episode window:",
            f"{recovered.sum()} of {len(event_summary)} episodes",
        )
        if recovered.any():
            median_recovery = event_summary.loc[
                recovered, "days_to_recover"
            ].median()
            print(f"Median days to recovery: {median_recovery:.1f}")


if __name__ == "__main__":
    analysis_main()