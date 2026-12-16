from .visualization import (
    plot_activity_over_time,
    plot_binned_relationship,
    plot_group_differences,
    find_exposure_onsets,
    create_aligned_windows,
    plot_multiple_event_trends,
    plot_boxplot
)

from .analysis import (
    summarize_distance_groups,
    analyze_proximity_events,
    analysis_main
)

from .clean import(
    clean_aqs_daily,
    pivot_aqs_wide,
    clean_and_merge_air,
    clean_fires,
    haversine_km,
    add_fire_metrics,
    build_final_dataset
)

def main() -> None:
    print("Hello from stat-386-final-project!")



