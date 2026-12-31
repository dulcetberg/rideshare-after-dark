"""Dark figures for the bergstromgis.com page, from the notebooks' saved results.

Run after notebooks 01-03:   ~/miniconda3/envs/geo/bin/python make_figures.py
Reads data/processed (trips parquet, nb02/nb03 tables) and data/ref/community_areas.geojson.
Writes figures/hero_dark.png (1200x630 card), hours_dark.png, per1k_dark.png, early_income_dark.png,
dumbbell_dark.png, extra_dark.png. An optional argument sends the output elsewhere.
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import polars as pl
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
PROC, REF = ROOT / "data" / "processed", ROOT / "data" / "ref"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "figures"
OUT.mkdir(parents=True, exist_ok=True)

CREDIT = "Brian Bergstrom  ·  December 2026  ·  bergstromgis.com"
SRC = "Data: City of Chicago rideshare trips, October 2026."

# bergstromgis.com brand tokens
BG, TEXT, SUB, MUTED, LAND = "#120D0B", "#F1E7D6", "#D8CAB4", "#B4A28C", "#2A201B"
ORANGE, BLUE, DIMBAR, NODATA = "#e76624", "#4a9ad6", "#4a3a30", "#2a201b"
RAMP = LinearSegmentedColormap.from_list("ramp", ["#3a1d10", "#7a3412", "#b8501a", ORANGE, "#f5a36a", "#fde0c2"])
HALO = [pe.withStroke(linewidth=3, foreground=BG)]
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TEXT, "axes.edgecolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": MUTED,
                     "axes.facecolor": BG, "figure.facecolor": BG})

areas = gpd.read_file(REF / "community_areas.geojson")
areas["area"] = areas["area_numbe"].astype(int)
areas["name"] = areas["community"].str.title().str.replace("Ohare", "O'Hare").str.replace("Mckinley", "McKinley")
areas = areas.to_crs(26971)
nb02 = pd.read_csv(PROC / "nb02_community_areas.csv")
nb03 = pd.read_csv(PROC / "nb03_by_pickup_area.csv")
NICE = {"South Lawndale": "Little Village", "Near North Side": "Near North", "Near West Side": "Near West"}


def footer(fig, source=SRC, y=0.02):
    fig.text(0.015, y + 0.035, source, fontsize=8, color=MUTED, ha="left", va="bottom")
    fig.text(0.015, y, CREDIT, fontsize=8, color=MUTED, ha="left", va="bottom")


def style_ax(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(DIMBAR); ax.spines["bottom"].set_color(DIMBAR)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=DIMBAR, lw=0.6, alpha=0.6); ax.set_axisbelow(True)


def choropleth(ax, values, bins, labels, title_legend, label_names=(), nodata_label="No data"):
    g = areas.merge(values, on="area", how="left")
    cmap = matplotlib.colors.ListedColormap([RAMP(x) for x in np.linspace(0.15, 1, len(bins) - 1)])
    norm = BoundaryNorm(bins, cmap.N)
    g[g["v"].isna()].plot(ax=ax, color=NODATA, edgecolor=BG, linewidth=0.6)
    g[g["v"].notna()].plot(ax=ax, column="v", cmap=cmap, norm=norm, edgecolor=BG, linewidth=0.6)
    for _, r in g[g["name"].isin(label_names)].iterrows():
        p = r.geometry.representative_point()
        ax.text(p.x, p.y, NICE.get(r["name"], r["name"]), fontsize=7.5, color=BG, ha="center", va="center",
                weight="bold", path_effects=[pe.withStroke(linewidth=2.5, foreground="#fde0c2")])  # extremes sit on the palest fill
    handles = [Patch(facecolor=cmap(i), edgecolor="none", label=labels[i]) for i in range(cmap.N)]
    handles.append(Patch(facecolor=NODATA, edgecolor=MUTED, linewidth=0.4, label=nodata_label))
    leg = ax.legend(handles=handles, title=title_legend, loc="lower left", frameon=False, fontsize=8,
                    title_fontsize=8.5, labelcolor=SUB)
    leg.get_title().set_color(SUB)
    ax.set_axis_off()


# ---------- 1. trips by hour ----------
def hours():
    t = pl.scan_parquet(PROC / "trips_2026-10.parquet")
    n_days = t.select(pl.col("day").n_unique()).collect().item()
    h = t.group_by("hour").agg(pl.len().alias("n")).sort("hour").collect().to_pandas()
    h["per_day"] = h["n"] / n_days
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.2)
    colors = [ORANGE if x < 5 else DIMBAR for x in h["hour"]]
    ax.bar(h["hour"], h["per_day"], color=colors, width=0.86)
    style_ax(ax)
    ax.set_xticks(range(24), ["12a", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11",
                              "12p", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11"], fontsize=8.5)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v/1000:.0f}k" if v else "0"))
    ax.set_ylabel("trips per day", fontsize=9)
    night = h[h["hour"] < 5]["per_day"].sum()
    ax.text(2, h.loc[h["hour"] == 0, "per_day"].iloc[0] + 1300, f"Midnight to 5 am\n{night:,.0f} rides a night",
            fontsize=9, color=ORANGE, ha="center", va="bottom")
    pk = h.loc[h["per_day"].idxmax()]
    hr = int(pk["hour"]); lab = f"{hr % 12 or 12} to {(hr + 1) % 12 or 12} pm"
    ax.text(pk["hour"], pk["per_day"] + 500, f"Busiest: {lab}, {pk['per_day']:,.0f}", fontsize=8.5, color=SUB, ha="center")
    fig.text(0.015, 0.93, "When Chicago takes an Uber or Lyft", fontsize=15, weight="bold", color=TEXT)
    fig.text(0.015, 0.865, "Average rideshare trips per day by the hour they started, October 2026", fontsize=9.5, color=SUB)
    footer(fig)
    fig.savefig(OUT / "hours_dark.png", dpi=150); plt.close(fig)


# ---------- 2. late-night pickups per 1,000 residents ----------
def per1k():
    v = nb02[["pickup_community_area", "night_per_1k"]].rename(columns={"pickup_community_area": "area", "night_per_1k": "v"})
    fig, ax = plt.subplots(figsize=(7, 9))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.08)
    bins = [0, 1.5, 3, 6, 12, 40]
    labels = ["under 1.5", "1.5 to 3", "3 to 6", "6 to 12", "12 or more"]
    top = nb02.nlargest(5, "night_per_1k")["name"].tolist()
    choropleth(ax, v, bins, labels, "Late-night pickups per night\nper 1,000 residents", top,
               nodata_label="O'Hare (airport, left out)")
    fig.text(0.03, 0.95, "Late-night rides start downtown and up the lakefront", fontsize=14, weight="bold", color=TEXT)
    fig.text(0.03, 0.92, "Rideshare pickups between midnight and 5 am, per 1,000 residents, airport trips left out",
             fontsize=9, color=SUB)
    footer(fig, SRC + " Population: ACS 2023.")
    fig.savefig(OUT / "per1k_dark.png", dpi=150); plt.close(fig)


# ---------- 3. early-shift share vs income ----------
def early_income():
    d = nb02[nb02["night_trips"] / 31 >= 30].copy()
    fig, ax = plt.subplots(figsize=(9, 6.2))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.83, bottom=0.17)
    ax.scatter(d["low_income_share"] * 100, d["early_share"] * 100, s=46, color=ORANGE, edgecolor=BG, linewidth=1.5, zorder=3)
    style_ax(ax); ax.grid(axis="x", color=DIMBAR, lw=0.6, alpha=0.6)
    lab = set(d.nlargest(5, "early_share")["name"]) | set(d.nlargest(4, "night_per_1k")["name"]) | {"Austin", "Englewood", "Fuller Park"}
    for _, r in d[d["name"].isin(lab)].iterrows():
        ax.annotate(NICE.get(r["name"], r["name"]), (r["low_income_share"] * 100, r["early_share"] * 100), xytext=(5, 4),
                    textcoords="offset points", fontsize=8, color=SUB, path_effects=HALO)
    ax.set_xlabel("households earning under $25,000 a year (%)", fontsize=9)
    ax.set_ylabel("late-night rides that start at 3 to 5 am (%)", fontsize=9)
    ax.set_ylim(0, 52)
    rho = d["low_income_share"].corr(d["early_share"], method="spearman")
    fig.text(0.015, 0.93, "Two night economies", fontsize=15, weight="bold", color=TEXT)
    fig.text(0.015, 0.875, "Each dot is a community area with at least 30 late-night pickups a night. "
             f"Rank correlation {rho:.2f}.", fontsize=9.5, color=SUB)
    footer(fig, SRC + " Income: ACS 2023.")
    fig.savefig(OUT / "early_income_dark.png", dpi=150); plt.close(fig)


# ---------- 4. dumbbell: rideshare vs transit by pickup area ----------
def dumbbell():
    worst = nb03.nlargest(8, "extra_min")
    busiest = nb03[~nb03["from"].isin(worst["from"])].nlargest(6, "rides")
    d = pd.concat([worst, busiest]).sort_values("transit_night")
    fig, ax = plt.subplots(figsize=(9, 7))
    fig.subplots_adjust(left=0.2, right=0.97, top=0.82, bottom=0.14)
    y = np.arange(len(d))
    ax.hlines(y, d["ride_min"], d["transit_night"], color=DIMBAR, lw=2.2, zorder=1)
    ax.scatter(d["transit_midday"], y, marker="|", s=140, color=MUTED, lw=2, zorder=2, label="Transit at noon")
    ax.scatter(d["ride_min"], y, s=70, color=ORANGE, edgecolor=BG, linewidth=1.5, zorder=3, label="Rideshare")
    ax.scatter(d["transit_night"], y, s=70, color=BLUE, edgecolor=BG, linewidth=1.5, zorder=3, label="Transit at 3 to 5 am")
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.text(r["transit_night"] + 2, yi, f"{r['transit_night']:.0f} min", va="center", fontsize=8, color=SUB)
        ax.text(r["ride_min"] - 2, yi, f"{r['ride_min']:.0f}", va="center", ha="right", fontsize=8, color=SUB)
    ax.set_yticks(y, [NICE.get(n, n) for n in d["from"]], fontsize=9, color=SUB)
    style_ax(ax); ax.grid(axis="y", visible=False); ax.grid(axis="x", color=DIMBAR, lw=0.6, alpha=0.6)
    ax.set_xlim(0, 95); ax.set_xlabel("minutes, average for the area's early-morning rides", fontsize=9)
    leg = ax.legend(loc="lower right", frameon=False, fontsize=8.5, labelcolor=SUB)
    fig.text(0.015, 0.93, "The same trip by CTA takes four to five times as long", fontsize=15, weight="bold", color=TEXT)
    fig.text(0.015, 0.875, "Weekday rides starting 3 to 5 am, by pickup area: the 8 with the biggest gap and the 6 busiest others",
             fontsize=9.5, color=SUB)
    footer(fig, SRC + " Transit: CTA, Pace and Metra schedules, routed with r5py.")
    fig.savefig(OUT / "dumbbell_dark.png", dpi=150); plt.close(fig)


# ---------- 5. extra minutes by transit, map ----------
def extra():
    v = nb03[["oa", "extra_min"]].rename(columns={"oa": "area", "extra_min": "v"})
    fig, ax = plt.subplots(figsize=(7, 9))
    fig.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.08)
    bins = [0, 35, 40, 45, 50, 70]
    labels = ["under 35", "35 to 40", "40 to 45", "45 to 50", "50 or more"]
    worst = nb03.nlargest(6, "extra_min")["from"].tolist()
    choropleth(ax, v, bins, labels, "Extra minutes by transit\n(3 to 5 am, weekdays)", worst,
               nodata_label="Fewer than 100 rides, or airport")
    fig.text(0.03, 0.95, "The gap is widest at the city's edges", fontsize=14, weight="bold", color=TEXT)
    fig.text(0.03, 0.92, "How much longer the same early-morning trip takes by transit than by rideshare, by pickup area",
             fontsize=9, color=SUB)
    footer(fig, SRC + " Transit: CTA, Pace and Metra, r5py.")
    fig.savefig(OUT / "extra_dark.png", dpi=150); plt.close(fig)


# ---------- 6. hero / social card ----------
def hero():
    d = nb02[nb02["night_trips"] / 31 >= 30][["pickup_community_area", "early_share"]]
    v = d.rename(columns={"pickup_community_area": "area", "early_share": "v"})
    fig = plt.figure(figsize=(8, 4.2), dpi=150)            # 1200 x 630
    ax = fig.add_axes([0.55, 0.02, 0.44, 0.96])
    bins = [0, 0.2, 0.27, 0.33, 0.4, 0.6]
    labels = ["under 20%", "20 to 27%", "27 to 33%", "33 to 40%", "40% or more"]
    g = areas.merge(v, on="area", how="left")
    cmap = matplotlib.colors.ListedColormap([RAMP(x) for x in np.linspace(0.15, 1, 5)])
    g[g["v"].isna()].plot(ax=ax, color=NODATA, edgecolor=BG, linewidth=0.5)
    g[g["v"].notna()].plot(ax=ax, column="v", cmap=cmap, norm=BoundaryNorm(bins, 5), edgecolor=BG, linewidth=0.5)
    ax.set_axis_off()
    fig.text(0.04, 0.83, "Who takes an Uber\nat 4 a.m. in Chicago?", fontsize=21, weight="bold", color=TEXT, va="top",
             linespacing=1.15)
    fig.text(0.04, 0.53, "Share of each neighborhood's late-night\nrides that start between 3 and 5 am",
             fontsize=10, color=SUB, va="top", linespacing=1.35)
    handles = [Patch(facecolor=cmap(i), label=labels[i]) for i in range(5)]
    handles.append(Patch(facecolor=NODATA, edgecolor=MUTED, linewidth=0.4, label="too few rides"))
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.035, 0.12), frameon=False, fontsize=8,
               labelcolor=SUB, ncol=2, columnspacing=1.2)
    fig.text(0.04, 0.04, "bergstromgis.com", fontsize=8, color=MUTED)
    fig.savefig(OUT / "hero_dark.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    for f in (hours, per1k, early_income, dumbbell, extra, hero):
        f(); print("ok", f.__name__)
    print("figures in", OUT)
