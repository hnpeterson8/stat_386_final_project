import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import mpld3
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from stat_386_final_project.visualization import (
    create_aligned_windows,
    find_exposure_onsets,
    plot_activity_over_time,
    plot_multiple_event_trends,
)


@st.cache_data
def load_data():
    df = pd.read_csv("data/clean/final_data.csv")
    df["date_local"] = pd.to_datetime(df["date_local"])
    return df


df = load_data()

# --- 1. Monthly PM2.5 vs. Nearby Wildfire Activity ---
st.subheader("Monthly PM2.5 Concentrations vs. Monthly Nearby Wildfire Activity")
fig, axes = plot_activity_over_time(
    df,
    date_col="date_local",
    value_col="pm25",
    activity_col="fires_within_100km",
    frequency="MS",
    ylabel="Mean PM2.5 (µg/m³)",
    activity_label="Mean Nearby Fire Count",
)

# Set titles and layout BEFORE converting to mpld3 HTML
axes[0].set_title("Monthly PM2.5 Concentrations")
axes[1].set_title("Monthly Nearby Wildfire Activity")
fig.tight_layout()

# Loop over each subplot in the `axes` array (axes[0] and axes[1])
units = ["µg/m³", "fires"]
for ax, unit in zip(axes, units):
    for line in ax.get_lines():
        x_vals, y_vals = line.get_data()
        # Convert Matplotlib float dates into readable 'YYYY-MM' labels
        labels = [
            f"{mdates.num2date(x).strftime('%b %Y')}: {y:.2f} {unit}"
            for x, y in zip(x_vals, y_vals)
        ]
        tooltip = mpld3.plugins.PointLabelTooltip(line, labels=labels)
        mpld3.plugins.connect(fig, tooltip)

components.html(mpld3.fig_to_html(fig), height=550, scrolling=True)

# --- Identify Wildfire Events & Create Aligned Windows ---
events = find_exposure_onsets(
    df,
    date_col="date_local",
    station_col="station_id",
    distance_col="nearest_fire_km",
    threshold=25,
    clean_days=14,
)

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

# --- 2. Daily PM2.5 Relative to Event Start ---
st.subheader("Daily PM2.5 Relative to Event Start")
fig2, ax2 = plot_multiple_event_trends(
    windows,
    align="start",
    baseline_adjusted=False,
    show_individual=False,
    min_events=30,
    days_before=14,
    days_after=30,
    ylabel="Mean PM2.5 (µg/m³)",
)

ax2.set_title("Daily PM2.5 Relative to Event Start")
fig2.tight_layout()

for line in ax2.get_lines():
    x_vals, y_vals = line.get_data()
    # Skip vertical/horizontal reference lines (which only have 2 endpoints)
    if len(x_vals) > 2:
        labels = [
            f"Day {int(round(x))}: {y:.2f} µg/m³"
            for x, y in zip(x_vals, y_vals)
        ]
        tooltip = mpld3.plugins.PointLabelTooltip(line, labels=labels)
        mpld3.plugins.connect(fig2, tooltip)

components.html(mpld3.fig_to_html(fig2), height=450, scrolling=True)

# --- 3. PM2.5 Changes Relative to Event End ---
st.subheader("PM2.5 Changes Relative to Event End")
fig3, ax3 = plot_multiple_event_trends(
    windows,
    align="end",
    baseline_adjusted=True,
    show_individual=False,
    min_events=30,
    days_before=14,
    days_after=30,
    ylabel="Change in PM2.5 (µg/m³)",
)

ax3.set_title("PM2.5 Changes Relative to Event End")
fig3.tight_layout()

for line in ax3.get_lines():
    x_vals, y_vals = line.get_data()
    if len(x_vals) > 2:
        labels = [
            f"Day {int(round(x))}: {y:+.2f} µg/m³"
            for x, y in zip(x_vals, y_vals)
        ]
        tooltip = mpld3.plugins.PointLabelTooltip(line, labels=labels)
        mpld3.plugins.connect(fig3, tooltip)

components.html(mpld3.fig_to_html(fig3), height=450, scrolling=True)