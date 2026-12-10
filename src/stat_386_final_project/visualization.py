import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


# histogram
def plot_boxplot(df, value_col, xlabel=None, show_outliers=True):
    """
    Create a horizontal boxplot of a numerical variable.

    Parameters:
        df (pd.DataFrame): Input dataset.
        value_col (str): Name of the numerical column.
        xlabel (str, optional): Label for the x-axis.
        show_outliers (bool): Whether to display outliers.

    Returns:
        tuple: Matplotlib figure and axes.
    """

    data = df[value_col].dropna()

    if data.empty:
        raise ValueError("No valid observations to plot.")

    fig, ax = plt.subplots(figsize=(10, 3))

    ax.boxplot(
        data,
        vert=False,
        showfliers=show_outliers,
        flierprops={
            "marker": "o",
            "markersize": 3,
            "alpha": 0.3
        }
    )

    ax.set_xlabel(xlabel or value_col)
    ax.set_yticks([])

    fig.tight_layout()

    return fig, ax


# scatterplot
def plot_relationship(df, x, y, alpha=0.3):
    """
    Visualize the relationship between two numerical variables.
    """
    fig, ax = plt.subplots(figsize=(8, 5))

    sns.scatterplot(data=df, x=x, y=y, alpha=alpha, ax=ax)

    ax.set_xlabel(x)
    ax.set_ylabel(y)
    ax.set_title(f"Relationship Between {x} and {y}")

    return fig, ax


def plot_activity_over_time(
    df,
    date_col,
    value_col,
    activity_col,
    frequency="MS",
    ylabel=None,
    activity_label=None,
):
    """
    Plot period means of outcome and activity on aligned axes.
    Each nonmissing row has equal weight, and activity is not a unique event count.
    """
    data = df[[date_col, value_col, activity_col]].copy()
    data[date_col] = pd.to_datetime(data[date_col])
    summary = (
        data.set_index(date_col)[[value_col, activity_col]].resample(frequency).mean()
    )
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=(11, 6))
    axes[0].plot(summary.index, summary[value_col])
    axes[1].plot(summary.index, summary[activity_col])
    axes[0].set_ylabel(ylabel or value_col)
    axes[1].set_ylabel(activity_label or activity_col)
    axes[1].set_xlabel("Date")
    fig.autofmt_xdate()
    fig.tight_layout()
    return fig, axes


def plot_binned_relationship(df, x_col, value_col, bins, min_count=1, ylabel=None):
    """
    Plot mean and median outcome within left-closed exposure bins.
    bins: increasing bin edges; use float('inf') for an open upper bin.
    min_count: minimum paired observations to display a bin.
    """
    data = df[[x_col, value_col]].dropna().copy()
    data["bin"] = pd.cut(data[x_col], bins=bins, right=False)
    summary = data.groupby("bin", observed=False)[value_col].agg(
        ["mean", "median", "count"]
    )
    summary = summary[summary["count"] >= min_count]
    if summary.empty:
        raise ValueError("No bins meet minimum count")
    fig, ax = plt.subplots(figsize=(10, 5))
    positions = range(len(summary))
    ax.plot(positions, summary["mean"], marker="o", label="Mean")
    ax.plot(positions, summary["median"], marker="s", label="Median")
    ax.set_xticks(list(positions))
    ax.set_xticklabels(
        [f"{b}\n(n={n:,})" for b, n in zip(summary.index, summary["count"])]
    )
    ax.set(xlabel=x_col, ylabel=ylabel or value_col)
    ax.legend()
    fig.tight_layout()
    return fig, ax


def plot_group_differences(
    df, group_col, exposure_col, value_col, min_count=30, ylabel=None
):
    """
    Plot exposed minus unexposed group means for Boolean exposure.
    Both categories need min_count nonmissing outcomes; comparisons unadjusted.
    """
    data = df[[group_col, exposure_col, value_col]].dropna()
    if not data[exposure_col].isin([True, False]).all():
        raise ValueError("Exposure must be Boolean or 0/1")
    means = (
        data.groupby([group_col, exposure_col])[value_col]
        .mean()
        .unstack()
        .reindex(columns=[False, True])
    )
    counts = (
        data.groupby([group_col, exposure_col])[value_col]
        .count()
        .unstack()
        .reindex(columns=[False, True])
    )
    valid = counts.ge(min_count).all(axis=1)
    diff = (means[True] - means[False])[valid].sort_values()
    if diff.empty:
        raise ValueError("No groups have enough observations in both categories")
    fig, ax = plt.subplots(figsize=(9, max(4, 0.4 * len(diff))))
    labels = [
        f"{g} ({int(counts.loc[g, False])}/{int(counts.loc[g, True])})"
        for g in diff.index
    ]
    ax.barh(labels, diff.values)
    ax.axvline(0, linestyle="--", color="gray")
    ax.set(
        xlabel=ylabel or f"Difference in mean {value_col} (exposed - unexposed)",
        ylabel=f"{group_col} (n unexposed/exposed)",
    )
    fig.tight_layout()
    return fig, ax


def find_exposure_onsets(
    df, date_col, station_col, distance_col, threshold=25, clean_days=14
):
    """
    Return complete proximity episodes after consecutive known clean days.
    End is the last exposed day before a known unexposed day. Episodes
    interrupted by missing distance or the dataset boundary are excluded.
    """
    if threshold < 0 or clean_days < 1:
        raise ValueError("Invalid threshold or clean_days")
    data = (
        df[[date_col, station_col, distance_col]]
        .dropna(subset=[date_col, station_col])
        .copy()
    )
    data[date_col] = pd.to_datetime(data[date_col]).dt.normalize()
    if data.duplicated([station_col, date_col]).any():
        raise ValueError("Expected one row per station-day")
    records = []
    for station, group in data.groupby(station_col):
        distance = group.set_index(date_col)[distance_col].sort_index().asfreq("D")
        exposed = distance.le(threshold) & distance.notna()
        clear = distance.gt(threshold) & distance.notna()
        prior = clear.shift(1).rolling(clean_days, min_periods=clean_days).sum()
        for i in range(len(distance)):
            if not (exposed.iloc[i] and prior.iloc[i] == clean_days):
                continue
            j = i
            while j + 1 < len(distance) and exposed.iloc[j + 1]:
                j += 1
            if j + 1 == len(distance) or not clear.iloc[j + 1]:
                continue
            records.append(
                {
                    "event_id": len(records) + 1,
                    station_col: station,
                    "event_start": distance.index[i],
                    "event_end": distance.index[j],
                }
            )
    return pd.DataFrame(
        records, columns=["event_id", station_col, "event_start", "event_end"]
    )


def create_aligned_windows(
    df,
    events,
    date_col,
    value_col,
    station_col,
    event_id_col="event_id",
    start_col="event_start",
    days_before=14,
    days_after=30,
    min_baseline_days=7,
    end_col="event_end",
):
    """
    Create daily windows from pre-start through post-end, preserving gaps.
    Each event-station gets its own pre-event baseline. Event IDs may repeat
    across stations if their dates agree. Post-event exposure is not excluded.
    """
    if not 1 <= min_baseline_days <= days_before or days_after < 0:
        raise ValueError("Invalid window settings")
    data = df[[station_col, date_col, value_col]].copy()
    data[date_col] = pd.to_datetime(data[date_col]).dt.normalize()
    daily = {
        s: g.groupby(date_col)[value_col].mean() for s, g in data.groupby(station_col)
    }
    ev = events[[event_id_col, station_col, start_col, end_col]].dropna().copy()
    for col in [start_col, end_col]:
        ev[col] = pd.to_datetime(ev[col]).dt.normalize()
    if (ev[end_col] < ev[start_col]).any() or ev.duplicated(
        [event_id_col, station_col]
    ).any():
        raise ValueError("Invalid event dates or duplicate assignments")
    if ev.groupby(event_id_col)[[start_col, end_col]].nunique().gt(1).any().any():
        raise ValueError("Each event must have common start and end dates")
    frames = []
    for event, station, start, end in ev.itertuples(index=False, name=None):
        if station not in daily:
            continue
        dates = pd.date_range(
            start - pd.Timedelta(days=days_before), end + pd.Timedelta(days=days_after)
        )
        values = daily[station].reindex(dates)
        pre = values[dates < start]
        if pre.count() < min_baseline_days or not values[dates >= start].notna().any():
            continue
        n = (end - start).days
        t = (dates - start).days
        frames.append(
            pd.DataFrame(
                {
                    "event_id": event,
                    "station": station,
                    "date": dates,
                    "event_start": start,
                    "event_end": end,
                    "relative_day": t,
                    "relative_day_start": t,
                    "relative_day_end": (dates - end).days,
                    "event_duration": n + 1,
                    "N": n,
                    "period": [
                        "Before" if d < 0 else "During" if d <= n else "After"
                        for d in t
                    ],
                    "value": values.to_numpy(),
                    "baseline": pre.mean(),
                    "change": values.to_numpy() - pre.mean(),
                }
            )
        )
    if not frames:
        raise ValueError("No eligible event windows")
    return pd.concat(frames, ignore_index=True)


def plot_multiple_event_trends(
    windows,
    baseline_adjusted=True,
    show_individual=True,
    min_events=1,
    ylabel=None,
    align="start",
    days_before=14,
    days_after=30,
):
    """
    Plot equally weighted event means and daily event counts, aligned by start or end.
    """
    if (
        align not in ["start", "end"]
        or min_events < 1
        or min(days_before, days_after) < 0
    ):
        raise ValueError("Invalid plotting settings")
    day = "relative_day_start" if align == "start" else "relative_day_end"
    col = "change" if baseline_adjusted else "value"
    curves = (
        windows.groupby([day, "event_id"])[col]
        .mean()
        .unstack()
        .reindex(range(-days_before, days_after + 1))
    )
    counts = curves.count(axis=1)
    average = curves.mean(axis=1).where(counts >= min_events)
    if average.isna().all():
        raise ValueError("No days meet min_events")
    fig, (ax, count_ax) = plt.subplots(
        2, 1, sharex=True, figsize=(10, 6), gridspec_kw={"height_ratios": [3, 1]}
    )
    if show_individual:
        for event in curves:
            ax.plot(curves.index, curves[event], color="gray", alpha=0.15)
    ax.plot(average.index, average, linewidth=2.5, label="Mean across events")
    ax.axvline(0, color="red", linestyle="--", label=f"Event {align}")
    if baseline_adjusted:
        ax.axhline(0, color="gray", linestyle=":", label="Pre-event baseline")
    else:
        base = (
            windows[["event_id", "station", "baseline"]]
            .drop_duplicates()
            .groupby("event_id")["baseline"]
            .mean()
            .mean()
        )
        ax.axhline(
            base,
            color="gray",
            linestyle=":",
            label="Mean pre-event baseline (all included events)",
        )
    ax.set_ylabel(
        ylabel or ("Change from baseline" if baseline_adjusted else "Daily mean")
    )
    ax.legend()
    count_ax.plot(counts.index, counts)
    count_ax.set(ylabel="Events (n)", xlabel=f"Days relative to event {align}")
    count_ax.set_ylim(bottom=0)
    fig.tight_layout()
    return fig, ax
