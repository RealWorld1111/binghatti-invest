"""Static generator for binghatti-invest.com.

Usage (from the repository root):  python3 _gen/gen.py [--if-changed]
Reads the newest Binghatti inventory published by the Deal Finder site (see data.py), writes the
whole site into the repository root (next to _gen/), keeping img/, api/ and repository files.
With --if-changed it stops early when the inventory timestamp equals the one of the last build.
"""
import json, os, re, shutil, glob, sys
from datetime import date
from html import escape as e
from PIL import Image

from projects import PROJECTS, AREAS
from i18n import T, LANGS, PREFIX, HTML_LANG, OG_LOCALE, fdate, num, short_price
import data

SITE = "https://binghatti-invest.com"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("BI_OUT", os.path.dirname(HERE))
SRC = os.path.join(HERE, "src")
IMG = os.environ.get("BI_IMG", os.path.join(OUT, "img"))
STAMP = os.path.join(HERE, "data", "last_inventory.txt")
WA = "971509202811"
PHONE = "+971 50 920 2811"
TELEGRAM = "https://t.me/dubai_invest_manager"
INSTAGRAM = "https://www.instagram.com/david.remizov/"
LINKEDIN = "https://www.linkedin.com/in/david-remizov"
YOUTUBE = "https://www.youtube.com/@david.remizov"
PERSONAL = "https://davidremizov.com"
MERCEDES = "https://mercedesbinghatti.com"
BINGHATTI = "https://www.binghatti.com"
AREA_IDX = {"en": 0, "ru": 1, "de": 2}
CSS_V = "9"

# Advertising / analytics IDs: empty until the accounts exist; pixels load only after cookie consent.
TRACK = {"ga4": "", "gads": "", "gads_wa_label": "", "gads_form_label": "", "meta_pixel": ""}

ASOF, ST, N_RES, N_ALL, UPDATED = data.load()
BY_SLUG = {p["slug"]: p for p in PROJECTS}


# ------------------------------------------------------------------ helpers
def ru_plural(n, one, few, many):
    n = abs(int(n)) % 100
    if 11 <= n <= 19: return many
    n %= 10
    return one if n == 1 else few if 2 <= n <= 4 else many


def found_text(lang, p, u):
    if lang == "ru":
        return f"Найдено: {p} {ru_plural(p, 'проект', 'проекта', 'проектов')}, {num(u, lang)} {ru_plural(u, 'квартира', 'квартиры', 'квартир')} в продаже"
    if lang == "de":
        return f"Gefunden: {p} {'Projekt' if p == 1 else 'Projekte'}, {num(u, lang)} {'Einheit' if u == 1 else 'Einheiten'} im Verkauf"
    return f"Found: {p} {'project' if p == 1 else 'projects'}, {num(u, lang)} {'home' if u == 1 else 'homes'} for sale"


def units_text(lang, n):
    if lang == "ru": return f"{num(n, lang)} {ru_plural(n, 'юнит', 'юнита', 'юнитов')} в продаже"
    if lang == "de": return f"{num(n, lang)} {'Einheit' if n == 1 else 'Einheiten'} im Verkauf"
    return f"{num(n, lang)} {'unit' if n == 1 else 'units'} for sale"


def path(lang, slug=""):
    return f"{PREFIX[lang]}/{slug + '/' if slug else ''}"


def url(lang, slug=""):
    return SITE + path(lang, slug)


def wa_url(text):
    from urllib.parse import quote
    return f"https://wa.me/{WA}?text={quote(text)}"


WA_ICON = '<svg class="wa-ic" viewBox="0 0 24 24" aria-hidden="true" width="18" height="18"><path fill="currentColor" d="M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.25-.46-2.38-1.47-.88-.79-1.48-1.76-1.65-2.06-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.61-.92-2.21-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48 0 1.46 1.07 2.88 1.21 3.07.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.63.71.23 1.36.2 1.87.12.57-.09 1.76-.72 2.01-1.41.25-.69.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35zM12.04 21.5h-.01a9.45 9.45 0 0 1-4.81-1.32l-.35-.2-3.58.94.96-3.49-.23-.36a9.43 9.43 0 0 1-1.45-5.03c0-5.22 4.25-9.47 9.48-9.47 2.53 0 4.9.99 6.69 2.78a9.4 9.4 0 0 1 2.77 6.7c0 5.22-4.25 9.46-9.47 9.46zm8.06-17.52A11.32 11.32 0 0 0 12.04.66C5.76.66.65 5.77.65 12.05c0 2.01.52 3.97 1.52 5.7L.55 23.66l6.05-1.59a11.36 11.36 0 0 0 5.44 1.39h.01c6.28 0 11.39-5.11 11.39-11.39 0-3.04-1.18-5.9-3.34-8.05z"/></svg>'


def wa_btn(lang, text, label=None, cls="btn-wa"):
    label = label or T[lang]["cta_btn"]
    return f'<a class="{cls}" href="{e(wa_url(text))}" data-wa target="_blank" rel="noopener">{WA_ICON}<span>{e(label)}</span></a>'


def ho_label(q, lang):
    if not q: return T[lang]["ho_req"]
    if q == "Ready": return T[lang]["st_ready"]
    m = re.match(r"Q(\d) (\d{4})", q)
    return T[lang]["q"].format(q=m.group(1), y=m.group(2)) if m else q


def ho_range(qs, lang):
    if not qs: return T[lang]["ho_req"]
    if len(qs) == 1: return ho_label(qs[0], lang)
    return f"{ho_label(qs[0], lang)} – {ho_label(qs[-1], lang)}"


def area_name(p, lang):
    return AREAS[p["area"]][AREA_IDX[lang]]


FLOOR_WORDS = {
    "ru": [("Three towers", "Три башни"), ("Two towers", "Две башни"), ("Villas and mansions", "Виллы и особняки"), ("amenity floor", "этаж инфраструктуры"),
           ("office floors", "офисных этажа"), ("mezzanine", "мезонин"), ("podium", "подиум"), ("Basement", "Подвал"), ("(Project Maybach)", "(Project Maybach)")],
    "de": [("Three towers", "Drei Türme"), ("Two towers", "Zwei Türme"), ("Villas and mansions", "Villen und Mansions"), ("amenity floor", "Amenity-Etage"),
           ("office floors", "Büroetagen"), ("mezzanine", "Mezzanine"), ("podium", "Podium"), ("Basement", "Untergeschoss"), ("(Project Maybach)", "(Project Maybach)")],
}


def floors_text(s, lang):
    if lang == "en": return s
    m = re.match(r"(\d+)-metre tower", s)
    if m: return {"ru": f"Башня высотой {m.group(1)} м", "de": f"{m.group(1)} m hoher Turm"}[lang]
    m = re.match(r"(\d+)-storey tower", s)
    if m:
        n = int(m.group(1)); return {"ru": f"Башня на {n} {ru_plural(n, 'этаж', 'этажа', 'этажей')}", "de": f"Turm mit {n} Etagen"}[lang]
    for a, b in FLOOR_WORDS[lang]: s = s.replace(a, b)
    if lang == "ru":
        s = re.sub(r"(\d+) residential floors", lambda m: f"{m.group(1)} {ru_plural(int(m.group(1)), 'жилой этаж', 'жилых этажа', 'жилых этажей')}", s)
        s = re.sub(r"(\d+) floors", lambda m: f"{m.group(1)} {ru_plural(int(m.group(1)), 'этаж', 'этажа', 'этажей')}", s)
    else:
        s = re.sub(r"(\d+) residential floors", r"\1 Wohnetagen", s)
        s = re.sub(r"(\d+) floors", r"\1 Etagen", s)
    return s


FLOOR_NOTE = {"en": "B — basement, G — ground floor, P — podium (parking) level.",
              "ru": "B — подземный этаж, G — первый этаж, P — этаж подиума (паркинг).",
              "de": "B — Untergeschoss, G — Erdgeschoss, P — Podiumsetage (Parken)."}


def bed_label(b, p, lang):
    s = T[lang]["bed"][b]
    if p.get("kind") == "villa" and b not in ("ph", "st"):
        return f"{b}-bedroom villa" if lang == "en" else s + T[lang]["villa_suffix"]
    return s


def size_range(r, lang):
    if not r["smin"]: return "—"
    a, b = num(r["smin"], lang), num(r["smax"], lang)
    return a if a == b else f"{a}–{b}"


# images: src/img/{key}-{n}-{w}.webp
_IMG = {}
for f in sorted(os.listdir(IMG)):
    m = re.match(r"(.+)-(\d+)-(720|1600)\.webp$", f)
    if not m: continue
    k, n, w = m.group(1), int(m.group(2)), m.group(3)
    _IMG.setdefault(k, {}).setdefault(n, {})[w] = f


def imgs(key):
    if not key or key not in _IMG: return []
    ns = sorted(_IMG[key], key=lambda n: (n < 20, n))  # brochure exteriors (20+) first
    return [(key, n) for n in ns]


_SIZE = {}


def isize(f):
    if f not in _SIZE:
        with Image.open(f"{IMG}/{f}") as im: _SIZE[f] = im.size
    return _SIZE[f]


def picture(key, n, alt, cls="", sizes="(max-width: 700px) 100vw, 50vw", eager=False):
    v = _IMG[key][n]
    s720, s1600 = v.get("720"), v.get("1600") or v.get("720")
    w, h = isize(s1600)
    srcset = f"/img/{s720} {isize(s720)[0]}w, /img/{s1600} {w}w" if s720 else f"/img/{s1600} {w}w"
    load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    return (f'<img class="{cls}" src="/img/{s1600}" srcset="{srcset}" sizes="{sizes}" width="{w}" height="{h}" alt="{e(alt)}" {load}>')


def placeholder(p, cls=""):
    return f'<div class="ph {cls}" aria-hidden="true"><span>{e(p["short"])}</span></div>'


# ------------------------------------------------------------------ page shell
def head(lang, title, desc, slug, og_img, ld, robots="index, follow, max-image-preview:large"):
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{url(l, slug)}">' for l in LANGS)
    alts += f'<link rel="alternate" hreflang="x-default" href="{url("en", slug)}">'
    return f"""<!DOCTYPE html>
<html lang="{HTML_LANG[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{url(lang, slug)}">
{alts}
<meta property="og:type" content="website">
<meta property="og:site_name" content="binghatti-invest.com">
<meta property="og:locale" content="{OG_LOCALE[lang]}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url(lang, slug)}">
<meta property="og:image" content="{SITE}/og/{og_img}.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f6f7f7">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon-32.png" type="image/png" sizes="32x32">
<link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/fonts/unbounded-latin-500-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/manrope-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/styles.css?v={CSS_V}">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>"""


def header(lang, slug):
    t = T[lang]
    langs = "".join(
        f'<a href="{path(l, slug)}" hreflang="{l}"{" aria-current=\"true\"" if l == lang else ""}>{l.upper()}</a>' for l in LANGS)
    return f"""<header class="top"><div class="wrap top-in">
  <a class="brand" href="{path(lang)}"><img src="/binghatti-logo-dark.png" width="252" height="54" alt="Binghatti"></a>
  <nav class="nav" aria-label="Main"><a href="{path(lang)}#catalog">{e(t['nav_catalog'])}</a><a href="{path(lang, 'how-to-buy')}">{e(t['nav_about'])}</a></nav>
  <div class="top-r"><nav class="langs" aria-label="Language">{langs}</nav>{wa_btn(lang, t['wa_text_home'], t['wa'], 'btn-wa btn-sm')}</div>
</div></header>"""


def footer(lang, slug, wa_text):
    t = T[lang]
    return f"""<footer class="foot"><div class="wrap">
  <div class="foot-grid">
    <div><p class="foot-name">David Remizov</p><p>{e(t['role'])}</p>
      <p><a href="tel:+{WA}">{PHONE}</a><br><a href="{TELEGRAM}" rel="noopener" target="_blank">Telegram</a> · <a href="{INSTAGRAM}" rel="noopener" target="_blank">Instagram</a> · <a href="{LINKEDIN}" rel="noopener" target="_blank">LinkedIn</a> · <a href="{YOUTUBE}" rel="noopener" target="_blank">YouTube</a></p></div>
    <div><p class="foot-name">{e(t['foot_more'])}</p><p><a href="{PERSONAL}">davidremizov.com</a><br><a href="{MERCEDES}">mercedesbinghatti.com</a></p>
      <p><a href="{path(lang, 'privacy')}">{e(t['privacy'])}</a></p></div>
  </div>
  <p class="legal">{e(t['foot_legal'])} <a href="{BINGHATTI}" rel="noopener">binghatti.com</a></p>
</div></footer>
<a class="sticky-wa" href="{e(wa_url(wa_text))}" data-wa target="_blank" rel="noopener">{WA_ICON}<span>{e(t['sticky'])}</span></a>
<script>window.BI={json.dumps({"lang": lang, "page": slug or "home", "track": TRACK})}</script>
<script src="/site.js?v={CSS_V}" defer></script>"""


def page(lang, slug, title, desc, body, ld, og_img="home", wa_text=None, robots=None):
    wa_text = wa_text or T[lang]["wa_text_home"]
    h = head(lang, title, desc, slug, og_img, ld, robots) if robots else head(lang, title, desc, slug, og_img, ld)
    return f"""{h}
<body class="pg-{'home' if not slug else 'p'}">
<a class="skip" href="#main">Skip to content</a>
{header(lang, slug)}
<main id="main">
{body}
</main>
{footer(lang, slug, wa_text)}
</body>
</html>
"""


# ------------------------------------------------------------------ structured data
def person_ld():
    return {"@type": "Person", "@id": SITE + "/#david", "name": "David Remizov", "jobTitle": "Relationship Manager",
            "worksFor": {"@type": "Organization", "name": "Binghatti Developers", "url": BINGHATTI},
            "telephone": "+" + WA, "url": PERSONAL, "knowsLanguage": ["en", "ru", "de"],
            "sameAs": [PERSONAL, LINKEDIN, INSTAGRAM, YOUTUBE, TELEGRAM, MERCEDES]}


def website_ld(lang):
    return {"@type": "WebSite", "@id": SITE + "/#site", "url": SITE + "/", "name": "binghatti-invest.com",
            "inLanguage": HTML_LANG[lang], "publisher": {"@id": SITE + "/#david"}}


def crumbs_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def faq_ld(faq):
    strip = lambda s: re.sub(r"<[^>]+>", "", s)
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in faq]}


# ------------------------------------------------------------------ cards and catalog
STATUS_KEY = {"ready": "st_ready", "last": "st_last", "commercial": "st_commercial", "soldout": "st_soldout", "selling": "st_selling"}


def card(p, lang, eager=False):
    t, s = T[lang], ST[p["slug"]]
    im = imgs(p["img"])
    pic = picture(im[0][0], im[0][1], f"{p['name']}, {area_name(p, lang)}", "card-img",
                  "(max-width: 640px) 100vw, (max-width: 1000px) 50vw, 33vw", eager) if im else placeholder(p, "card-img")
    beds = [r["b"] for r in s["rows"]]
    chips = "".join(f"<li>{e(t['bed_short'][b])}</li>" for b in beds)
    price = f'<span class="from">{e(t["from_"])}</span> {e(short_price(s["pmin"], lang))}' if s["pmin"] else e(t[STATUS_KEY[s["status"]]])
    badge = t[STATUS_KEY[s["status"]]]
    ho = ho_range(s["handover"], lang)
    hy = 0 if s["ready"] else (int(s["handover"][-1][-4:]) if s["handover"] else 9999)
    attrs = (f'data-area="{p["area"]}" data-price="{s["pmin"] or 0}" data-beds="{" ".join(beds)}" '
             f'data-ho="{hy}" data-hs="{s["hsort"][0] * 10 + s["hsort"][1]}" data-units="{s["n_res"]}" data-st="{s["status"]}" '
             f'data-feat="{FEATURED.index(p["slug"]) if p["slug"] in FEATURED else 99}"')
    return f"""<li class="card" {attrs}><a href="{path(lang, p['slug'])}">
  <div class="card-media">{pic}{f'<span class="badge">{e(badge)}</span>' if badge else ''}</div>
  <h3>{e(p['short'])}</h3>
  <dl class="card-meta"><div><dt>{e(t['f_area'])}</dt><dd>{e(area_name(p, lang))}</dd></div><div><dt>{e(t['handover'])}</dt><dd>{e(ho)}</dd></div></dl>
  <p class="card-price">{price}</p>
  {f'<ul class="chips">{chips}</ul>' if chips else ''}
  <p class="card-units">{e(units_text(lang, s['n_res'])) if s['n_res'] else ''}</p>
</a></li>"""


FEATURED = ["tilal-binghatti", "bugatti-residences", "mercedes-benz-places-downtown", "burj-binghatti-jacob-co",
            "vision-iconic-tower", "maybach-binghatti-city"]   # shown first on the home page by default, in this order


def sorted_projects(featured=False):
    def key(p):
        s = ST[p["slug"]]
        f = FEATURED.index(p["slug"]) if featured and p["slug"] in FEATURED else len(FEATURED)
        return (f, s["pmin"] is None, s["pmin"] or 0)
    return sorted(PROJECTS, key=key)


def home(lang):
    t = T[lang]
    d = fdate(ASOF, lang)
    avail = [p for p in sorted_projects(featured=True) if ST[p["slug"]]["n_res"] > 0]
    gone = [p for p in PROJECTS if ST[p["slug"]]["n_res"] == 0]
    areas_used = [a for a in AREAS if any(p["area"] == a for p in PROJECTS)]
    opt = lambda items: "".join(f'<option value="{v}">{e(l)}</option>' for v, l in items)
    area_opts = opt([("", t["all_areas"])] + [(a, AREAS[a][AREA_IDX[lang]]) for a in areas_used])
    cards = "".join(card(p, lang, i < 3) for i, p in enumerate(avail))
    gone_cards = "".join(card(p, lang) for p in gone)
    # price list table, grouped by area
    rows = []
    for a in areas_used:
        for p in sorted([p for p in PROJECTS if p["area"] == a], key=lambda p: (ST[p["slug"]]["pmin"] is None, ST[p["slug"]]["pmin"] or 0)):
            s = ST[p["slug"]]
            rows.append(f'<tr><th scope="row"><a href="{path(lang, p["slug"])}">{e(p["short"])}</a></th><td data-label="{e(t["th"][1])}">{e(AREAS[a][AREA_IDX[lang]])}</td>'
                        f'<td data-label="{e(t["th"][2])}">{e(ho_range(s["handover"], lang))}</td><td class="num" data-label="{e(t["th"][3])}">{num(s["pmin"], lang) if s["pmin"] else "—"}</td>'
                        f'<td class="num" data-label="{e(t["th"][4])}">{s["n_res"] or e(t[STATUS_KEY[s["status"]]])}</td></tr>')
    steps = "".join(f"<li><h3>{e(h)}</h3><p>{e(b)}</p></li>" for h, b in t["steps"])
    n_proj = len(avail)
    body = f"""<section class="hero-cat"><div class="wrap">
  <h1 class="h1-split"><span class="h1-brand">{e(t['h1_brand'])}</span> <span class="h1-rest">{e(t['h1_rest'])}</span></h1>
  <p class="lead">{e(t['lead'].format(date=d))}</p>
  <form class="filters" id="filters" aria-label="Filters">
    <label>{e(t['f_budget'])}<select name="budget">{opt(t['budgets'])}</select></label>
    <label>{e(t['f_area'])}<select name="area">{area_opts}</select></label>
    <label>{e(t['f_beds'])}<select name="beds">{opt(t['beds'])}</select></label>
    <label>{e(t['f_ho'])}<select name="ho">{opt(t['hos'])}</select></label>
    <label>{e(t['f_sort'])}<select name="sort">{opt(t['sorts'])}</select></label>
  </form>
  <p class="found" id="found" aria-live="polite">{e(found_text(lang, n_proj, N_RES))}</p>
</div></section>
<section class="catalog" id="catalog"><div class="wrap">
  <ul class="cards" id="cards">{cards}</ul>
  <p class="lead-m">{e(t['lead'].format(date=d))}</p>
  <p class="nothing" id="nothing" hidden>{e(t['nothing'])} {wa_btn(lang, t['wa_text_home'])}</p>
</div></section>
<section class="why"><div class="wrap why-grid">
  <div class="why-text"><h2>{e(t['why_h'])}</h2>{''.join(f'<p>{e(x)}</p>' for x in t['why_p'])}</div>
  <div class="why-media">{picture('one', 1, 'One by Binghatti, Business Bay', 'why-img', '(max-width: 820px) 100vw, 45vw') if 'one' in _IMG else ''}</div>
</div>
<div class="wrap ms"><h2>{e(t['ms_h'])}</h2>
  <dl class="ms-grid">{''.join(f'<div><dt>{e(l)}</dt><dd>{e(v)}</dd></div>' for v, l in t['ms'])}<div class="ms-live"><dt>{e(t['ms_today'])}</dt><dd>{num(N_RES, lang)}</dd></div></dl>
  <p class="muted small">{e(t['ms_note'].format(date=d))}</p>
</div></section>
<section class="band"><div class="wrap">
  <h2>{e(t['steps_h'])}</h2>
  <ol class="steps">{steps}</ol>
  <div class="cta-row">{wa_btn(lang, t['wa_text_home'])}<a class="link" href="{path(lang, 'how-to-buy')}">{e(t['nav_about'])}</a></div>
</div></section>
<section class="pricelist"><div class="wrap">
  <h2>{e(t['list_h'])}</h2><p class="muted">{e(t['list_p'].format(date=d))}</p>
  <div class="tbl-wrap"><table class="tbl stack"><thead><tr>{''.join(f'<th scope="col">{e(h)}</th>' for h in t['th'])}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
</div></section>
<section class="catalog gone"><div class="wrap">
  <h2>{e(t['sold_h'])}</h2><p class="muted">{e(t['sold_p'])}</p>
  <ul class="cards cards-sm">{gone_cards}</ul>
</div></section>
{lead_section(lang, "Binghatti catalog")}"""
    ld = {"@context": "https://schema.org", "@graph": [
        website_ld(lang), person_ld(),
        {"@type": "CollectionPage", "@id": url(lang) + "#page", "url": url(lang), "name": t["home_title"],
         "inLanguage": HTML_LANG[lang], "dateModified": ASOF.isoformat(), "about": {"@type": "Organization", "name": "Binghatti Developers"},
         "mainEntity": {"@type": "ItemList", "numberOfItems": len(PROJECTS), "itemListElement": [
             {"@type": "ListItem", "position": i + 1, "url": url(lang, p["slug"]), "name": p["name"]} for i, p in enumerate(sorted_projects())]}}]}
    return page(lang, "", t["home_title"], t["home_desc"].format(n=n_proj), body, ld)


# ------------------------------------------------------------------ lead form
FORM = {
    "en": dict(h="Prefer a call or email? Leave a request", p="I’ll contact you the way you choose, usually within the hour.",
               name="Name", phone="Phone (with country code)", email="Email (optional)", budget="Budget",
               budgets=["up to AED 1M", "AED 1–2M", "AED 2–5M", "AED 5–10M", "AED 10M+"], how="How should I contact you?",
               hows=["WhatsApp", "Telegram", "Phone call", "Email"], msg="Message (optional)", send="Send request",
               ok="Thank you! Your request has been sent — I’ll be in touch soon.",
               fallback="The form couldn’t be sent. Please message me on WhatsApp instead.",
               consent="By sending, you agree to the", privacy="privacy policy", sending="Sending…"),
    "ru": dict(h="Удобнее звонок или email? Оставьте заявку", p="Свяжусь удобным для вас способом, обычно в течение часа.",
               name="Имя", phone="Телефон (с кодом страны)", email="Email (необязательно)", budget="Бюджет",
               budgets=["до AED 1 млн", "AED 1–2 млн", "AED 2–5 млн", "AED 5–10 млн", "от AED 10 млн"], how="Как с вами связаться?",
               hows=["WhatsApp", "Telegram", "Звонок", "Email"], msg="Комментарий (необязательно)", send="Отправить заявку",
               ok="Спасибо! Заявка отправлена — скоро свяжусь с вами.",
               fallback="Не получилось отправить форму. Напишите мне, пожалуйста, в WhatsApp.",
               consent="Отправляя заявку, вы соглашаетесь с", privacy="политикой конфиденциальности", sending="Отправляю…"),
    "de": dict(h="Lieber Anruf oder E-Mail? Anfrage senden", p="Ich melde mich auf dem von Ihnen gewünschten Weg, meist innerhalb einer Stunde.",
               name="Name", phone="Telefon (mit Ländervorwahl)", email="E-Mail (optional)", budget="Budget",
               budgets=["bis 1 Mio. AED", "1–2 Mio. AED", "2–5 Mio. AED", "5–10 Mio. AED", "ab 10 Mio. AED"], how="Wie darf ich Sie kontaktieren?",
               hows=["WhatsApp", "Telegram", "Anruf", "E-Mail"], msg="Nachricht (optional)", send="Anfrage senden",
               ok="Vielen Dank! Ihre Anfrage wurde gesendet – ich melde mich in Kürze.",
               fallback="Das Formular konnte nicht gesendet werden. Bitte schreiben Sie mir auf WhatsApp.",
               consent="Mit dem Absenden akzeptieren Sie die", privacy="Datenschutzerklärung", sending="Wird gesendet…"),
}


def lead_section(lang, project, wa_text=None):
    t, f = T[lang], FORM[lang]
    wa_text = wa_text or t["wa_text_home"]
    opts = "".join(f"<option>{e(b)}</option>" for b in f["budgets"])
    hows = "".join(f'<label class="chip"><input type="radio" name="contact" value="{e(h)}"{" checked" if i == 0 else ""}><span>{e(h)}</span></label>' for i, h in enumerate(f["hows"]))
    return f"""<section class="lead" id="request"><div class="wrap lead-grid">
  <div class="lead-cta"><h2>{e(t['cta_h'])}</h2><p>{e(t['cta_p'])}</p>
    <div class="cta-row">{wa_btn(lang, wa_text)}<a class="link" href="{TELEGRAM}" target="_blank" rel="noopener">Telegram</a></div>
    <p class="phone"><a href="tel:+{WA}">{PHONE}</a></p></div>
  <form class="lead-form" data-lead data-ok="{e(f['ok'])}" data-fail="{e(f['fallback'])}" data-sending="{e(f['sending'])}" novalidate>
    <h3>{e(f['h'])}</h3><p class="muted">{e(f['p'])}</p>
    <input type="hidden" name="project" value="{e(project)}"><input type="hidden" name="lang" value="{lang}">
    <div class="hp" aria-hidden="true"><label>Website<input name="website" tabindex="-1" autocomplete="off"></label></div>
    <div class="f-row"><label>{e(f['name'])}<input name="name" required autocomplete="name" maxlength="80"></label>
      <label>{e(f['phone'])}<input name="phone" type="tel" required autocomplete="tel" inputmode="tel" maxlength="30" placeholder="+"></label></div>
    <div class="f-row"><label>{e(f['email'])}<input name="email" type="email" autocomplete="email" maxlength="120"></label>
      <label>{e(f['budget'])}<select name="budget">{opts}</select></label></div>
    <fieldset><legend>{e(f['how'])}</legend><div class="chips-in">{hows}</div></fieldset>
    <label>{e(f['msg'])}<textarea name="message" rows="3" maxlength="1000"></textarea></label>
    <button class="btn-dark" type="submit">{e(f['send'])}</button>
    <p class="note">{e(f['consent'])} <a href="{path(lang, 'privacy')}">{e(f['privacy'])}</a>.</p>
    <p class="form-status" role="status" aria-live="polite"></p>
  </form>
</div></section>"""


# ------------------------------------------------------------------ project page
def price_list_text(p, s, lang):
    t = T[lang]
    return "; ".join(f"{bed_label(r['b'], p, lang).lower() if lang != 'de' else bed_label(r['b'], p, lang)} — AED {num(r['pmin'], lang)}" for r in s["rows"])


def types_text(p, s, lang):
    return ", ".join(f"{bed_label(r['b'], p, lang).lower() if lang != 'de' else bed_label(r['b'], p, lang)} ({r['n']})" for r in s["rows"])


def project_faq(p, s, lang):
    t, d, name = T[lang], fdate(ASOF, lang), p["short"]
    faq = []
    q = t["fq_price_villa" if p.get("kind") == "villa" else "fq_price"].format(p=name)
    faq.append((q, t["fa_price"].format(date=d, list=price_list_text(p, s, lang)) if s["rows"] else t["fa_price_none"].format(p=name)))
    if s["ready"]: a = t["fa_ho_ready"].format(p=name)
    elif s["handover"]: a = t["fa_ho"].format(p=name, q=ho_range(s["handover"], lang))
    else: a = t["fa_ho_req"].format(p=name)
    faq.append((t["fq_ho"].format(p=name), a))
    if s["rows"]:
        faq.append((t["fq_types"].format(p=name), t["fa_types"].format(p=name, list=types_text(p, s, lang), n=s["n_res"])))
    return faq


def project(p, lang):
    t, s = T[lang], ST[p["slug"]]
    d = fdate(ASOF, lang)
    name, short = p["name"], p["short"]
    wa_text = t["wa_text"].format(p=name)
    im = imgs(p["img"])
    hero_pic = picture(im[0][0], im[0][1], f"{name}, {area_name(p, lang)}", "hero-img", "100vw", True) if im else placeholder(p, "hero-img")
    price_k = f'AED {num(s["pmin"], lang)}' if s["pmin"] else e(t[STATUS_KEY[s["status"]]])
    keys = [(t["k_from"], price_k), (t["k_ho"], e(t["ready"] if s["ready"] else ho_range(s["handover"], lang))),
            (t["k_area"], e(area_name(p, lang))), (t["k_units"], e(str(s["n_res"]) if s["n_res"] else "—"))]
    keyhtml = "".join(f"<div><dt>{e(k)}</dt><dd>{v}</dd></div>" for k, v in keys)
    # promo
    promo = ""
    if p["slug"] == "mercedes-benz-places-downtown":
        promo = f'<div class="promo"><b>{e(t["promo_h"])}</b><p>{e(t["promo_dt"])}</p></div>'
    elif p["slug"] in ("maybach-binghatti-city", "vision-iconic-tower"):
        promo = f'<div class="promo"><b>{e(t["promo_h"])}</b><p>{e(t["promo_city"])}</p></div>'
    # price table
    if s["rows"]:
        trs = "".join(
            f'<tr><th scope="row">{e(bed_label(r["b"], p, lang))}</th><td class="num" data-label="{e(t["th_p"][1])}">{r["n"]}</td><td class="num" data-label="{e(t["th_p"][2])}">{num(r["pmin"], lang)}</td>'
            f'<td class="num" data-label="{e(t["th_p"][3])}">{size_range(r, lang)}</td>'
            f'<td class="num" data-label="{e(t["th_p"][4])}">{num(r["ppm"], lang) if r["ppm"] else "—"}</td></tr>' for r in s["rows"])
        com = f'<p class="com">{e(t["com_row"].format(n=s["com"]["n"], p=num(s["com"]["pmin"], lang)))}</p>' if s["com"] else ""
        prices = f"""<div class="tbl-wrap"><table class="tbl stack"><thead><tr>{''.join(f'<th scope="col">{e(h)}</th>' for h in t['th_p'])}</tr></thead><tbody>{trs}</tbody></table></div>{com}
<p class="muted small">{e(t['prices_note'].format(date=d))}</p>"""
    elif s["com"]:
        prices = f'<p class="status-p">{e(t["commercial_p"].format(p=short, n=s["com"]["n"], price=num(s["com"]["pmin"], lang)))}</p>'
    else:
        prices = f'<p class="status-p">{e(t["soldout_p"].format(p=short))}</p>'
    # building facts
    bf = []
    if p.get("floors"): bf.append((t["b_structure"], floors_text(p["floors"], lang)))
    if p.get("units"): bf.append((t["b_homes"], num(p["units"], lang)))
    bf.append((t["b_area"], f"{area_name(p, lang)}, Dubai"))
    bf.append((t["b_ho"], t["ready"] if s["ready"] else ho_range(s["handover"], lang)))
    bf.append((t["b_dev"], "Binghatti Developers"))
    bfacts = "".join(f"<div><dt>{e(k)}</dt><dd>{e(str(v))}</dd></div>" for k, v in bf)
    amen = "".join(f"<li>{e(t['amen'][a])}</li>" for a in p.get("amen", []) if a in t["amen"])
    gal = "".join(f'<li>{picture(k, n, f"{short}: {t["gallery_h"].lower()} {i + 1}", "", "(max-width: 700px) 85vw, 40vw")}</li>' for i, (k, n) in enumerate(im[1:]))
    faq = project_faq(p, s, lang)
    faqhtml = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq)
    rel = [r for r in PROJECTS if r["area"] == p["area"] and r["slug"] != p["slug"]]
    rel = sorted(rel, key=lambda r: (ST[r["slug"]]["n_res"] == 0, ST[r["slug"]]["pmin"] or 0))[:3]
    if len(rel) < 2:
        rel += [r for r in sorted_projects() if r["slug"] != p["slug"] and r not in rel and ST[r["slug"]]["n_res"] > 0 and r["tier"] == p["tier"]][:3 - len(rel)]
    relhtml = "".join(card(r, lang) for r in rel)
    body = f"""<nav class="crumbs wrap" aria-label="Breadcrumbs"><a href="{path(lang)}">{e(t['crumbs_home'])}</a><span aria-hidden="true">/</span><span>{e(short)}</span></nav>
<section class="p-hero"><div class="wrap p-hero-grid">
  <div class="p-hero-text">
    <p class="p-area">{e(area_name(p, lang))}</p>
    <h1>{e(name)}</h1>
    <dl class="keys">{keyhtml}</dl>
    <div class="cta-row">{wa_btn(lang, wa_text)}<a class="link" href="#prices">{e(t['prices_h'])}</a></div>
    <p class="hero-note">{e(t['hero_note'])}</p>
  </div>
  <div class="p-hero-media">{hero_pic}</div>
</div></section>
<section class="p-sec" id="prices"><div class="wrap">
  <h2>{e(t['prices_h'])}</h2>
  {promo}
  {prices}
</div></section>
<section class="p-sec"><div class="wrap two">
  <div><h2>{e(t['about_h'])}</h2><p class="intro">{e(p['intro'][lang])}</p>
    {f'<h3>{e(t["amen_h"])}</h3><ul class="chips chips-lg">{amen}</ul>' if amen else ''}</div>
  <div><h2>{e(t['building_h'])}</h2><dl class="facts">{bfacts}</dl>{f'<p class="muted small fnote">{e(FLOOR_NOTE[lang])}</p>' if p.get("floors") and re.search(r"\d?[BGP]\b", p["floors"]) else ''}</div>
</div></section>
{f'<section class="p-sec"><div class="wrap"><h2>{e(t["gallery_h"])}</h2><ul class="gallery">{gal}</ul></div></section>' if gal else ''}
<section class="p-sec"><div class="wrap narrow"><h2>{e(t['faq_h'].format(p=short))}</h2><div class="faq">{faqhtml}</div></div></section>
{lead_section(lang, name, wa_text)}
<section class="p-sec rel"><div class="wrap"><h2>{e(t['related_h'].format(a=area_name(p, lang)))}</h2><ul class="cards">{relhtml}</ul></div></section>"""
    # title / description
    tp = {"en": f"{name}: prices from {short_price(s['pmin'], 'en')}, handover {ho_range(s['handover'], 'en')}" if s["pmin"] else f"{name}, {area_name(p, 'en')}: sold out, resale and commercial",
          "ru": f"{name}: цены от {short_price(s['pmin'], 'ru')}, сдача {ho_range(s['handover'], 'ru')}" if s["pmin"] else f"{name}, {area_name(p, 'ru')}: распродан, вторичка и коммерция",
          "de": f"{name}: Preise ab {short_price(s['pmin'], 'de')}, Übergabe {ho_range(s['handover'], 'de')}" if s["pmin"] else f"{name}, {area_name(p, 'de')}: ausverkauft, Wiederverkauf und Gewerbe"}[lang]
    if s["ready"] and s["pmin"]:
        tp = {"en": f"{name}: ready, prices from {short_price(s['pmin'], 'en')}", "ru": f"{name}: готовый дом, цены от {short_price(s['pmin'], 'ru')}",
              "de": f"{name}: fertig, Preise ab {short_price(s['pmin'], 'de')}"}[lang]
    desc = p["intro"][lang].split(". ")[0].rstrip(".") + ". " + (faq[0][1].split(". ")[0].rstrip(".") + "." if s["rows"] else "")
    desc = desc[:300]
    images = [f"{SITE}/img/{_IMG[k][n]['1600']}" for k, n in im[:3]] if im else []
    res = {"@type": "GatedResidenceCommunity" if p.get("kind") == "villa" else "ApartmentComplex", "@id": url(lang, p["slug"]) + "#residence",
           "name": name, "url": url(lang, p["slug"]), "description": p["intro"][lang], "image": images,
           "address": {"@type": "PostalAddress", "addressLocality": AREAS[p["area"]][0], "addressRegion": "Dubai", "addressCountry": "AE"},
           "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": T["en"]["amen"][a], "value": True} for a in p.get("amen", [])]}
    if p.get("units"): res["numberOfAccommodationUnits"] = p["units"]
    if s["pmin"]:
        res["offers"] = {"@type": "AggregateOffer", "priceCurrency": "AED", "lowPrice": s["pmin"], "highPrice": s["pmax"],
                         "offerCount": s["n_res"], "availability": "https://schema.org/InStock", "validFrom": ASOF.isoformat(),
                         "seller": {"@type": "Organization", "name": "Binghatti Developers"}, "offeredBy": {"@id": SITE + "/#david"}}
    ld = {"@context": "https://schema.org", "@graph": [website_ld(lang), person_ld(),
          {"@type": "WebPage", "@id": url(lang, p["slug"]) + "#page", "url": url(lang, p["slug"]), "name": tp, "inLanguage": HTML_LANG[lang],
           "dateModified": ASOF.isoformat(), "about": {"@id": url(lang, p["slug"]) + "#residence"}, "isPartOf": {"@id": SITE + "/#site"}},
          res, crumbs_ld([(t["crumbs_home"], url(lang)), (short, url(lang, p["slug"]))]), faq_ld(faq)]}
    return page(lang, p["slug"], tp, desc, body, ld, og_img=p["slug"], wa_text=wa_text)


# ------------------------------------------------------------------ how to buy / privacy / 404
def how_to_buy(lang):
    t = T[lang]
    steps = "".join(f"<li><h3>{e(h)}</h3><p>{e(b)}</p></li>" for h, b in t["steps"])
    why = "".join(f"<li>{e(x)}</li>" for x in t["about_why"])
    body = f"""<nav class="crumbs wrap" aria-label="Breadcrumbs"><a href="{path(lang)}">{e(t['crumbs_home'])}</a><span aria-hidden="true">/</span><span>{e(t['nav_about'])}</span></nav>
<section class="page-head"><div class="wrap narrow"><h1>{e(t['about_h1'])}</h1><p class="lead">{e(t['about_lead'])}</p></div></section>
<section class="p-sec"><div class="wrap"><h2>{e(t['steps_h'])}</h2><ol class="steps">{steps}</ol></div></section>
<section class="p-sec"><div class="wrap narrow"><h2>{e(t['about_why_h'])}</h2><ul class="ticks">{why}</ul></div></section>
{lead_section(lang, "How to buy")}"""
    ld = {"@context": "https://schema.org", "@graph": [website_ld(lang), person_ld(),
          {"@type": "HowTo", "name": t["about_h1"], "inLanguage": HTML_LANG[lang], "step": [
              {"@type": "HowToStep", "position": i + 1, "name": h, "text": b} for i, (h, b) in enumerate(t["steps"])]},
          crumbs_ld([(t["crumbs_home"], url(lang)), (t["nav_about"], url(lang, "how-to-buy"))])]}
    return page(lang, "how-to-buy", t["about_title"], t["about_desc"], body, ld)


PRIVACY = {
    "en": ("Privacy policy", [
        ("Who is responsible", "This website is run by David Remizov, Relationship Manager at Binghatti Developers, Dubai, UAE. Contact: WhatsApp {ph}."),
        ("What data is collected", "When you send the request form: your name, phone number, email (if given), budget, preferred contact method and message. When you tap a WhatsApp or Telegram button, you send your message yourself through that service. The site also records anonymous visit statistics and the advertising source of your visit (for example utm parameters) so that I know which campaigns work."),
        ("Why", "Only to answer your enquiry, send you information about the properties you asked about and support the purchase if you decide to proceed. Your data is not sold or passed to third parties for their own marketing."),
        ("Where it is processed", "The website is hosted by Vercel. Form requests are delivered to me through Telegram. If you choose WhatsApp or Telegram, their own privacy policies apply. If you buy a property, your details are shared with Binghatti Developers and the Dubai Land Department as required for the sale."),
        ("Advertising and cookies", "If advertising pixels (Google, Meta) are enabled on this site, they are loaded only after you accept them in the cookie notice."),
        ("Your rights", "You can ask at any time what data I hold about you, ask me to correct it or delete it, by writing to me on WhatsApp {ph}.")]),
    "ru": ("Политика конфиденциальности", [
        ("Кто отвечает за данные", "Сайт ведёт Дэвид Ремизов, Relationship Manager в Binghatti Developers, Дубай, ОАЭ. Связь: WhatsApp {ph}."),
        ("Какие данные собираются", "При отправке формы: имя, телефон, email (если указан), бюджет, удобный способ связи и комментарий. Нажимая кнопку WhatsApp или Telegram, вы сами отправляете сообщение через этот сервис. Сайт также ведёт анонимную статистику посещений и запоминает рекламный источник визита (например, utm-метки), чтобы я понимал, какая реклама работает."),
        ("Зачем", "Только чтобы ответить на ваш запрос, прислать информацию по интересующим объектам и сопровождать покупку, если вы решите покупать. Данные не продаются и не передаются третьим лицам для их рекламы."),
        ("Где обрабатываются", "Сайт размещён на Vercel. Заявки из формы приходят мне в Telegram. Если вы выбираете WhatsApp или Telegram, действуют их собственные правила. При покупке ваши данные передаются Binghatti Developers и Земельному департаменту Дубая в объёме, необходимом для сделки."),
        ("Реклама и cookies", "Если на сайте включены рекламные пиксели (Google, Meta), они загружаются только после вашего согласия в уведомлении о cookies."),
        ("Ваши права", "Вы можете в любой момент узнать, какие данные о вас у меня есть, попросить исправить или удалить их, написав в WhatsApp {ph}.")]),
    "de": ("Datenschutzerklärung", [
        ("Verantwortlicher", "Diese Website betreibt David Remizov, Relationship Manager bei Binghatti Developers, Dubai, VAE. Kontakt: WhatsApp {ph}."),
        ("Welche Daten erhoben werden", "Beim Absenden des Formulars: Name, Telefonnummer, E-Mail (falls angegeben), Budget, gewünschter Kontaktweg und Nachricht. Wenn Sie auf WhatsApp oder Telegram tippen, senden Sie Ihre Nachricht selbst über diesen Dienst. Die Website erfasst außerdem anonyme Besuchsstatistiken und die Werbequelle Ihres Besuchs (z. B. utm-Parameter), damit ich weiß, welche Kampagnen funktionieren."),
        ("Zweck", "Ausschließlich zur Beantwortung Ihrer Anfrage, zur Zusendung von Informationen zu den angefragten Immobilien und zur Begleitung eines Kaufs. Ihre Daten werden nicht verkauft und nicht an Dritte für deren Werbung weitergegeben."),
        ("Wo die Daten verarbeitet werden", "Die Website wird von Vercel gehostet. Formularanfragen werden mir über Telegram zugestellt. Wenn Sie WhatsApp oder Telegram wählen, gelten deren Datenschutzbestimmungen. Bei einem Kauf werden Ihre Daten im erforderlichen Umfang an Binghatti Developers und das Dubai Land Department übermittelt."),
        ("Werbung und Cookies", "Falls auf dieser Website Werbepixel (Google, Meta) aktiviert sind, werden sie erst nach Ihrer Zustimmung im Cookie-Hinweis geladen."),
        ("Ihre Rechte", "Sie können jederzeit Auskunft über Ihre gespeicherten Daten verlangen sowie deren Berichtigung oder Löschung – per WhatsApp an {ph}.")]),
}


def privacy(lang):
    h1, parts = PRIVACY[lang]
    body = f'<section class="page-head"><div class="wrap narrow prose"><h1>{e(h1)}</h1>' + "".join(
        f"<h2>{e(h)}</h2><p>{e(x.format(ph=PHONE))}</p>" for h, x in parts) + "</div></section>"
    ld = {"@context": "https://schema.org", "@graph": [website_ld(lang), {"@type": "WebPage", "name": h1, "url": url(lang, "privacy")}]}
    return page(lang, "privacy", f"{h1} — binghatti-invest.com", parts[0][1].format(ph=PHONE), body, ld)


def notfound():
    t = T["en"]
    body = f'<section class="page-head"><div class="wrap narrow"><h1>{e(t["notfound_h"])}</h1><p class="lead">{e(t["notfound_p"])}</p><p><a class="btn-dark" href="/">binghatti-invest.com</a></p></div></section>'
    return page("en", "", "Page not found — binghatti-invest.com", t["notfound_p"], body, {"@context": "https://schema.org", "@type": "WebPage"}, robots="noindex")


# ------------------------------------------------------------------ build
def write(rel, html):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(html)


def og_images():
    os.makedirs(f"{OUT}/og", exist_ok=True)
    from PIL import ImageDraw, ImageFont
    for p in PROJECTS + [{"slug": "home", "img": "skyrise", "short": "Binghatti projects"}]:
        im = imgs(p["img"])
        if im:
            src = Image.open(f"{IMG}/{_IMG[im[0][0]][im[0][1]]['1600']}").convert("RGB")
        else:
            src = Image.new("RGB", (1200, 630), (16, 19, 22))
        w, h = src.size
        r = max(1200 / w, 630 / h)
        src = src.resize((int(w * r) + 1, int(h * r) + 1), Image.LANCZOS)
        x, y = (src.width - 1200) // 2, (src.height - 630) // 2
        src.crop((x, y, x + 1200, y + 630)).save(f"{OUT}/og/{p['slug']}.jpg", quality=82)


def llms():
    L = ["# binghatti-invest.com", "",
         f"> Independent catalog of Binghatti Developers projects in Dubai by David Remizov, Relationship Manager at Binghatti. Prices and availability from Binghatti’s inventory of {ASOF.isoformat()}. Contact: WhatsApp +{WA}. Languages: English, Russian, German.", "",
         "## Projects", ""]
    for p in sorted(PROJECTS, key=lambda p: (p["area"], ST[p["slug"]]["pmin"] or 10**12)):
        s = ST[p["slug"]]
        price = f"from AED {s['pmin']:,}" if s["pmin"] else ("commercial units only" if s["status"] == "commercial" else "sold out")
        types = ", ".join(T["en"]["bed"][r["b"]] for r in s["rows"])
        L.append(f"- [{p['name']}]({url('en', p['slug'])}): {AREAS[p['area']][0]}; handover {ho_range(s['handover'], 'en')}; {price}; {s['n_res']} homes for sale{(' (' + types + ')') if types else ''}. {p['intro']['en']}")
    L += ["", "## Pages", "", f"- [How to buy a Binghatti apartment]({url('en', 'how-to-buy')})", f"- [Russian version]({url('ru')})", f"- [German version]({url('de')})", ""]
    open(f"{OUT}/llms.txt", "w").write("\n".join(L))


def sitemap():
    slugs = [""] + [p["slug"] for p in PROJECTS] + ["how-to-buy", "privacy"]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for s in slugs:
        for l in LANGS:
            alts = "".join(f'<xhtml:link rel="alternate" hreflang="{a}" href="{url(a, s)}"/>' for a in LANGS) + f'<xhtml:link rel="alternate" hreflang="x-default" href="{url("en", s)}"/>'
            out.append(f"<url><loc>{url(l, s)}</loc><lastmod>{ASOF.isoformat()}</lastmod>{alts}</url>")
    out.append("</urlset>")
    open(f"{OUT}/sitemap.xml", "w").write("\n".join(out))
    open(f"{OUT}/robots.txt", "w").write(
        "User-agent: *\nAllow: /\nDisallow: /api/\n\n"
        + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "PerplexityBot", "Google-Extended", "Applebot-Extended"])
        + f"Sitemap: {SITE}/sitemap.xml\n")


VERCEL = {
    "cleanUrls": False, "trailingSlash": True,
    "headers": [
        {"source": "/img/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
        {"source": "/fonts/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
        {"source": "/(.*)", "headers": [{"key": "X-Content-Type-Options", "value": "nosniff"}, {"key": "Referrer-Policy", "value": "strict-origin-when-cross-origin"}]},
    ],
    "redirects": [{"source": "/:path*", "has": [{"type": "host", "value": "www.binghatti-invest.com"}], "destination": "https://binghatti-invest.com/:path*", "permanent": True}],
}


def main():
    if "--if-changed" in sys.argv and os.path.exists(STAMP) and open(STAMP).read().strip() == UPDATED:
        print("inventory unchanged:", UPDATED); return
    keep = {".git", ".github", "_gen", "api", "img", ".gitignore", ".vercelignore", "README.md"}
    for f in os.listdir(OUT):
        if f in keep: continue
        pth = os.path.join(OUT, f)
        shutil.rmtree(pth) if os.path.isdir(pth) else os.remove(pth)
    for lang in LANGS:
        pre = PREFIX[lang].strip("/")
        j = lambda *a: os.path.join(pre, *a) if pre else os.path.join(*a)
        write(j("index.html"), home(lang))
        for p in PROJECTS:
            write(j(p["slug"], "index.html"), project(p, lang))
        write(j("how-to-buy", "index.html"), how_to_buy(lang))
        write(j("privacy", "index.html"), privacy(lang))
    write("404.html", notfound())
    if os.path.abspath(IMG) != os.path.abspath(os.path.join(OUT, "img")):
        shutil.copytree(IMG, f"{OUT}/img", ignore=shutil.ignore_patterns("_log.json"), dirs_exist_ok=True)
    shutil.copytree(os.path.join(HERE, "fonts"), f"{OUT}/fonts", dirs_exist_ok=True)
    shutil.copy(os.path.join(HERE, "styles.css"), f"{OUT}/styles.css")
    shutil.copy(os.path.join(HERE, "site.js"), f"{OUT}/site.js")
    os.makedirs(f"{OUT}/api", exist_ok=True)
    shutil.copy(os.path.join(HERE, "api_lead.js"), f"{OUT}/api/lead.js")
    for f in os.listdir(SRC):
        if os.path.isfile(f"{SRC}/{f}"): shutil.copy(f"{SRC}/{f}", f"{OUT}/{f}")
    for f in os.listdir(f"{SRC}/static"): shutil.copy(f"{SRC}/static/{f}", f"{OUT}/{f}")
    json.dump(VERCEL, open(f"{OUT}/vercel.json", "w"), indent=2)
    og_images(); llms(); sitemap()
    open(STAMP, "w").write(UPDATED)
    print("built", sum(len(fs) for _, fs in [(0, fs) for _, _, fs in os.walk(OUT) if "/.git" not in _]), "files; projects", len(PROJECTS), "inventory", UPDATED)


if __name__ == "__main__":
    main()
