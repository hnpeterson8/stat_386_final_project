import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from stat_386_final_project.visualization import (
    create_aligned_windows,
    find_exposure_onsets,
)

@st.cache_data
def load_data():
    df = pd.read_csv("data/clean/final_data.csv")
    df["date_local"] = pd.to_datetime(df["date_local"])
    return df

df = load_data()

# --- 1. Monthly PM2.5 vs. Nearby Wildfire Activity ---
st.subheader("Monthly PM2.5 Concentrations vs. Monthly Nearby Wildfire Activity")

monthly = (
    df.set_index("date_local")
    .resample("MS")
    .agg(pm25=("pm25", "mean"), fires=("fires_within_100km", "mean"))
    .reset_index()
)

fig1 = make_subplots(
    rows=2,
    cols=1,
    shared_xaxes=True,
    subplot_titles=(
        "Monthly PM2.5 Concentrations",
        "Monthly Nearby Wildfire Activity",
    ),
)

fig1.add_trace(
    go.Scatter(
        x=monthly["date_local"],
        y=monthly["pm25"],
        mode="lines+markers",
        name="Mean PM2.5 (µg/m³)",
        hovertemplate="<b>%{x|%b %Y}</b><br>Mean PM2.5: %{y:.2f} µg/m³<extra></extra>",
    ),
    row=1,
    col=1,
)

fig1.add_trace(
    go.Bar(
        x=monthly["date_local"],
        y=monthly["fires"],
        name="Mean Nearby Fire Count",
        marker_color="firebrick",
        hovertemplate="<b>%{x|%b %Y}</b><br>Mean Nearby Fires: %{y:.2f}<extra></extra>",
    ),
    row=2,
    col=1,
)

fig1.update_layout(height=550, showlegend=False, hovermode="x unified")
fig1.update_yaxes(title_text="Mean PM2.5 (µg/m³)", row=1, col=1)
fig1.update_yaxes(title_text="Mean Nearby Fire Count", row=2, col=1)
st.plotly_chart(fig1, use_container_width=True)

# --- Identify Events & Create Aligned Windows ---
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


def summarize_windows(windows_df, align="start", baseline_adjusted=False, min_events=30):
    day_col = "days_from_start" if align == "start" else "days_from_end"
    val_col = "value_adjusted" if baseline_adjusted else "value"

    if day_col not in windows_df.columns:
        day_col = [c for c in windows_df.columns if "day" in c or "rel" in c][0]
    if val_col not in windows_df.columns:
        val_col = "pm25" if "pm25" in windows_df.columns else "value"

    return (
        windows_df.groupby(day_col, as_index=False)
        .agg(mean_val=(val_col, "mean"), n_events=(val_col, "count"))
        .query("n_events >= @min_events")
    ), day_col


# --- 2. Daily PM2.5 Relative to Event Start ---
st.subheader("Daily PM2.5 Relative to Event Start")
start_df, start_col = summarize_windows(windows, align="start", baseline_adjusted=False)

fig2 = px.line(
    start_df,
    x=start_col,
    y="mean_val",
    markers=True,
    labels={start_col: "Days Relative to Event Start", "mean_val": "Mean PM2.5 (µg/m³)"},
    hover_data={start_col: True, "mean_val": ":.2f", "n_events": True},
)
fig2.add_vline(x=0, line_dash="dash", line_color="red", annotation_text="Fire Start")
fig2.update_layout(hovermode="x unified")
st.plotly_chart(fig2, use_container_width=True)

# --- 3. PM2.5 Changes Relative to Event End ---
st.subheader("PM2.5 Changes Relative to Event End")
end_df, end_col = summarize_windows(windows, align="end", baseline_adjusted=True)

fig3 = px.line(
    end_df,
    x=end_col,
    y="mean_val",
    markers=True,
    labels={end_col: "Days Relative to Event End", "mean_val": "Change in PM2.5 (µg/m³)"},
    hover_data={end_col: True, "mean_val": ":.2f", "n_events": True},
)
fig3.add_vline(x=0, line_dash="dash", line_color="green", annotation_text="Fire End")
fig3.add_hline(y=0, line_dash="dot", line_color="gray")
fig3.update_layout(hovermode="x unified")
st.plotly_chart(fig3, use_container_width=True)
