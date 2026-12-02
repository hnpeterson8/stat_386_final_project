import matplotlib.pyplot as plt
import seaborn as sns


def plot_group_comparison(df, x, y):
    """
    Compare numerical measurements across groups.

    Parameters:
        df: Input pandas DataFrame.
        x: Column name for the grouping variable.
        y: Column name for the numerical variable.

    Returns:
        Matplotlib figure and axes.
    """
    fig, ax = plt.subplots(figsize=(8, 5))

    sns.boxplot(data=df, x=x, y=y, ax=ax)

    return fig, ax