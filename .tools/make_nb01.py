"""Generate notebooks/01-one-month-of-rideshare.ipynb.

Regenerating overwrites the notebook (and Brian's outputs): copy it first.
"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "01-one-month-of-rideshare.ipynb"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# 01 · One month of Uber and Lyft in Chicago (October 2026)

Chicago collects every rideshare trip that starts or ends in the city, because it charges a
per-trip ground transportation tax. The city publishes those trips on its data portal
(dataset `6dvr-xwnh`, 2025 onward). This notebook pulls **one month** and gets a feel for it
with Polars:

1. Download October 2026, one file per day (skips days you already have).
2. Read it lazily with Polars and check what's there.
3. **How wide does it reach?** City pickups vs suburban Cook County vs "somewhere outside, location hidden".
4. Trips by hour of day.
5. Where late-night rides start (community areas).
6. What late-night rides cost compared with daytime.
7. A map of late-night pickups by census tract, Chicago plus suburban Cook.
8. Save a clean Parquet file for notebook 02.

**Judgement calls you can argue with** are marked ⚖️.
""")

code("""
import os, time
from pathlib import Path
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor
import urllib.request, urllib.parse

import polars as pl
import geopandas as gpd
import matplotlib.pyplot as plt

PROJECT = Path(os.environ.get("RS_PROJECT", Path.home() / "rideshare-after-dark"))
RAW = PROJECT / "data" / "raw" / "tnp_daily"
REF = PROJECT / "data" / "ref"
OUT = PROJECT / "data" / "processed"
for p in (RAW, REF, OUT):
    p.mkdir(parents=True, exist_ok=True)

START = date.fromisoformat(os.environ.get("RS_START", "2026-10-01"))
END = date.fromisoformat(os.environ.get("RS_END", "2026-10-31"))   # inclusive
DAYS = [START + timedelta(n) for n in range((END - START).days + 1)]

pl.Config(tbl_rows=25, fmt_str_lengths=40)
print("Polars", pl.__version__)
print("project:", PROJECT)
print(f"days: {DAYS[0]} to {DAYS[-1]} ({len(DAYS)} days)")
""")

md("""
## 1 · Download, one day per file

Each day is about 250,000 trips and ~28 MB, and the city's server takes 1-2 minutes per day.
Four downloads run at once, so the month takes roughly 15-25 minutes. If it stops partway,
just run the cell again: finished days are skipped.

We only ask for the columns we need. Times come **rounded to 15 minutes** (the city does this for privacy).
""")

code("""
API = "https://data.cityofchicago.org/resource/6dvr-xwnh.csv"
COLS = ("trip_start_timestamp,trip_seconds,trip_miles,percent_distance_chicago,"
        "pickup_census_tract,dropoff_census_tract,pickup_community_area,dropoff_community_area,"
        "fare,tip,additional_charges,trip_total,shared_trip_authorized")

def fetch_day(d, tries=4):
    out = RAW / f"{d}.csv"
    if out.exists() and out.stat().st_size > 0:
        return d, "had it", out.stat().st_size
    q = urllib.parse.urlencode({
        "$select": COLS,
        "$where": f"trip_start_timestamp >= '{d}T00:00:00' and trip_start_timestamp < '{d + timedelta(1)}T00:00:00'",
        "$limit": 5_000_000,
    })
    for attempt in range(1, tries + 1):
        try:
            tmp = out.with_suffix(".part")
            with urllib.request.urlopen(f"{API}?{q}", timeout=600) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.rename(out)
            return d, "downloaded", out.stat().st_size
        except Exception as e:
            print(f"  {d} try {attempt} failed: {e}")
            time.sleep(10 * attempt)
    return d, "FAILED", 0

t0 = time.time()
with ThreadPoolExecutor(max_workers=4) as pool:
    for d, status, size in pool.map(fetch_day, DAYS):
        print(f"{d}  {status:10s} {size/1e6:6.1f} MB")
print(f"done in {(time.time()-t0)/60:.1f} min")
""")

md("""
## 2 · Read it lazily with Polars

`scan_csv` doesn't load anything yet; it builds a plan. Nothing runs until `.collect()`.
Census tracts are read as text (they're IDs, and the leading digits matter).
""")

code("""
files = sorted(str(p) for p in RAW.glob("*.csv") if START <= date.fromisoformat(p.stem) <= END)
print(len(files), "files")

trips = (
    pl.scan_csv(
        files,
        schema_overrides={
            "pickup_census_tract": pl.Utf8, "dropoff_census_tract": pl.Utf8,
            "tip": pl.Float64, "fare": pl.Float64, "additional_charges": pl.Float64, "trip_total": pl.Float64,
        },
        try_parse_dates=True,
    )
    .with_columns(
        start=pl.col("trip_start_timestamp"),          # already Chicago local time
        hour=pl.col("trip_start_timestamp").dt.hour(),
        day=pl.col("trip_start_timestamp").dt.date(),
    )
)

summary = trips.select(
    pl.len().alias("trips"),
    pl.col("start").min().alias("first"),
    pl.col("start").max().alias("last"),
    pl.col("pickup_census_tract").is_null().mean().alias("share_no_pickup_tract"),
    pl.col("pickup_community_area").is_null().mean().alias("share_no_pickup_area"),
).collect()
summary
""")

md("""
## 3 · How wide does it reach?

Every trip starts or ends in Chicago, but the **other end** can be anywhere. Three kinds of pickup:

- **Chicago**: has a community area (1-77). Inside the city the tract is sometimes hidden too,
  when too few trips share that place and time, but the community area is always there.
- **Suburban Cook County**: no community area, but a census tract starting `17031`.
- **Outside, hidden**: no community area and no tract. The city doesn't say where.
  This is where DuPage, Lake, Will and the rest would be, plus Indiana.

⚖️ We can't split the "hidden" group by county, so suburban trips outside Cook can only be counted, not mapped.
""")

code("""
where = pl.when(pl.col("pickup_community_area").is_not_null()).then(pl.lit("Chicago")) \\
          .when(pl.col("pickup_census_tract").str.starts_with("17031")).then(pl.lit("Suburban Cook")) \\
          .when(pl.col("pickup_census_tract").is_not_null()).then(pl.lit("Other tract")) \\
          .otherwise(pl.lit("Outside, hidden"))

reach = (
    trips.with_columns(pickup_where=where)
    .group_by("pickup_where").agg(pl.len().alias("trips"))
    .with_columns(share=(pl.col("trips") / pl.col("trips").sum()).round(3))
    .sort("trips", descending=True)
    .collect()
)
reach
""")

md("""
## 4 · Trips by hour of day

⚖️ **Late night = midnight to 4:59 am.** That's when most CTA buses and the non-24-hour L lines are
thin or stopped. Notebook 02 replaces this blunt window with each place's actual last bus.
""")

code("""
NIGHT = (0, 1, 2, 3, 4)

by_hour = trips.group_by("hour").agg(pl.len().alias("trips")).sort("hour").collect()
n_days = len(files)

fig, ax = plt.subplots(figsize=(10, 4))
colors = ["#2b3a67" if h in NIGHT else "#9aa5b1" for h in by_hour["hour"]]
ax.bar(by_hour["hour"], by_hour["trips"] / n_days, color=colors)
ax.set_xticks(range(24))
ax.set_xlabel("hour trip started (Chicago time)")
ax.set_ylabel("trips per day")
ax.set_title("Rideshare trips by hour, late night in dark blue")
plt.show()

night_share = by_hour.filter(pl.col("hour").is_in(NIGHT))["trips"].sum() / by_hour["trips"].sum()
print(f"late-night share of all trips: {night_share:.1%}")
""")

md("""
## 5 · Where late-night rides start (Chicago community areas)

Community areas are complete inside the city, so this is the most reliable "where" we have.
Names come from the city's community area boundaries (dataset `igwz-8jzy`).
""")

code("""
ca_file = REF / "community_areas.geojson"
if not ca_file.exists():
    urllib.request.urlretrieve(
        "https://data.cityofchicago.org/resource/igwz-8jzy.geojson?$limit=100", ca_file)
areas = gpd.read_file(ca_file)
areas["area"] = areas["area_numbe"].astype(int)
areas["name"] = areas["community"].str.title()
names = pl.from_pandas(areas[["area", "name"]])

night_by_area = (
    trips.filter(pl.col("hour").is_in(NIGHT) & pl.col("pickup_community_area").is_not_null())
    .group_by("pickup_community_area").agg(pl.len().alias("night_trips"))
    .with_columns(per_night=(pl.col("night_trips") / n_days).round(1))
    .collect()
    .join(names, left_on="pickup_community_area", right_on="area", how="left")
    .sort("night_trips", descending=True)
)
print("top 15 community areas for late-night pickups")
night_by_area.head(15).select("name", "per_night", "night_trips")
""")

md("""
## 6 · What late-night rides cost

`trip_total` = fare + tip + additional charges (taxes and fees). Fares are rounded by the city.
Medians, not means, so a few airport trips don't drag the numbers.
""")

code("""
cost = (
    trips.with_columns(period=pl.when(pl.col("hour").is_in(NIGHT)).then(pl.lit("late night"))
                               .otherwise(pl.lit("rest of day")))
    .group_by("period").agg(
        pl.len().alias("trips"),
        pl.col("trip_total").median().alias("median_total_$"),
        pl.col("trip_miles").median().alias("median_miles"),
        (pl.col("trip_total") / pl.col("trip_miles")).filter(pl.col("trip_miles") >= 1).median().alias("median_$_per_mile"),
        (pl.col("tip") > 0).mean().alias("share_tipped"),
    )
    .collect()
)
cost
""")

md("""
## 7 · Map: late-night pickups by census tract (Chicago + suburban Cook)

The trips use **2010 census tracts** (a 2020 tract file misses about 2% of them, so we use the
2010 Census cartographic boundary file). Tracts that are hidden for privacy are left out of this
map, so it undercounts quiet places; the community area table above doesn't have that problem.

⚖️ Colour = late-night pickups per night, on a log scale, because downtown dwarfs everything else.
""")

code("""
tract_zip = REF / "gz_2010_17_140_00_500k.zip"
if not tract_zip.exists():
    urllib.request.urlretrieve("https://www2.census.gov/geo/tiger/GENZ2010/gz_2010_17_140_00_500k.zip", tract_zip)
tracts = gpd.read_file(f"zip://{tract_zip}")
tracts["tract"] = tracts["GEO_ID"].str[-11:]
cook = tracts[tracts["COUNTY"] == "031"].copy()

night_by_tract = (
    trips.filter(pl.col("hour").is_in(NIGHT) & pl.col("pickup_census_tract").is_not_null())
    .group_by("pickup_census_tract").agg(pl.len().alias("night_trips"))
    .with_columns(per_night=pl.col("night_trips") / n_days)
    .collect()
    .to_pandas()
)
cook = cook.merge(night_by_tract, left_on="tract", right_on="pickup_census_tract", how="left")
print(f"Cook tracts with late-night pickups shown: {cook['night_trips'].notna().sum()} of {len(cook)}")

from matplotlib.colors import LogNorm
fig, ax = plt.subplots(figsize=(8, 9))
cook.plot(ax=ax, color="#eeeeee", edgecolor="white", linewidth=0.2)
cook.dropna(subset=["per_night"]).plot(
    ax=ax, column="per_night", cmap="magma_r", norm=LogNorm(vmin=0.1, vmax=cook["per_night"].max()),
    legend=True, legend_kwds={"label": "late-night pickups per night", "shrink": 0.6},
    edgecolor="white", linewidth=0.1)
areas.boundary.plot(ax=ax, color="#333333", linewidth=0.3)
ax.set_axis_off()
ax.set_title("Late-night rideshare pickups, Oct 2026\\n(grey = none shown or hidden for privacy)")
plt.show()
""")

md("""
## 8 · Save a clean Parquet file for notebook 02

Parquet is far smaller and faster than CSV. `sink_parquet` streams it to disk without loading
the whole month into memory.
""")

code("""
parquet = OUT / f"trips_{START:%Y-%m}.parquet"
trips.with_columns(pickup_where=where).drop("trip_start_timestamp").sink_parquet(parquet)
print(parquet, f"{parquet.stat().st_size/1e6:.0f} MB")
print(pl.scan_parquet(parquet).select(pl.len()).collect().item(), "rows")
""")

md("""
## What to look at

- **Section 3:** how big is the suburban share, and how much of it is hidden? That tells us how far
  "as wide as possible" can really go.
- **Section 4:** how many late-night trips is that per night?
- **Section 5:** are the top late-night areas just nightlife (River North, Wicker Park, Lakeview), or
  do neighborhoods with fewer bars show up too? The second kind is the story for notebook 02.
- **Section 6:** is a late-night ride pricier per mile? (Surge pricing would show here.)
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print("wrote", OUT)
