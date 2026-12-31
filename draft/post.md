# Who Takes an Uber at 4 A.M. in Chicago?

*Subtitle:* Eight million rideshare trips in one month show two different cities after midnight: one going home from the bar, and one going to work before the buses can get it there.

*Stats row:* 7.97 million trips in October 2026 · about 25,000 rides a night between midnight and 5 am · 12 minutes by car, 51 by transit · about $20 a ride

## The short answer

Chicago knows about every Uber and Lyft trip that starts or ends in the city, because it charges a tax on each one. It publishes those trips, with the time, the neighborhood, the distance and the fare, on its open data portal. I took one month, October 2026, and looked at the rides people take in the middle of the night.

What I found:

- **There are two night economies.** On the North Side and downtown, late-night rides are mostly people going home after a night out, between midnight and 2 am. In parts of the Southwest Side, **41 to 47% of late-night rides happen between 3 and 5 am**, when the bars are closed and early shifts are starting.
- **The buses don't stop, but they are slow.** For the rides people actually took at 3 and 4 am on weekdays, the car trip took **12 minutes** on average. The same trip by CTA at that hour would take **51 minutes**. At noon it would take 46, so this is mostly about buses versus cars at any hour, not about the middle of the night.
- **People pay to get that time back.** A typical early-morning ride costs about $20. From Morgan Park or Clearing, a ride to work five days a week comes to roughly **$475 to $520 a month**, against **$75** for a 30-day CTA/Pace pass.

## What I measured

The data is the City of Chicago's Transportation Network Providers trip dataset, which covers every rideshare trip that starts or ends in the city. For October 2026 that's **7.97 million trips**, about 257,000 a day. For privacy, the city rounds start times to 15 minutes, rounds fares, and hides the census tract of a trip when too few trips share that place and time. The neighborhood (the city's 77 community areas) is always shown for the Chicago end of a trip.

I called **midnight to 4:59 am "late night"** and split it in two: **midnight to 2:59 am** (bar hours) and **3 to 4:59 am** (early shift). I set airport trips aside, since O'Hare and Midway have their own rhythm: almost a third of 3 to 5 am rides go to or from an airport.

To compare with transit, I used CTA, Pace and Metra's October 2026 schedules and the open-source routing engine r5py, which finds the fastest trip by transit and walking, including the walk to the stop and the wait for the bus.

## When Chicago takes a ride

[CHART: TRIPS BY HOUR]

Rideshare in Chicago is an evening thing. The busiest hours are 6 to 8 pm, with about 16,000 trips an hour, and the morning rush is much smaller. After midnight the number falls steadily to a low around 3 am, then ticks up again at 4 am: the airport run and the first shifts of the day.

About **9.7% of all trips** happen between midnight and 5 am, roughly **25,000 rides a night**.

Late-night rides are not more expensive. The median late-night trip cost **$19.61**, against $22.38 the rest of the day, for the same distance. Per mile it was about 12% cheaper. The expensive hours are the evening rush, around **$5.60 a mile at 6 pm**, and the price rises and falls with traffic.

## Two night economies

[MAP: LATE-NIGHT PICKUPS PER 1,000 RESIDENTS]

Counted per resident, late-night rides are a downtown and North Side story. Near North Side has about **37 late-night pickups a night for every 1,000 people who live there**, followed by the Near West Side, Lake View, the Loop and Lincoln Park. That's River North, the West Loop, Wrigleyville and Lincoln Park on a Friday night.

The more interesting pattern is *when* in the night people ride.

[CHART: EARLY-SHIFT SHARE VS INCOME]

In the nightlife areas, only **12 to 21%** of late-night rides happen after 3 am. On the Southwest Side it's more than double:

| Community area | Share of late-night rides at 3 to 5 am |
|---|---|
| South Lawndale (Little Village) | 47% |
| Clearing | 46% |
| Gage Park | 44% |
| Ashburn | 41% |
| Lincoln Park | 13% |
| Loop | 13% |

Across the city, the share of a neighborhood's late-night rides that come at 3 or 4 am goes up with the share of its households earning under $25,000 a year. The relationship is moderate, not strong (a rank correlation of 0.44), but it points the same way as everything else: these are people going to work.

Where do they go? After the airports, the top destinations for 3 to 5 am rides are downtown: Near North, the Near West Side, the Loop. That's where hotels, hospitals and restaurant kitchens start their days.

One neighborhood surprised me at first. **Austin** has the 13th most late-night pickups in the city, more than Edgewater or Rogers Park, which have trains all night. Per resident it's much lower, because Austin is the most populous neighborhood in Chicago. But its rides look nothing like a night out: a quarter of them stay inside Austin, and most of the rest go to neighboring West Side areas like North Lawndale, Humboldt Park and the Garfield Parks. Only 4% go to Near North.

## The same trip by CTA

[CHART: RIDESHARE MINUTES VS TRANSIT MINUTES]

For every weekday 3 to 5 am ride inside Chicago (40,462 of them in October, airports excluded), I asked how long the same trip would take by transit at that hour, leaving any minute between 3 and 5 am on a Wednesday.

- The average ride took **12 minutes**. By transit it would take **51**.
- **96% of the rides** would take at least three times as long by transit.
- **28%** would take an hour or more.
- None were impossible. CTA's Owl network reaches every neighborhood, just slowly.

The busiest early-morning trip in the city is a short one: **Near North Side to the Loop**, about 30 rides every weekday morning. It's 1.5 miles, 7 to 8 minutes by car and about $14. By transit at that hour it takes about 34 minutes.

[MAP: EXTRA MINUTES BY TRANSIT, BY PICKUP AREA]

The gap is worst at the city's edges:

| Pickup area | By rideshare | By transit at 3 to 5 am | Typical fare |
|---|---|---|---|
| Morgan Park | 15 min | 78 min | $21.88 |
| Clearing | 18 min | 74 min | $23.80 |
| Pullman | 13 min | 72 min | $18.94 |
| Ashburn | 18 min | 72 min | $21.29 |
| West Pullman | 17 min | 70 min | $23.02 |

These are the bungalow belt and the far South Side, where buses are sparse at every hour. Lower-income areas lose somewhat more time (a rank correlation of 0.35), but the stronger pattern is distance from downtown and from the train lines.

What surprised me most is how little of the gap is about the middle of the night. The same trips take **46 minutes by transit at noon**, only 5 minutes faster than at 3 am. The night network isn't the bottleneck. A 15-minute car trip across the far South Side is a 70-minute bus trip at any hour. At 4 am, when you can't be late for a shift and the alternative is $20, a lot of people pay.

## The suburbs are mostly a blank

About **1 ride in 10** starts outside the city. The city shows a census tract for some of them, all in suburban Cook County. For the rest, about **21,500 rides a day**, it shows nothing: no tract, no town, no county. About a third of those go to O'Hare or Midway, and many of the others end in neighborhoods along the city line, like Austin, Rogers Park, West Ridge and Roseland, which suggests a lot of them start just across the border.

That gap exists because of where the data comes from. Chicago collects this data to collect its tax. Trips that never touch the city, from Elmhurst to Oak Brook or Naperville to Aurora, aren't in it at all, and no suburb or state agency publishes anything like it.

## What this can't tell you

- **Why someone took a ride.** "Going to work" is an inference from the time, the neighborhood and the destination. Some 4 am riders are going home from a night shift, catching a flight from a hidden tract, or just out late.
- **Where riders live.** I count rides where they start. A Lincoln Park pickup at 1 am may be a Logan Square resident going home.
- **Exact addresses.** Because tracts are hidden for most early-morning trips, the transit comparison uses the typical trip between two neighborhoods. For the 10% of trips where both tracts are known, the exact comparison gave 40 minutes by transit instead of 44, so the neighborhood version runs about 10% high. The conclusion doesn't change: 95% of those trips would still take at least twice as long.
- **Waiting for the car.** Transit times include walking and waiting for the bus. The rideshare times don't include waiting for the driver, usually a few minutes.
- **Other months.** This is one month. October is a typical month without holidays or extreme weather, but winter and summer could look different.

## Data and methods

- **Trips:** City of Chicago, Transportation Network Providers Trips (2025-), October 1 to 31, 2026.
- **Population and income:** American Community Survey 2023 five-year estimates by community area, from the city's data portal.
- **Transit:** CTA, Pace and Metra GTFS schedules for October 2026; streets from OpenStreetMap; routing with r5py, transit plus walking at 3.6 km/h, departures every minute from 3:00 to 4:59 am and 11 am to noon on Wednesday, October 14, 2026, median travel time.
- **Airports:** trips starting or ending in the O'Hare community area, the Midway census tract, or Garfield Ridge with the tract hidden (mostly Midway).
- **Monthly cost:** the median 3 to 5 am fare for the area, times 21.7 rides (five a week).

The code and notebooks are on GitHub: [REPO LINK].
