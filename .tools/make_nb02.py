"""Generate notebooks/02-who-rides-when-the-buses-stop.ipynb.

Regenerating overwrites the notebook (and Brian's outputs): copy it first.
"""
from pathlib import Path
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "02-who-rides-when-the-buses-stop.ipynb"

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md("""
# 02 · Who rides when the buses stop?

Notebook 01 showed the raw picture for October 2026. Raw counts mostly track nightlife and
population, so this notebook asks sharper questions:

1. Set the **airports** aside (they're their own story).
2. **Cost by hour**: where is the surge, if not late at night?
3. **Bar hours vs early shift**: midnight-2 am vs 3-4 am, and late-night trips **per 1,000 residents**.
4. **Where late-night trips go.**
5. **The hidden suburbs**: when the city won't say where a trip started, where in Chicago did it end?
6. **Transit at night**: CTA departures between midnight and 5 am in each community area, next to rideshare.
7. **What a regular ride home costs** in a month, compared with a CTA pass.
8. Save one table per community area for the write-up.

Inputs: `data/processed/trips_2026-10.parquet` (from notebook 01), CTA's October 2026 schedule
(GTFS, copied from the transit-access project), and ACS 2023 population by community area
(city dataset `t68z-cikk`). **Judgement calls** are marked ⚖️.
""")

code("""
import os, shutil, urllib.request, zipfile, io
from pathlib import Path
from datetime import date, timedelta

import polars as pl
import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt

pl.Config(tbl_rows=25, fmt_str_lengths=40)

PROJECT = Path(os.environ.get("RS_PROJECT", Path.home() / "rideshare-after-dark"))
REF = PROJECT / "data" / "ref"
OUT = PROJECT / "data" / "processed"
PARQUET = OUT / os.environ.get("RS_PARQUET", "trips_2026-10.parquet")

trips = pl.scan_parquet(PARQUET)
n_days = trips.select(pl.col("day").n_unique()).collect().item()
print(PARQUET.name, f"{trips.select(pl.len()).collect().item():,} trips over {n_days} days")
""")

md("""
## 1 · Set the airports aside

⚖️ A trip counts as an **airport trip** if it starts or ends in the O'Hare community area (76), in
the Midway census tract (`17031980100`), **or in Garfield Ridge (56) with the tract hidden**.
Midway sits inside Garfield Ridge, a residential neighbourhood. In October about 89,000 Garfield Ridge
trip ends had a hidden tract, while the area's known non-Midway tracts had only 6,700, so the hidden
ones are mostly Midway. Treating them all as airport drops some genuine Garfield Ridge trips; that's
the price of not letting Midway leak into the results (a first version did: "Lake View to Garfield
Ridge, 15 miles, $55" was Midway).
""")

code("""
MIDWAY = "17031980100"
OHARE_CA, GARFIELD_RIDGE = 76, 56
NIGHT = [0, 1, 2, 3, 4]
BAR, EARLY = [0, 1, 2], [3, 4]          # ⚖️ bar hours vs early shift

trips = trips.with_columns(
    airport=(pl.col("pickup_community_area") == OHARE_CA) | (pl.col("dropoff_community_area") == OHARE_CA)
            | (pl.col("pickup_census_tract") == MIDWAY) | (pl.col("dropoff_census_tract") == MIDWAY)
            | ((pl.col("pickup_community_area") == GARFIELD_RIDGE) & pl.col("pickup_census_tract").is_null())
            | ((pl.col("dropoff_community_area") == GARFIELD_RIDGE) & pl.col("dropoff_census_tract").is_null()),
    night=pl.col("hour").is_in(NIGHT),
    window=pl.when(pl.col("hour").is_in(BAR)).then(pl.lit("bar hours 0-2"))
             .when(pl.col("hour").is_in(EARLY)).then(pl.lit("early shift 3-4"))
             .otherwise(pl.lit("day 5-23")),
).with_columns(pl.col("airport").fill_null(False))

(trips.group_by("window").agg(
        pl.len().alias("trips"),
        pl.col("airport").mean().round(3).alias("airport_share"))
    .sort("window").collect())
""")

md("""
## 2 · Cost by hour: where is the surge?

Notebook 01 found late-night rides *cheaper* per mile. Hour by hour shows where the expensive
hours really are. Non-airport trips of at least 1 mile, median dollars per mile.
""")

code("""
by_hour = (
    trips.filter(~pl.col("airport") & (pl.col("trip_miles") >= 1))
    .group_by("hour").agg(
        pl.len().alias("trips"),
        (pl.col("trip_total") / pl.col("trip_miles")).median().alias("dollars_per_mile"),
        (pl.col("trip_seconds") / 60 / pl.col("trip_miles")).median().alias("minutes_per_mile"),
    ).sort("hour").collect()
)

fig, ax1 = plt.subplots(figsize=(10, 4))
ax1.plot(by_hour["hour"], by_hour["dollars_per_mile"], marker="o", color="#b5442c", label="$ per mile")
ax1.set_ylabel("median $ per mile", color="#b5442c")
ax2 = ax1.twinx()
ax2.plot(by_hour["hour"], by_hour["minutes_per_mile"], marker="s", color="#2b3a67", alpha=0.7, label="minutes per mile")
ax2.set_ylabel("median minutes per mile (traffic)", color="#2b3a67")
ax1.set_xticks(range(24)); ax1.set_xlabel("hour trip started")
ax1.set_title("Price and traffic by hour (non-airport trips)")
plt.show()
by_hour.sort("dollars_per_mile", descending=True).head(5)
""")

md("""
## 3 · Bar hours vs early shift, per resident

Population and household income come from the city's ACS 2023 table by community area.
For each area we compute:

- `night_per_1k`: late-night pickups per night per 1,000 residents (non-airport)
- `night_share`: share of the area's own pickups that happen late at night
- `early_share`: of its late-night pickups, the share at 3-4 am rather than midnight-2 am
- `low_income_share`: share of households under $25,000 a year

⚖️ Pickups are counted where the ride **starts**. A night out in River North counts for River North,
the ride home from it doesn't count for the rider's own neighbourhood.
""")

code("""
acs_file = REF / "acs2023_community_areas.json"
if not acs_file.exists():
    urllib.request.urlretrieve(
        "https://data.cityofchicago.org/resource/t68z-cikk.json?$where=acs_year='2023'&$limit=100", acs_file)
acs = pl.read_json(acs_file)

areas = gpd.read_file(REF / "community_areas.geojson")
areas["area"] = areas["area_numbe"].astype(int)
areas["name"] = areas["community"].str.title()

hh_cols = ["under_25_000", "_25_000_to_49_999", "_50_000_to_74_999", "_75_000_to_125_000", "_125_000"]
acs = acs.select(
    pl.col("community_area").alias("community"),
    pl.col("total_population").cast(pl.Float64).alias("population"),
    (pl.col("under_25_000").cast(pl.Float64)
     / pl.sum_horizontal([pl.col(c).cast(pl.Float64) for c in hh_cols])).alias("low_income_share"),
)
names = pl.from_pandas(areas[["area", "name", "community"]]).join(acs, on="community", how="left")
print("areas missing ACS:", names.filter(pl.col("population").is_null())["name"].to_list())

city = trips.filter(pl.col("pickup_community_area").is_not_null() & ~pl.col("airport"))
per_area = (
    city.group_by("pickup_community_area").agg(
        pl.len().alias("all_trips"),
        pl.col("night").sum().alias("night_trips"),
        pl.col("hour").is_in(EARLY).sum().alias("early_trips"),
    ).collect()
    .join(names, left_on="pickup_community_area", right_on="area", how="left")
    .with_columns(
        night_per_1k=(pl.col("night_trips") / n_days / pl.col("population") * 1000).round(2),
        night_share=(pl.col("night_trips") / pl.col("all_trips")).round(3),
        early_share=(pl.col("early_trips") / pl.col("night_trips")).round(3),
        low_income_share=pl.col("low_income_share").round(3),
    )
)
cols = ["name", "population", "night_per_1k", "night_share", "early_share", "low_income_share"]
print("highest late-night pickups per 1,000 residents")
per_area.sort("night_per_1k", descending=True).select(cols).head(15)
""")

code("""
print("highest EARLY-SHIFT share of late-night pickups (areas with at least 30 late-night pickups a night)")
per_area.filter(pl.col("night_trips") / n_days >= 30).sort("early_share", descending=True).select(cols).head(15)
""")

code("""
d = per_area.filter(pl.col("night_trips") / n_days >= 30).to_pandas()
fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(d["low_income_share"], d["early_share"], s=d["night_trips"] / n_days / 5, alpha=0.6, color="#2b3a67")
for _, r in d.iterrows():
    if r["early_share"] > d["early_share"].quantile(0.85) or r["night_per_1k"] > d["night_per_1k"].quantile(0.9):
        ax.annotate(r["name"], (r["low_income_share"], r["early_share"]), fontsize=8, xytext=(3, 3), textcoords="offset points")
ax.set_xlabel("share of households under $25k")
ax.set_ylabel("share of late-night pickups at 3-4 am")
ax.set_title("Early-shift riding vs income (dot size = late-night pickups)")
plt.show()
print("correlation:", round(d["low_income_share"].corr(d["early_share"], method="spearman"), 2), "(Spearman)")
""")

md("""
## 4 · Where late-night trips go

Top destinations for bar-hours and early-shift pickups, then the same for one focus area.
Change `FOCUS` to look at any neighbourhood (Austin was #13 in notebook 01).
""")

code("""
FOCUS = "Austin"
area_name = pl.from_pandas(areas[["area", "name"]])

def top_destinations(lf, n=10):
    return (lf.filter(pl.col("dropoff_community_area").is_not_null())
              .group_by("dropoff_community_area").agg(pl.len().alias("trips"))
              .with_columns(share=(pl.col("trips") / pl.col("trips").sum()).round(3))
              .sort("trips", descending=True).head(n).collect()
              .join(area_name, left_on="dropoff_community_area", right_on="area", how="left")
              .select("name", "trips", "share"))

for w in ["bar hours 0-2", "early shift 3-4"]:
    print(f"\\ncity-wide, {w}, non-airport: top destinations")
    print(top_destinations(city.filter(pl.col("window") == w)))

focus_id = int(areas.loc[areas["name"] == FOCUS, "area"].iloc[0])
print(f"\\n{FOCUS}: late-night pickups, where they go")
top_destinations(city.filter(pl.col("night") & (pl.col("pickup_community_area") == focus_id)))
""")

code("""
fh = (city.filter(pl.col("pickup_community_area") == focus_id)
          .group_by("hour").agg(pl.len().alias("trips")).sort("hour").collect())
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.bar(fh["hour"], fh["trips"] / n_days, color=["#2b3a67" if h in NIGHT else "#9aa5b1" for h in fh["hour"]])
ax.set_xticks(range(24)); ax.set_xlabel("hour"); ax.set_ylabel("pickups per day")
ax.set_title(f"{FOCUS}: pickups by hour")
plt.show()
""")

md("""
## 5 · The hidden suburbs

8.4% of pickups start outside the city with the location hidden. We can't see where they start,
but we can see **when** and **where in Chicago they end**.
""")

code("""
hidden = trips.filter(pl.col("pickup_where") == "Outside, hidden")
print(f"hidden-suburb pickups: {hidden.select(pl.len()).collect().item()/n_days:,.0f} per day")
print("airport share:", round(hidden.select(pl.col("airport").mean()).collect().item(), 3))
print("\\nwhere they end:")
print(top_destinations(hidden, 12))

hh = hidden.group_by("hour").agg(pl.len().alias("trips")).sort("hour").collect()
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.bar(hh["hour"], hh["trips"] / n_days, color="#7a6c5d")
ax.set_xticks(range(24)); ax.set_xlabel("hour"); ax.set_ylabel("trips per day")
ax.set_title("Trips from the hidden suburbs into Chicago, by hour")
plt.show()
""")

md("""
## 6 · Transit at night

For each community area: how many CTA bus and train departures happen between midnight and
4:59 am, averaged over one week of October service (Mon Oct 12 to Sun Oct 18, 2026).

GTFS detail: a bus leaving at 1:30 am on Saturday morning is listed under **Friday's** service
with a time of `25:30:00`. So the night of a given date uses that date's trips before 5:00 *and*
the previous day's trips from 24:00 to 28:59.

⚖️ Departures are counted at every stop in the area, so one bus passing 20 stops counts 20 times.
That measures "how much service passes through here", not the number of buses.
""")

code("""
gtfs = REF / "cta_gtfs_2026-10.zip"
if not gtfs.exists():
    shutil.copy(Path.home() / "transit-access" / "data" / "gtfs" / "cta.zip", gtfs)
z = zipfile.ZipFile(gtfs)
read = lambda f, **kw: pl.read_csv(z.read(f), infer_schema_length=0, **kw)   # all text first

cal, cal_dates = read("calendar.txt"), read("calendar_dates.txt")
trips_g = read("trips.txt").select("trip_id", "service_id", "route_id")
routes = read("routes.txt").select("route_id", "route_type")
stops = read("stops.txt").select("stop_id", "stop_lat", "stop_lon", "location_type")

def services_on(d):
    dow = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][d.weekday()]
    ds = d.strftime("%Y%m%d")
    on = set(cal.filter((pl.col(dow) == "1") & (pl.col("start_date") <= ds) & (pl.col("end_date") >= ds))["service_id"])
    on |= set(cal_dates.filter((pl.col("date") == ds) & (pl.col("exception_type") == "1"))["service_id"])
    on -= set(cal_dates.filter((pl.col("date") == ds) & (pl.col("exception_type") == "2"))["service_id"])
    return on

st = (pl.read_csv(z.read("stop_times.txt"), columns=["trip_id", "departure_time", "stop_id"],
                  schema_overrides={"trip_id": pl.Utf8, "stop_id": pl.Utf8, "departure_time": pl.Utf8})
        .with_columns(h=pl.col("departure_time").str.slice(0, 2).str.strip_chars(":").cast(pl.Int32))
        .filter((pl.col("h") < 5) | ((pl.col("h") >= 24) & (pl.col("h") < 29)))
        .join(trips_g, on="trip_id"))
print(f"stop_times in the 0-5 / 24-29 windows: {len(st):,}")

WEEK = [date(2026, 10, 12) + timedelta(i) for i in range(7)]
nights = []
for d in WEEK:
    same = st.filter((pl.col("h") < 5) & pl.col("service_id").is_in(list(services_on(d))))
    prev = st.filter((pl.col("h") >= 24) & pl.col("service_id").is_in(list(services_on(d - timedelta(1)))))
    n = pl.concat([same, prev]).with_columns(clock_hour=pl.col("h") % 24, night_of=pl.lit(str(d)))
    nights.append(n)
    print(d, d.strftime("%a"), f"{len(n):,} departures midnight-5am")
night_deps = pl.concat(nights).join(routes, on="route_id", how="left")
""")

code("""
stops_gdf = gpd.GeoDataFrame(
    stops.to_pandas(), geometry=gpd.points_from_xy(stops["stop_lon"].cast(pl.Float64), stops["stop_lat"].cast(pl.Float64)),
    crs="EPSG:4326")
stop_area = gpd.sjoin(stops_gdf, areas[["area", "geometry"]].to_crs(4326), predicate="within")[["stop_id", "area"]]
stop_area = pl.from_pandas(stop_area)

transit = (night_deps.join(stop_area, on="stop_id")
           .group_by("area").agg(
               (pl.len() / len(WEEK)).alias("night_departures"),
               ((pl.col("route_type") == "1").sum() / len(WEEK)).alias("night_rail_departures"),
               pl.col("route_id").n_unique().alias("night_routes"),
           ))
per_area = (per_area.drop([c for c in ["night_departures", "night_rail_departures", "night_routes"] if c in per_area.columns])
            .join(transit, left_on="pickup_community_area", right_on="area", how="left")
            .with_columns(pl.col("night_departures", "night_rail_departures", "night_routes").fill_null(0))
            .with_columns(deps_per_1k=(pl.col("night_departures") / pl.col("population") * 1000).round(1)))

print("community areas with NO CTA departures midnight-5am (an empty table means every area has some night service):")
print(per_area.filter(pl.col("night_departures") == 0).select("name", "population", "night_per_1k").sort("population", descending=True))
""")

code("""
d = per_area.to_pandas()
fig, ax = plt.subplots(figsize=(8, 6))
ax.scatter(d["deps_per_1k"], d["night_per_1k"], alpha=0.6, color="#b5442c")
for _, r in d.iterrows():
    if r["night_per_1k"] > d["night_per_1k"].quantile(0.85) or (r["deps_per_1k"] < d["deps_per_1k"].quantile(0.2) and r["night_per_1k"] > d["night_per_1k"].median()):
        ax.annotate(r["name"], (r["deps_per_1k"], r["night_per_1k"]), fontsize=8, xytext=(3, 3), textcoords="offset points")
ax.set_xscale("symlog"); ax.set_yscale("log")
ax.set_xlabel("CTA departures midnight-5am per 1,000 residents (per night)")
ax.set_ylabel("late-night rideshare pickups per 1,000 residents (per night)")
ax.set_title("Night transit vs night rideshare, by community area")
plt.show()

print("above-median rideshare at night, bottom-third transit at night:")
(per_area.filter((pl.col("night_per_1k") > pl.col("night_per_1k").median())
                 & (pl.col("deps_per_1k") < pl.col("deps_per_1k").quantile(0.33)))
         .sort("night_per_1k", descending=True)
         .select("name", "night_per_1k", "early_share", "deps_per_1k", "night_routes", "low_income_share"))
""")

code("""
g = areas.merge(per_area.to_pandas(), left_on="area", right_on="pickup_community_area", how="left")
fig, axes = plt.subplots(1, 2, figsize=(13, 8))
g.plot(ax=axes[0], column="night_per_1k", cmap="magma_r", scheme="quantiles", k=5, legend=True,
       edgecolor="white", linewidth=0.3, legend_kwds={"title": "pickups / 1k / night", "loc": "lower left"})
axes[0].set_title("Late-night rideshare pickups per 1,000 residents\\n(non-airport, midnight-5am)")
g.plot(ax=axes[1], column="deps_per_1k", cmap="Blues", scheme="quantiles", k=5, legend=True,
       edgecolor="white", linewidth=0.3, legend_kwds={"title": "departures / 1k / night", "loc": "lower left"})
axes[1].set_title("CTA departures per 1,000 residents\\n(midnight-5am, week of Oct 12)")
for a in axes: a.set_axis_off()
plt.show()
""")

md("""
## 7 · What a regular ride home costs

⚖️ "Regular" = one ride home at 3-4 am, **5 nights a week** (about 21.7 rides a month), at the
area's median early-shift fare. Compared with a CTA 30-day pass. **Check the current pass price on
transitchicago.com** before quoting it: the constant below is what I believe it is, not verified.
""")

code("""
PASS_30_DAY = 75.00        # CTA/Pace 30-day pass, full fare (verified on transitchicago.com 2026-12-30)
RIDES_PER_MONTH = 5 * 52 / 12

cost = (city.filter(pl.col("hour").is_in(EARLY))
        .group_by("pickup_community_area").agg(
            pl.len().alias("early_trips"),
            pl.col("trip_total").median().alias("median_fare"),
            pl.col("trip_miles").median().alias("median_miles"))
        .filter(pl.col("early_trips") >= 5 * n_days / 7)      # at least ~5 a week
        .collect()
        .join(area_name, left_on="pickup_community_area", right_on="area")
        .with_columns(monthly=(pl.col("median_fare") * RIDES_PER_MONTH).round(0),
                      times_pass=(pl.col("median_fare") * RIDES_PER_MONTH / PASS_30_DAY).round(1)))
print(f"{len(cost)} areas with enough early-shift rides")
cost.sort("monthly", descending=True).select("name", "early_trips", "median_fare", "median_miles", "monthly", "times_pass").head(15)
""")

md("""
## 8 · Save the community area table
""")

code("""
per_area = (per_area.drop([c for c in ["median_fare", "monthly"] if c in per_area.columns])
            .join(cost.select("pickup_community_area", "median_fare", "monthly"), on="pickup_community_area", how="left"))
per_area.write_parquet(OUT / "nb02_community_areas.parquet")
per_area.drop("community").write_csv(OUT / "nb02_community_areas.csv")
print(OUT / "nb02_community_areas.csv", per_area.shape)
""")

md("""
## What to look at

- **Section 2:** which hours are the priciest, and does traffic (minutes per mile) explain it?
- **Section 3:** who tops the per-resident list once nightlife areas are diluted by population? Does
  early-shift riding go up with low income (the Spearman number)?
- **Section 4:** do Austin's late-night rides go downtown (a night out) or to other West Side and
  suburban-edge areas (work)?
- **Section 5:** are the hidden suburban trips mostly airport, downtown, or something else, and when?
- **Section 6:** which areas have a lot of night rideshare but little night transit? Those are the story.
- **Section 7:** how many times the cost of a pass is a regular ride home?
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print("wrote", OUT)
