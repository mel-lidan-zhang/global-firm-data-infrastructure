"""Charts for the ownership analysis notebook.

Every chart carries the same footnote, so an exported image cannot be
mistaken for a result on real firms.
"""

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath
import numpy as np
import pandas as pd

import ownership_metrics as om


NOTE = "Synthetic data. The chart illustrates the method; it is not a finding about real firms."

# Colors
SURFACE = "#ffffff"
INK = "#191919"        # titles, values
MUTED = "#666666"      # axis text, subtitles
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BLUE = "#257de0"       # first series
ORANGE = "#f47230"     # second series
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "text.color": INK,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": MUTED,
    "axes.linewidth": 0.75,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "figure.dpi": 100,
    "savefig.dpi": 200,
})


#-----------------------------------------
# SHARED PIECES
#-----------------------------------------

def new_figure(title, subtitle, width=8.0, height=4.5):
    """Empty figure with title, subtitle and the synthetic-data footnote."""
    fig = plt.figure(figsize=(width, height))
    fig.text(0.02, 1 - 0.20 / height, title, fontsize=12.5, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.50 / height, subtitle, fontsize=9.5, color=MUTED, va="top")
    fig.text(0.02, 0.12 / height, NOTE, fontsize=7.5, color=MUTED, va="bottom")
    return fig


def add_axes(fig, left, bottom, right, top):
    """Axes placed by margins in inches, so text never overlaps the plot."""
    width, height = fig.get_size_inches()
    ax = fig.add_axes([left / width, bottom / height, (width - left - right) / width, (height - bottom - top) / height])
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    return ax


def rounded_bar(ax, start, end, low, high, color, horizontal=True, radius_points=3):
    """A bar that is square at the baseline and rounded at the data end.

    Call it after the axis limits are set: the corner radius is converted
    from points to data units.
    """
    pixels = radius_points * ax.figure.dpi / 72
    origin, corner = ax.transData.inverted().transform([(0, 0), (pixels, pixels)])
    rx, ry = abs(corner[0] - origin[0]), abs(corner[1] - origin[1])
    M, L, C = MplPath.MOVETO, MplPath.LINETO, MplPath.CURVE3
    if horizontal:      # bar runs along x from start to end, between y = low and y = high
        rx, ry = min(rx, abs(end - start)), min(ry, (high - low) / 2)
        points = [(start, low), (end - rx, low), (end, low), (end, low + ry), (end, high - ry), (end, high), (end - rx, high), (start, high), (start, low)]
    else:               # column runs along y from start to end, between x = low and x = high
        rx, ry = min(rx, (high - low) / 2), min(ry, abs(end - start))
        points = [(low, start), (low, end - ry), (low, end), (low + rx, end), (high - rx, end), (high, end), (high, end - ry), (high, start), (low, start)]
    codes = [M, L, C, C, L, C, C, L, MplPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MplPath(points, codes), facecolor=color, edgecolor="none", zorder=2))


def save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)


def nice_name(std_name, country=None):
    """'demo group 03 holdings' -> 'Demo Group 03 Holdings (XA)'."""
    name = std_name.title()
    return f"{name} ({country})" if country else name


#-----------------------------------------
# 1. DATA QUALITY AND COVERAGE
#-----------------------------------------

def coverage_funnels(qa):
    """Three funnels: where rows are lost between the inputs and the panel."""
    value = qa.set_index("check")["value"]
    n_valid_scope = value["rows in input"] - value["rows dropped: reporting scope not valid"]
    panels = [
        ("Financial rows", [
            ("In the input", value["rows in input"]),
            ("Valid reporting scope", n_valid_scope),
            ("Profit and assets present", value["rows in panel (firm-years)"]),
        ]),
        ("Ownership links", [
            ("In the input", value["links in input"]),
            ("Subsidiary has a master ID", value["links with subsidiary matched to a master ID"]),
            ("Parent also has a master ID", value["links with both matched"]),
        ]),
        ("Firm-years in the panel", [
            ("All", value["rows in panel (firm-years)"]),
            ("With a recorded parent", value["firm-years with a recorded parent"]),
            ("Parent has a master ID", value["firm-years with parent matched to a master ID"]),
            ("Parent has financials that year", value["firm-years with parent financials"]),
        ]),
    ]
    fig = new_figure(
        "Where rows are lost",
        "Share of rows that pass each step, as a percentage of the first row of each block",
        height=4.9,
    )
    ax = add_axes(fig, left=2.6, bottom=0.55, right=0.5, top=0.95)
    n_rows = sum(len(steps) for _, steps in panels) + len(panels) - 1
    ax.set_xlim(0, 100)
    ax.set_ylim(n_rows - 0.4, -0.9)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.set_yticks([])
    ax.xaxis.grid(True, color=GRID, linewidth=0.75)
    ax.set_axisbelow(True)

    y = 0
    for heading, steps in panels:
        ax.text(-2, y - 0.62, heading, ha="right", va="center", fontweight="bold", fontsize=9, transform=ax.transData)
        first = steps[0][1]
        for label, count in steps:
            share = 100 * count / first
            rounded_bar(ax, 0, share, y - 0.3, y + 0.3, BLUE)
            ax.text(-2, y, f"{label}  ({count:,})", ha="right", va="center", color=MUTED)
            inside = share > 88
            ax.text(share - 1.5 if inside else share + 1.5, y, f"{share:.0f}%", ha="right" if inside else "left",
                    va="center", color=SURFACE if inside else INK, fontweight="bold")
            y += 1
        y += 1
    return fig


#-----------------------------------------
# 2. CONCENTRATION
#-----------------------------------------

def top_share_histogram(concentration):
    """Distribution of the largest owner's stake, with the control threshold."""
    shares = 100 * concentration["top_share"]
    edges = np.arange(0, 101, 10)
    # right-closed bins: a stake of exactly 50% falls in the 40-50% column, below the threshold
    counts = pd.cut(shares, edges, right=True).value_counts(sort=False).to_numpy()

    fig = new_figure(
        "How large is the largest owner's stake?",
        f"Number of subsidiary-years by stake of the largest recorded owner (n = {len(shares):,})",
    )
    ax = add_axes(fig, left=0.65, bottom=0.85, right=0.3, top=0.95)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, counts.max() * 1.18)
    ax.set_xticks(edges, [f"{e}%" for e in edges])
    ax.yaxis.grid(True, color=GRID, linewidth=0.75)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", pad=6)
    ax.set_xlabel("Stake of the largest owner")
    ax.set_ylabel("Subsidiary-years")
    for left, count in zip(edges[:-1], counts):
        if count > 0:
            rounded_bar(ax, 0, count, left + 3.4, left + 6.6, BLUE, horizontal=False)
            ax.text(left + 5, count + counts.max() * 0.02, f"{count}", ha="center", va="bottom", color=INK)

    threshold = 100 * om.CONTROL_THRESHOLD
    ax.axvline(threshold, color=MUTED, linewidth=1.1, linestyle=(0, (4, 3)), zorder=1)
    n_majority = int(concentration["has_majority_owner"].sum())
    ax.text(threshold - 1.5, counts.max() * 1.11, f"Control threshold: above {threshold:.0f}%", color=MUTED, va="center", ha="right")
    ax.text(threshold - 1.5, counts.max() * 1.02,
            f"{n_majority:,} subsidiary-years ({n_majority / len(shares):.0%})\nare to the right: they have a majority owner",
            color=INK, va="top", ha="right", linespacing=1.4)
    return fig


#-----------------------------------------
# 3. GROUPS
#-----------------------------------------

def group_size_bars(groups, year, min_controlled=2):
    """Firms controlled by each ultimate owner: in the owner's country and abroad."""
    data = groups[(groups["year"] == year) & (groups["n_controlled"] >= min_controlled)].copy()
    data["n_home"] = data["n_controlled"] - data["n_foreign"]
    data = data.sort_values(["n_controlled", "ultimate_owner_name"], ascending=[False, True]).reset_index(drop=True)

    height = 1.75 + 0.27 * len(data)
    fig = new_figure(
        f"Group size and foreign presence, {year}",
        f"Firms controlled by each ultimate owner with at least {min_controlled} controlled firms",
        height=height,
    )
    ax = add_axes(fig, left=2.35, bottom=0.75, right=0.4, top=1.15)
    ax.set_xlim(0, data["n_controlled"].max() * 1.08)
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.set_yticks(range(len(data)), [nice_name(n, c) for n, c in zip(data["ultimate_owner_name"], data["ultimate_owner_country"])])
    ax.xaxis.grid(True, color=GRID, linewidth=0.75)
    ax.set_axisbelow(True)
    ax.set_xlabel("Controlled firms")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    gap = data["n_controlled"].max() * 0.004      # white gap between the two segments
    for y, row in data.iterrows():
        if row["n_foreign"] == 0:
            rounded_bar(ax, 0, row["n_home"], y - 0.3, y + 0.3, BLUE)
        else:
            if row["n_home"] > 0:
                ax.barh(y, row["n_home"] - gap, height=0.6, color=BLUE, zorder=2)
            rounded_bar(ax, row["n_home"] + gap * (row["n_home"] > 0), row["n_controlled"], y - 0.3, y + 0.3, ORANGE)
        ax.text(row["n_controlled"] + data["n_controlled"].max() * 0.012, y, f"{row['n_controlled']}", va="center", color=INK)

    # legend: a colored mark next to dark text
    for x, color, label in [(0.0, BLUE, "In the owner's country"), (0.32, ORANGE, "In another country")]:
        ax.plot([x + 0.012], [1.045], marker="s", markersize=7, color=color, transform=ax.transAxes, clip_on=False)
        ax.text(x + 0.035, 1.045, label, transform=ax.transAxes, va="center", color=INK)
    return fig


def group_tree(links, panel, owner_name, year):
    """The control chain of one group: majority links from the ultimate owner down."""
    majority = om.majority_links(links[links["year"] == year])
    children = {}
    for row in majority.itertuples():
        children.setdefault(row.parent_name_std, []).append((row.subsidiary_name_std, row.subsidiary_country, row.ownership_share))
    owner_country = links.loc[links["parent_name_std"] == owner_name, "parent_country"].iloc[0]

    # place the firms: leaves get the next free column, a parent sits above the middle of its children
    position, edges, next_column = {}, [], [0]
    def place(name, country, depth):
        kids = sorted(children.get(name, []))
        if not kids:
            x = next_column[0]
            next_column[0] += 1
        else:
            xs = []
            for kid, kid_country, share in kids:
                xs.append(place(kid, kid_country, depth + 1))
                edges.append((name, kid, share))
            x = sum(xs) / len(xs)
        position[name] = (x, depth, country)
        return x
    place(owner_name, owner_country, 0)

    n_columns, depth_max = next_column[0], max(d for _, d, _ in position.values())
    fig = new_figure(
        f"Control chain of {nice_name(owner_name, owner_country)}, {year}",
        "Majority links only. Percentages are the stake held by the firm above.",
        width=max(8.0, 0.78 * n_columns + 0.8), height=1.9 + 1.25 * depth_max,
    )
    ax = add_axes(fig, left=0.3, bottom=0.55, right=0.3, top=1.25)
    ax.set_xlim(-0.6, n_columns - 0.4)
    ax.set_ylim(depth_max + 0.45, -0.3)
    ax.axis("off")
    for parent, kid, share in edges:
        (x0, y0, _), (x1, y1, _) = position[parent], position[kid]
        ax.plot([x0, x1], [y0, y1], color=AXIS, linewidth=1.1, zorder=1)
        ax.text(x0 + 0.62 * (x1 - x0), y0 + 0.62 * (y1 - y0), f"{share:.0%}", fontsize=7.5, color=MUTED, ha="center", va="center",
                bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.2}, zorder=2)
    for name, (x, y, country) in position.items():
        color = BLUE if country == owner_country else ORANGE
        ax.plot([x], [y], marker="o", markersize=9, color=color, markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=3)
        label = name.title().replace("Demo ", "").replace(" Holdings", "")
        ax.text(x, y + 0.14, f"{label}\n{country}", ha="center", va="top", fontsize=8, color=INK, linespacing=1.25,
                bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.0}, zorder=2.5)

    for x, color, label in [(0.0, BLUE, f"In the owner's country ({owner_country})"), (0.34, ORANGE, "In another country")]:
        ax.plot([x + 0.012], [1.09], marker="o", markersize=8, color=color, transform=ax.transAxes, clip_on=False)
        ax.text(x + 0.03, 1.09, label, transform=ax.transAxes, va="center", color=INK)
    return fig


#-----------------------------------------
# 4. COUNTRY AND SECTOR STRUCTURE
#-----------------------------------------

def structure_heatmaps(country_table, sector_table, year):
    """Two matrices: where ultimate owners and their controlled firms are located, and in which sectors."""
    fig = new_figure(
        f"Who controls firms where, {year}",
        "Number of controlled firms, by ultimate owner (rows) and controlled firm (columns)",
        width=9.6, height=5.0,
    )
    cmap = LinearSegmentedColormap.from_list("blue_ramp", BLUE_RAMP)
    vmax = max(country_table.to_numpy().max(), sector_table.to_numpy().max())
    specs = [
        (country_table, "Country", add_axes(fig, left=0.85, bottom=1.3, right=5.45, top=0.85)),
        (sector_table, "Sector", add_axes(fig, left=5.55, bottom=1.3, right=0.75, top=0.85)),
    ]
    for table, what, ax in specs:
        n_rows, n_cols = table.shape
        ax.set_xlim(0, n_cols)
        ax.set_ylim(n_rows, 0)
        ax.spines["bottom"].set_visible(False)
        ax.set_xticks(np.arange(n_cols) + 0.5, table.columns, rotation=0 if what == "Country" else 25,
                      ha="center" if what == "Country" else "right", rotation_mode="anchor")
        ax.set_yticks(np.arange(n_rows) + 0.5, table.index)
        ax.set_xlabel(f"{what} of the controlled firm", labelpad=8 if what == "Country" else 2)
        ax.set_ylabel(f"{what} of the ultimate owner")
        for i in range(n_rows):
            for j in range(n_cols):
                count = int(table.iat[i, j])
                shade = cmap(count / vmax) if count > 0 else "#f6f6f6"
                # a 2-point white gap separates the cells
                ax.add_patch(plt.Rectangle((j + 0.03, i + 0.03), 0.94, 0.94, facecolor=shade, edgecolor="none"))
                if count > 0:
                    ax.text(j + 0.5, i + 0.5, f"{count}", ha="center", va="center",
                            color=SURFACE if count / vmax > 0.45 else INK, fontsize=9)
    return fig


#-----------------------------------------
# 5. FOREIGN VS DOMESTIC
#-----------------------------------------

def status_strips(firms, seed=0):
    """Every firm as a dot, by ownership status, for two ratios. The black bar is the median."""
    measures = [("return_on_assets", "Return on assets (profit / assets)"), ("effective_tax_rate", "Effective tax rate (tax / profit)")]
    fig = new_figure(
        "Do firms differ by who controls them?",
        "One dot per firm. Black bar and number: median of the group. Financials were generated independently of ownership.",
        width=9.6, height=4.3,
    )
    rng = np.random.default_rng(seed)
    axes = [add_axes(fig, left=1.45, bottom=0.85, right=4.95, top=1.0), add_axes(fig, left=5.25, bottom=0.85, right=1.15, top=1.0)]
    for ax, (column, label) in zip(axes, measures):
        values = 100 * firms[column]
        low, high = np.floor(values.min() / 5) * 5, np.ceil(values.max() / 5) * 5
        ax.set_xlim(low, high)
        ax.set_ylim(len(om.STATUS_ORDER) - 0.5, -0.5)
        ax.xaxis.grid(True, color=GRID, linewidth=0.75)
        ax.set_axisbelow(True)
        ax.set_xlabel(label)
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
        for y, status in enumerate(om.STATUS_ORDER):
            group = values[firms["status"] == status].dropna()
            jitter = rng.uniform(-0.24, 0.24, len(group))
            ax.plot(group, y + jitter, linestyle="none", marker="o", markersize=5.5, color=BLUE, alpha=0.55,
                    markeredgecolor=SURFACE, markeredgewidth=0.8, zorder=2)
            median = group.median()
            ax.plot([median, median], [y - 0.36, y + 0.36], color=INK, linewidth=2, solid_capstyle="round", zorder=3)
            ax.text(1.02, y, f"{median:.1f}%", transform=ax.get_yaxis_transform(), va="center", color=INK, fontweight="bold")
        if ax is axes[0]:
            counts = firms["status"].value_counts()
            ax.set_yticks(range(len(om.STATUS_ORDER)), [f"{s}\n(n = {counts.get(s, 0)})" for s in om.STATUS_ORDER])
        else:
            ax.set_yticks([])
    return fig
