"""Generate notebooks/03-the-same-trip-by-cta.ipynb.

Regenerating overwrites the notebook (and Brian's outputs): copy it first.
"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "03-the-same-trip-by-cta.ipynb"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# 03 · The same trip by CTA

Notebook 02 found two night economies: bar-goers on the North Side, and 3-4 am riders on the
Southwest and South Sides heading to work. Counting buses per neighbourhood couldn't say whether
transit actually works for those riders. This notebook asks it directly:

> **For the trips people really took by Uber/Lyft at 3-4 am, how long would the same trip take by CTA
> (plus Pace and Metra) at that hour, and at midday?**

1. Pick the trips: weekday 3-4 am, non-airport, inside Chicago.
2. Build the transit network with r5py (OpenStreetMap + CTA, Pace, Metra schedules from the
   transit-access project, all October 2026). **About 6 minutes the first time.**
3. Route between every pair of Chicago census tracts at 3-5 am and at 11 am-noon on Wednesday, October 14.
4. Roll the tract times up to community-area pairs and compare with the rideshare trips.
5. Results: how much longer by transit, where it's worst, and real examples.
6. Cross-check on the trips whose exact tracts are known.
7. Save.

⚖️ Judgement calls are marked. The big one: the city hides census tracts for most 3-4 am trips
(only about 4% of them show both ends), so the main comparison is between **community areas**,
using the typical tract-to-tract transit time between them.
""")

code("""
import os, sys
from pathlib import Path
from datetime import datetime, timedelta

if "JAVA_HOME" not in os.environ:                    # r5py needs Java; the geo env ships one
    os.environ["JAVA_HOME"] = str(Path(sys.prefix) / "lib" / "jvm")
sys.argv += ["--max-memory", "5G"]

import polars as pl
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import r5py

pl.Config(tbl_rows=30, fmt_str_lengths=40)

PROJECT = Path(os.environ.get("RS_PROJECT", Path.home() / "rideshare-after-dark"))
REF = PROJECT / "data" / "ref"
OUT = PROJECT / "data" / "processed"
TA = Path.home() / "transit-access" / "data"          # streets + schedules from the transit-access project
PARQUET = OUT / os.environ.get("RS_PARQUET", "trips_2026-10.parquet")
MAX_ORIGINS = int(os.environ.get("RS_MAX_ORIGINS", "0"))   # smoke runs only; 0 = all

print("r5py", r5py.__version__, "| JAVA_HOME", os.environ["JAVA_HOME"])
""")

md("""
## 1 · The trips

⚖️ **Weekday mornings Tuesday to Friday, 3:00-4:59 am.** We route on Wednesday, October 14, so the
trips should come from ordinary weeknights. Monday mornings run on Sunday-night service and
Saturday/Sunday mornings on weekend service, so they're left out.

Airports are set aside exactly as in notebook 02 (O'Hare, the Midway tract, and Garfield Ridge trip
ends whose tract is hidden, which are mostly Midway). Both ends must be inside Chicago (community area known).
""")

code("""
MIDWAY, OHARE_CA, GARFIELD_RIDGE = "17031980100", 76, 56
trips = pl.scan_parquet(PARQUET)

early = trips.filter(
    pl.col("hour").is_in([3, 4])
    & pl.col("day").dt.weekday().is_in([2, 3, 4, 5])            # Tue-Fri (Mon=1)
    & pl.col("pickup_community_area").is_not_null() & pl.col("dropoff_community_area").is_not_null()
    & (pl.col("pickup_community_area") != OHARE_CA) & (pl.col("dropoff_community_area") != OHARE_CA)
    & (pl.col("pickup_census_tract").fill_null("") != MIDWAY) & (pl.col("dropoff_census_tract").fill_null("") != MIDWAY)
    & ~((pl.col("pickup_community_area") == GARFIELD_RIDGE) & pl.col("pickup_census_tract").is_null())
    & ~((pl.col("dropoff_community_area") == GARFIELD_RIDGE) & pl.col("dropoff_census_tract").is_null())
    & (pl.col("trip_seconds") > 0)
).collect()

n_weekdays = trips.filter(pl.col("day").dt.weekday().is_in([2, 3, 4, 5])).select(pl.col("day").n_unique()).collect().item()
both_tracts = early.filter(pl.col("pickup_census_tract").is_not_null() & pl.col("dropoff_census_tract").is_not_null())
print(f"{len(early):,} weekday early-shift trips inside Chicago over {n_weekdays} weekday mornings")
print(f"same community area at both ends: {(early['pickup_community_area'] == early['dropoff_community_area']).mean():.1%}")
print(f"both census tracts known: {len(both_tracts):,} ({len(both_tracts)/len(early):.1%})")
""")

md("""
## 2 · The transit network

Streets from OpenStreetMap and the October 2026 CTA, Pace and Metra schedules, the same files the
transit-access project used. r5py caches the network in `~/.cache/r5py`, so the second run loads in seconds.
""")

md("""
**Gotcha:** CTA ships an empty `frequencies.txt` (just a header row), and r5py refuses any feed with an
empty table. So we make clean copies in `data/ref/gtfs/` with empty tables left out. They get their own
file names because r5py's cache is keyed by file name.

**If you rerun this notebook, use Kernel → Restart Kernel and Run All Cells.** Java keeps the old network
in memory, so building a second one in the same kernel runs out of memory (`OutOfMemoryError: Java heap space`).
""")

code("""
import zipfile
GT = REF / "gtfs"
GT.mkdir(exist_ok=True)
feeds = []
for agency in ["cta", "pace", "metra"]:
    src, dst = TA / "gtfs" / f"{agency}.zip", GT / f"{agency}_2026-10_clean.zip"
    if not dst.exists():
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename.endswith(".txt") and len(data.strip().splitlines()) <= 1:
                    print(f"  {agency}: dropped empty {item.filename}")
                    continue
                zout.writestr(item.filename, data)
    feeds.append(dst)
print([f.name for f in feeds])

network = r5py.TransportNetwork(TA / "chicagoland.osm.pbf", feeds)
print("network ready")
""")

md("""
## 3 · Route between every pair of Chicago tracts

Each tract is represented by a point guaranteed to sit inside it (`representative_point`). Tracts
are the 2010 ones the trip data uses, kept if their point falls in a Chicago community area.

- **Night:** departures every minute from 3:00 to 4:59 am, Wednesday October 14; median travel time.
- **Midday:** 11:00 am to noon, same day, for comparison.
- Transit + walking at r5py's default walking speed (3.6 km/h). Cap 150 minutes; longer counts as
  "no reasonable trip".

⚖️ Transit time includes walking to the stop and waiting for the bus. The rideshare time
(`trip_seconds`) does **not** include waiting for the car, which is usually a few minutes.
""")

code("""
tracts = gpd.read_file(f"zip://{REF / 'gz_2010_17_140_00_500k.zip'}")
tracts["tract"] = tracts["GEO_ID"].str[-11:]
tracts = tracts[tracts["COUNTY"] == "031"]
areas = gpd.read_file(REF / "community_areas.geojson")
areas["area"] = areas["area_numbe"].astype(int)
areas["name"] = areas["community"].str.title()

pts = tracts[["tract"]].copy()
pts["geometry"] = tracts.to_crs(26916).representative_point().to_crs(4326)
pts = gpd.GeoDataFrame(pts, geometry="geometry", crs=4326)
pts = gpd.sjoin(pts, areas[["area", "geometry"]].to_crs(4326), predicate="within").drop(columns="index_right")
pts = pts.rename(columns={"tract": "id"})
print(f"{len(pts)} Chicago tracts")

origins = pts if not MAX_ORIGINS else pts.sample(MAX_ORIGINS, random_state=1)
""")

code("""
import time

def matrix(depart, window, label):
    cache = OUT / f"nb03_ttm_{label}{'_smoke' if MAX_ORIGINS else ''}.parquet"
    if cache.exists():
        print(label, "loaded from", cache.name)
        return pl.read_parquet(cache)
    t0 = time.time()
    ttm = r5py.TravelTimeMatrix(network, origins=origins[["id", "geometry"]], destinations=pts[["id", "geometry"]],
                                departure=depart, departure_time_window=window,
                                max_time=timedelta(minutes=150),
                                transport_modes=[r5py.TransportMode.TRANSIT, r5py.TransportMode.WALK])
    out = pl.from_pandas(pd.DataFrame(ttm)).rename({"from_id": "o", "to_id": "d", "travel_time": "minutes"})
    out.write_parquet(cache)
    print(f"{label}: {len(out):,} tract pairs in {(time.time()-t0)/60:.1f} min, unreachable {out['minutes'].is_null().mean():.1%}")
    return out

night = matrix(datetime(2026, 10, 14, 3, 0), timedelta(hours=2), "night")
midday = matrix(datetime(2026, 10, 14, 11, 0), timedelta(hours=1), "midday")
""")

md("""
## 4 · Community area pairs

For each pair of community areas (A to B) the **typical transit time** is the median over all tract
pairs between them; tract pairs with no trip within 150 minutes count as 150 in the median, so an
area pair is "unreachable" only if most of its tract pairs are.

⚖️ That treats every tract the same, whatever its population. It's the typical trip between two
neighbourhoods, not the trip from one specific address.

Then each pair gets the rideshare side from the real trips: number of rides, median ride minutes,
median fare.
""")

code("""
tract_area = pl.from_pandas(pts[["id", "area"]])

def area_pairs(m, name):
    return (m.with_columns(pl.col("minutes").fill_null(150))
             .join(tract_area.rename({"id": "o", "area": "oa"}), on="o")
             .join(tract_area.rename({"id": "d", "area": "da"}), on="d")
             .group_by("oa", "da").agg(pl.col("minutes").median().alias(name)))

transit = area_pairs(night, "transit_night").join(area_pairs(midday, "transit_midday"), on=["oa", "da"], how="left")

ride = (early.group_by("pickup_community_area", "dropoff_community_area").agg(
            pl.len().alias("rides"),
            (pl.col("trip_seconds").median() / 60).alias("ride_min"),
            pl.col("trip_total").median().alias("fare"),
            pl.col("trip_miles").median().alias("miles"))
        .rename({"pickup_community_area": "oa", "dropoff_community_area": "da"}))

name = pl.from_pandas(areas[["area", "name"]])
pairs = (ride.join(transit, on=["oa", "da"], how="inner")
             .join(name.rename({"area": "oa", "name": "from"}), on="oa")
             .join(name.rename({"area": "da", "name": "to"}), on="da")
             .with_columns(
                 extra_min=(pl.col("transit_night") - pl.col("ride_min")).round(0),
                 ratio=(pl.col("transit_night") / pl.col("ride_min")).round(1),
                 night_vs_midday=(pl.col("transit_night") - pl.col("transit_midday")).round(0),
                 unreachable=pl.col("transit_night") >= 150))
print(f"{len(pairs):,} community-area pairs covering {pairs['rides'].sum():,} of {len(early):,} rides")
""")

md("""
## 5 · Results

All shares are **weighted by rides**: a pair that 300 people rode counts 300 times.
""")

code("""
w = pairs.select(
    ((pl.col("rides") * pl.col("ride_min")).sum() / pl.col("rides").sum()).alias("ride"),
    ((pl.col("rides") * pl.col("transit_night")).sum() / pl.col("rides").sum()).alias("night"),
    ((pl.col("rides") * pl.col("transit_midday")).sum() / pl.col("rides").sum()).alias("midday"),
).row(0)
print(f"average early-shift ride: {w[0]:.0f} min by rideshare, {w[1]:.0f} min by transit at 3-5 am, {w[2]:.0f} min by transit at midday")

for label, cond in [("transit takes 2x+ as long", pl.col("ratio") >= 2),
                    ("transit takes 3x+ as long", pl.col("ratio") >= 3),
                    ("transit takes 60+ min", pl.col("transit_night") >= 60),
                    ("transit takes 30+ min longer", pl.col("extra_min") >= 30),
                    ("no trip within 150 min", pl.col("unreachable"))]:
    share = pairs.filter(cond)["rides"].sum() / pairs["rides"].sum()
    print(f"  {label:32s} {share:6.1%} of rides")
""")

code("""
d = pairs.to_pandas()
fig, ax = plt.subplots(figsize=(7, 7))
ax.scatter(d["ride_min"], d["transit_night"], s=d["rides"] / 3, alpha=0.4, color="#2b3a67", label="3-5 am")
lim = [0, 155]
ax.plot(lim, lim, color="grey", lw=1); ax.plot(lim, [2 * x for x in lim], color="grey", lw=1, ls="--")
ax.text(70, 145, "transit 2x as long", fontsize=8, color="grey"); ax.text(120, 112, "same time", fontsize=8, color="grey")
ax.set_xlim(0, 60); ax.set_ylim(0, 155)
ax.set_xlabel("rideshare minutes (median)"); ax.set_ylabel("transit minutes at 3-5 am (median)")
ax.set_title("Early-shift trips: rideshare vs the same trip by transit\\n(dot size = rides in October)")
plt.show()
""")

md("""
### Where it's worst: by pickup community area

Ride-weighted average for each area's early-shift trips (areas with at least 100 such rides).
Joined to notebook 02's table for `early_share` and `low_income_share`.
""")

code("""
nb02 = pl.read_parquet(OUT / "nb02_community_areas.parquet").select("pickup_community_area", "early_share", "low_income_share")
by_area = (pairs.group_by("oa", "from").agg(
               pl.col("rides").sum(),
               ((pl.col("rides") * pl.col("ride_min")).sum() / pl.col("rides").sum()).round(0).alias("ride_min"),
               ((pl.col("rides") * pl.col("transit_night")).sum() / pl.col("rides").sum()).round(0).alias("transit_night"),
               ((pl.col("rides") * pl.col("transit_midday")).sum() / pl.col("rides").sum()).round(0).alias("transit_midday"),
               ((pl.col("rides") * pl.col("fare")).sum() / pl.col("rides").sum()).round(2).alias("fare"))
           .filter(pl.col("rides") >= 100)
           .with_columns(extra_min=pl.col("transit_night") - pl.col("ride_min"),
                         ratio=(pl.col("transit_night") / pl.col("ride_min")).round(1))
           .join(nb02, left_on="oa", right_on="pickup_community_area", how="left")
           .sort("extra_min", descending=True))
by_area.select("from", "rides", "ride_min", "transit_night", "transit_midday", "extra_min", "ratio", "fare", "early_share", "low_income_share")
""")

code("""
r = by_area.select(pl.corr("low_income_share", "extra_min", method="spearman")).item()
print(f"Spearman, low-income share vs extra minutes: {r:.2f} ({len(by_area)} areas)")

g = areas.merge(by_area.to_pandas(), left_on="area", right_on="oa", how="left")
fig, ax = plt.subplots(figsize=(7, 9))
g.plot(ax=ax, column="extra_min", cmap="OrRd", scheme="quantiles", k=5, legend=True,
       missing_kwds={"color": "#eeeeee", "label": "fewer than 100 rides"},
       edgecolor="white", linewidth=0.3, legend_kwds={"title": "extra minutes by transit", "loc": "lower left"})
ax.set_axis_off()
ax.set_title("How much longer the 3-5 am trip takes by transit\\n(early-shift rideshare trips, by pickup area)")
plt.show()
""")

md("""
### Real examples: the most-ridden early-shift trips

The 25 community-area pairs with the most weekday 3-4 am rides (different areas at each end).
""")

code("""
(pairs.filter(pl.col("oa") != pl.col("da"))
      .with_columns((pl.col("rides") / n_weekdays).round(1).alias("rides_per_morning"))
      .sort("rides", descending=True).head(25)
      .select("from", "to", "rides_per_morning", "miles", "ride_min", "transit_night", "transit_midday", "fare"))
""")

md("""
## 6 · Cross-check on trips with both tracts known

About 4% of the trips keep both census tracts. For those we can use the **exact** tract-to-tract
transit time instead of the community-area typical one. If the two methods roughly agree, the
community-area version is fair. (These trips are a biased sample: tracts survive only on busy routes.)
""")

code("""
exact = (both_tracts.select(
            pl.col("pickup_census_tract").alias("o"), pl.col("dropoff_census_tract").alias("d"),
            (pl.col("trip_seconds") / 60).alias("ride_min"), "pickup_community_area", "dropoff_community_area")
         .join(night.with_columns(pl.col("minutes").fill_null(150)), on=["o", "d"], how="inner")
         .join(pairs.select(pl.col("oa").alias("pickup_community_area"), pl.col("da").alias("dropoff_community_area"),
                            pl.col("transit_night").alias("area_typical")),
               on=["pickup_community_area", "dropoff_community_area"], how="left"))
print(f"{len(exact):,} trips with exact tracts routed")
print(exact.select(
    pl.col("ride_min").mean().round(1).alias("ride_min"),
    pl.col("minutes").mean().round(1).alias("exact_transit"),
    pl.col("area_typical").mean().round(1).alias("area_typical_transit"),
    ((pl.col("minutes") / pl.col("ride_min")) >= 2).mean().round(3).alias("share_2x_exact"),
))
""")

md("## 7 · Save")

code("""
pairs.write_csv(OUT / "nb03_area_pairs.csv")
by_area.write_csv(OUT / "nb03_by_pickup_area.csv")
print("saved nb03_area_pairs.csv", pairs.shape, "and nb03_by_pickup_area.csv", by_area.shape)
""")

md("""
## What to look at

- **Section 5 headline:** the average early-shift ride vs the same trip by transit at 3-5 am, and
  what share of rides would take twice as long or more. That's the sentence for the write-up.
- **Night vs midday:** how much of the gap is "it's 3 am" rather than "transit never serves this trip"?
- **By area:** do the Southwest Side areas from notebook 02 (Clearing, South Lawndale, Ashburn,
  Gage Park...) lose the most time? Does it go with income?
- **Examples:** pick two or three concrete trips for the story ("a 14-minute ride, or 72 minutes by bus").
- **Cross-check:** do exact-tract and community-area transit times roughly agree?
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print("wrote", OUT)
