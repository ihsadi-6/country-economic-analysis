"""Consistent, readable chart styling for every figure in the project."""
import matplotlib

matplotlib.use("Agg")  # write files, never open windows
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"   # categorical slots 1-3
RED, GRAY = "#ec4647", "#9a9a9a"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = [BLUE, ORANGE, AQUA]
DIVERGING = LinearSegmentedColormap.from_list("div", [BLUE, "#f0f0f0", RED])

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.labelcolor": TEXT_2,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "text.color": TEXT,
    "legend.frameon": False,
})


def note(ax, text):
    """Small caption under a chart (data source, caveats)."""
    ax.annotate(text, xy=(0, -0.16), xycoords="axes fraction", fontsize=8,
                color=TEXT_2, va="top")
