"""Build the bergstromgis.com page for the late-night rideshare post from draft/post.md.

Reuses the site's nav, hero, sidebar and footer from an existing case-study page so they
stay identical, converts the draft's small Markdown subset to HTML, and drops the dark
figures (from make_figures.py) in where the draft has [MAP: ...] / [CHART: ...] / [IMAGE: ...] lines.

Writes into the gis-portfolio repo; commit and push are done separately.
Run:  ~/miniconda3/envs/geo/bin/python site/build_page.py
"""
import html
import re
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SITE = Path.home() / "gis-portfolio" / "docs"
TEMPLATE = SITE / "work" / "chicagoland-parking.html"
SLUG = "rideshare-after-dark"
PAGE = SITE / "work" / f"{SLUG}.html"
ASSETS = SITE / SLUG
CARD = SITE / "images" / f"{SLUG}.jpg"
URL = f"https://bergstromgis.com/work/{SLUG}.html"
REPO = None      # set to the GitHub URL once the repo exists, then rebuild
FIG = ROOT / "figures"

DESCRIPTION = ("Eight million Uber and Lyft trips in one month show two Chicagos after midnight: one going home "
               "from the bar, and one going to work at 3 and 4 am, on trips that would take four times as long by CTA.")
OG_ALT = ("Map of Chicago's community areas shaded by the share of each one's late-night rideshare rides that start "
          "between 3 and 5 am. Downtown and the North Side lakefront are darkest, under 20 percent. Much of the "
          "Southwest Side, including Clearing, Ashburn, Gage Park and Little Village, is palest, 40 percent or more.")

FIGURES = {
    "[CHART: TRIPS BY HOUR]": ("hours_dark.png", "01-hours.webp", "",
        "Bar chart of average rideshare trips per day by the hour they started, October 2026. About 8,000 at "
        "midnight, falling to about 3,200 at 3 am and 3,700 at 4 am, then rising through the day to about 16,000 "
        "an hour between 6 and 8 pm, and 11,600 at 11 pm. The midnight to 5 am bars are highlighted: about "
        "24,800 rides a night.",
        "Trips are counted by the hour they started. The city rounds start times to 15 minutes."),
    "[MAP: LATE-NIGHT PICKUPS PER 1,000 RESIDENTS]": ("per1k_dark.png", "02-per-resident.webp", "",
        "Map of Chicago's community areas shaded by late-night rideshare pickups per night per 1,000 residents. "
        "Highest, 12 or more: Near North Side, Near West Side, Lake View, the Loop, Lincoln Park and Hyde Park. "
        "Most of the Southwest and far South Sides have under 3. O'Hare is left out as an airport.",
        "Pickups between midnight and 5 am, airport trips left out, divided by each area's population."),
    "[CHART: EARLY-SHIFT SHARE VS INCOME]": ("early_income_dark.png", "03-two-economies.webp", "",
        "Scatter plot of community areas. Horizontal: share of households earning under 25,000 dollars a year, "
        "2 to 42 percent. Vertical: share of late-night rides that start at 3 to 5 am. The Loop, Lake View and "
        "Near North sit low, 12 to 21 percent, with few low-income households. Clearing, Ashburn, Gage Park "
        "and Little Village are highest, 41 to 47 percent. Englewood, Austin and South Deering are around "
        "36 to 38 percent with 25 to 33 percent low-income households.",
        "Community areas with at least 30 late-night pickups a night. The relationship is moderate (rank "
        "correlation 0.44): Clearing and Ashburn have few low-income households but a high early-morning share."),
    "[CHART: RIDESHARE MINUTES VS TRANSIT MINUTES]": ("dumbbell_dark.png", "04-same-trip.webp", "",
        "Dot chart of 14 community areas comparing the average early-morning ride by rideshare with the same "
        "trip by transit. Morgan Park: 15 minutes by rideshare, 78 by transit at 3 to 5 am. Clearing 18 and 74. "
        "Ashburn 18 and 72. Pullman 13 and 72. West Pullman 17 and 70. The Loop: 10 and 43. At noon, transit is "
        "only a few minutes faster than at night in every area.",
        "Weekday rides starting 3 to 5 am, airport trips left out. Transit times include walking and waiting, "
        "leaving any minute in the window on Wednesday, October 14, 2026."),
    "[MAP: EXTRA MINUTES BY TRANSIT, BY PICKUP AREA]": ("extra_dark.png", "05-extra-minutes.webp", "",
        "Map of Chicago's community areas shaded by how many more minutes the same early-morning trip takes by "
        "transit than by rideshare. 50 minutes or more: Morgan Park, Clearing, Pullman, Ashburn, West Pullman, "
        "West Ridge and Norwood Park, all at the edges of the city. Under 35: a few areas along the lakefront "
        "and downtown.",
        "Areas with fewer than 100 weekday early-morning rides in October are left out."),
}

STYLE = """<style>
  /* Page-local only. Every colour is a brand.css token. */
  .project-body figure { margin: 2rem 0 0.6rem; }
  .project-body figure img { display: block; width: 100%; height: auto; }
  .project-body figure.wide { max-width: none; width: min(100%, 1000px); }
  .project-body figcaption { font-size: 0.8rem; color: var(--text-muted); margin-top: 0.9rem; line-height: 1.55; max-width: 640px; }
  .scroll { overflow-x: auto; border: 1px solid var(--rule); background: var(--bg-raised); margin: 1.5rem 0; }
  .project-body table { border-collapse: collapse; width: 100%; font-size: 0.88rem; }
  .project-body th { font-size: 0.66rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--text-muted);
    text-align: left; padding: 0.8rem 0.85rem; border-bottom: 1px solid var(--rule); font-weight: 700; white-space: nowrap; }
  .project-body td { padding: 0.7rem 0.85rem; border-bottom: 1px solid var(--rule); vertical-align: top;
    font-variant-numeric: tabular-nums; }
  .project-body th.num, .project-body td.num { text-align: right; }
  .project-body tbody tr:last-child td { border-bottom: none; }
  .figures { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; background: var(--rule);
    border: 1px solid var(--rule); margin: 0 0 2rem; }
  .figures div { background: var(--bg-raised); padding: 1rem; }
  .figures b { display: block; font-family: var(--font-heading); font-size: 1.5rem; font-weight: 600;
    color: var(--text); font-variant-numeric: tabular-nums; }
  .figures span { display: block; font-size: 0.66rem; letter-spacing: 0.07em; text-transform: uppercase;
    color: var(--text-muted); margin-top: 0.35rem; line-height: 1.4; }
  @media (max-width: 720px) { .figures { grid-template-columns: repeat(2, 1fr); } }
</style>"""

STATS = [("24,800", "Rideshare rides a night between midnight and 5 am"),
         ("47%", "Of Little Village's late-night rides start at 3 to 5 am, against 13% in Lincoln Park"),
         ("12 vs 51", "Minutes for a typical 3 to 5 am trip, by rideshare and by transit"),
         ("$475+", "A month for a weekday ride to work from Morgan Park or Clearing")]


# ---------- tiny Markdown subset ----------
def inline(text):
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', t)
    return t


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def table_html(rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows if not re.match(r"^\|[-| ]+\|$", r.strip())]
    num = lambda c: bool(re.match(r"^[$\d.,%]+%?$", c))
    cols = len(cells[0])
    is_num = [all(num(r[k]) for r in cells[1:] if r[k]) for k in range(cols)]
    cl = lambda k: ' class="num"' if is_num[k] else ""
    head = "".join(f"<th{cl(k)}>{inline(c)}</th>" for k, c in enumerate(cells[0]))
    body = "".join("<tr>" + "".join(f"<td{cl(k)}>{inline(c)}</td>" for k, c in enumerate(r)) + "</tr>" for r in cells[1:])
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def body_html(md):
    lines, i, out = md.split("\n"), 0, []
    while i < len(lines):
        ln = lines[i].rstrip()
        if ln.startswith("CHECK:"):
            print("  WARNING: skipping unresolved line:", ln[:90])
            i += 1
        elif "[REPO LINK]" in ln:
            if REPO:
                out.append(f'<p>The code and notebooks are on GitHub: <a href="{REPO}">{REPO.replace("https://", "")}</a></p>')
            i += 1
        elif ln.startswith("Code:"):
            if REPO:
                out.append(f'<p>Code: <a href="{REPO}">{REPO.replace("https://", "")}</a></p>')
            i += 1
        elif ln.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            out.append(table_html(lines[i:j]))
            i = j
        elif re.match(r"^\d+\. ", ln):
            items = []
            while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
                items.append(re.sub(r"^\d+\. ", "", lines[i]).strip()); i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
        elif not ln or ln.startswith("# ") or ln.startswith("*Subtitle:*") or ln.startswith("*Stats row:*"):
            i += 1
        elif ln in FIGURES:
            _, src, cls, alt, cap = FIGURES[ln]
            w, h = Image.open(ASSETS / src).size
            out.append(f'<figure class="{cls}"><a href="../{SLUG}/{src}" title="Open full size">'
                       f'<img src="../{SLUG}/{src}" width="{w}" height="{h}" loading="lazy" '
                       f'alt="{html.escape(alt)}"></a><figcaption>{inline(cap)} Click to open full size.'
                       f'</figcaption></figure>')
            i += 1
        elif ln.startswith("## "):
            head = ln[3:].strip()
            out.append(f'<h2 id="{slugify(head)}">{inline(head)}</h2>')
            i += 1
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(lines[i][2:].strip()); i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
        else:
            j = i
            while (j < len(lines) and lines[j].strip() and not lines[j].startswith(("#", "- ", "[", "|", "CHECK:", "Code:"))
                   and not re.match(r"^\d+\. ", lines[j])):
                j += 1
            out.append(f"<p>{inline(' '.join(x.strip() for x in lines[i:j]))}</p>")
            i = j
    return "\n".join(out)


def field(md, label):
    m = re.search(rf"^\*{label}:\*\s*(.+)$", md, re.M)
    return m.group(1).strip()


# ---------- assets ----------
def build_assets():
    ASSETS.mkdir(exist_ok=True)
    for png, webp, *_ in FIGURES.values():
        Image.open(FIG / png).convert("RGB").save(ASSETS / webp, quality=88)
    hero = Image.open(FIG / "hero_dark.png").convert("RGB").resize((1200, 630), Image.LANCZOS)
    hero.save(ASSETS / "00-hero.webp", quality=88)
    hero.save(CARD, quality=88)


def build():
    md = (ROOT / "draft" / "post.md").read_text()
    title = re.search(r"^# (.+)$", md, re.M).group(1).strip()
    subtitle = field(md, "Subtitle")
    stats_row = [s.strip() for s in field(md, "Stats row").split("·")]

    build_assets()
    t = TEMPLATE.read_text()

    # <head>: title + social metadata, page-local style
    t_title = html.escape(title, quote=False)
    meta = f"""<title>{t_title} &mdash; Brian Bergstrom</title>
<meta name="description" content="{html.escape(DESCRIPTION)}">
<link rel="canonical" href="{URL}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Brian Bergstrom">
<meta property="og:title" content="{t_title} &mdash; Brian Bergstrom">
<meta property="og:description" content="{html.escape(DESCRIPTION)}">
<meta property="og:image" content="https://bergstromgis.com/images/{SLUG}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(OG_ALT)}">
<meta property="og:url" content="{URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t_title} &mdash; Brian Bergstrom">
<meta name="twitter:description" content="{html.escape(DESCRIPTION)}">
<meta name="twitter:image" content="https://bergstromgis.com/images/{SLUG}.jpg">"""
    t = re.sub(r"<title>.*?<meta name=\"twitter:image\"[^>]*>", lambda _: meta, t, count=1, flags=re.S)
    t = re.sub(r"<style>.*?</style>", lambda _: STYLE, t, count=1, flags=re.S)
    # keep the template's #redmap SVG filter: the site header (brand.css) uses it to turn the map red

    stats = "".join(f'<span class="stat">{html.escape(s)}</span>' for s in stats_row)
    figures = "".join(f"<div><b>{b}</b><span>{s}</span></div>" for b, s in STATS)
    EVIDENCE = (f"""    <div class="evidence-panel">
      <p>The three notebooks and the figure script are in the repo, from downloading a month of trips to
      routing every early-morning trip by transit.</p>
      <a class="btn btn-outline" href="{REPO}" target="_blank" rel="noopener">
        View the code <span class="visually-hidden">(opens in a new tab)</span>
      </a>
    </div>""" if REPO else "")
    middle = f"""<a class="breadcrumb" href="../work-personal.html">&larr; Back to personal work</a>

    <header class="project-header">
      <span class="tag tag-personal">Personal &mdash; Data story</span>
      <h1>{t_title}</h1>
      <p class="subtitle">{inline(subtitle)}</p>
      <div class="meta-row">
        {stats}
      </div>
    </header>
  </div>

  <div class="project-hero-media">
    <div class="media-inner">
      <img src="../{SLUG}/00-hero.webp" width="1200" height="630" alt="{html.escape(OG_ALT)}">
    </div>
  </div>

  <div class="project-body">
    <div class="figures">{figures}</div>
{body_html(md)}

{EVIDENCE}
  </div>
    </div>

    <aside class="blog-sidebar\""""
    a = t.index('<a class="breadcrumb"')
    b = t.index('<aside class="blog-sidebar"') + len('<aside class="blog-sidebar"')
    t = t[:a] + middle + t[b:]

    PAGE.write_text(t)
    print(f"wrote {PAGE} ({len(t):,} bytes) and {len(list(ASSETS.iterdir()))} assets")


if __name__ == "__main__":
    build()
