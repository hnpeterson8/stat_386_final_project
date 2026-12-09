import streamlit as st
import time
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from stat_386_final_project.visualization import (
    plot_distribution,
    plot_activity_over_time,
    plot_binned_relationship,
    plot_group_differences,
    find_exposure_onsets,
    create_aligned_windows,
    plot_multiple_event_trends
)

df = pd.read_csv("data/clean/final_data.csv")
df["date_local"] = pd.to_datetime(df["date_local"])

num = st.slider(2,1,7)
@st.cache_data(ttl = 10)
def square_data(num):
    time.sleep(2)
    return num**2

st.text(square_data(num))
st.text("Hello")

fig, axes = plot_activity_over_time(
    df,
    date_col="date_local",
    value_col="pm25",
    activity_col="fires_within_100km",
    frequency="MS",
    ylabel="Mean PM2.5 (µg/m³)",
    activity_label="Mean Nearby Fire Count"
)

axes[0].set_title("Monthly PM2.5 Concentrations")
axes[1].set_title("Monthly Nearby Wildfire Activity")

fig.tight_layout()
st.pyplot(fig)

# identifying wildfire events
events = find_exposure_onsets(
    df,
    date_col="date_local",
    station_col="station_id",
    distance_col="nearest_fire_km",
    threshold=25,
    clean_days=14
)

# preparing event windows
windows = create_aligned_windows(
    df,
    events,
    date_col="date_local",
    value_col="pm25",
    station_col="station_id",
    days_before=14,
    days_after=30,
    min_baseline_days=7
)

fig, ax = plot_multiple_event_trends(
    windows,
    align="start",
    baseline_adjusted=False,
    show_individual=False,
    min_events=30,
    days_before=14,
    days_after=30,
    ylabel="Mean PM2.5 (µg/m³)"
)

ax.set_title("Daily PM2.5 Relative to Event Start")
st.pyplot(fig)

fig, ax = plot_multiple_event_trends(
    windows,
    align="end",
    baseline_adjusted=True,
    show_individual=False,
    min_events=30,
    days_before=14,
    days_after=30,
    ylabel="Change in PM2.5 (µg/m³)"
)

ax.set_title("PM2.5 Changes Relative to Event End")
st.pyplot(fig)