"""Inventory statistics per project page.

Source of truth: the Binghatti Deal Finder site publishes the newest inventory as JSON
(INVENTORY_URL, default https://binghatti.davidremizov.com/data/inventory.json) every time
a new Binghatti Excel is uploaded to the Deal Finder repository. A local JSON file can be given
with INVENTORY_FILE instead (used for tests).
"""
import json, os, re, urllib.request
from datetime import date
from projects import PROJECTS

HERE = os.path.dirname(os.path.abspath(__file__))
INVENTORY_URL = os.environ.get("INVENTORY_URL", "https://binghatti.davidremizov.com/data/inventory.json")
HO_FALLBACK = json.load(open(os.path.join(HERE, "data", "handover.json")))
HO_FALLBACK.setdefault("BINGHATTI ELITE", None)


def fetch():
    f = os.environ.get("INVENTORY_FILE")
    if f:
        return json.load(open(f))
    req = urllib.request.Request(INVENTORY_URL, headers={"User-Agent": "binghatti-invest-builder", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def match(name, key):
    return name == key or (key.endswith("*") and name.startswith(key[:-1]))


def ho_fallback(name):
    for k, v in HO_FALLBACK.items():
        if match(name, k): return v
    return None


def bucket(t):
    t = str(t).lower()
    if "retail" in t or "shop" in t: return "retail"
    if "office" in t: return "office"
    if "penthouse" in t and not re.search(r"\d", t): return "ph"
    if "studio" in t: return "st"
    m = re.match(r"(\d)", t)
    return m.group(1) if m else "other"


ORDER = ["st", "1", "2", "3", "4", "5", "6", "7", "ph"]


def qsort(q):
    if not q: return (9999, 9)
    if q == "Ready": return (0, 0)
    m = re.match(r"Q(\d) (\d{4})", q)
    return (int(m.group(2)), int(m.group(1))) if m else (9999, 9)


def load(raw=None):
    raw = raw or fetch()
    F = {k: i for i, k in enumerate(raw["fields"])}
    asof = date.fromisoformat(raw["updated"][:10])
    units = []
    for u in raw["units"]:
        price = u[F["price"]]
        if not price or price <= 0: continue
        proj, bld = u[F["project"]], u[F["building"]] or ""
        name = bld.split(" · ")[0] if " · " in bld else proj   # grouped master projects keep the phase name in "building"
        sqm = u[F["totalSqm"]] or 0
        units.append(dict(name=name, b=bucket(u[F["type"]]), type=str(u[F["type"]]), price=int(price),
                          sqm=float(sqm), ho=u[F["handover"]] or None))
    RES = lambda x: x["b"] not in ("retail", "office", "other")
    stats = {}
    for p in PROJECTS:
        sel = [x for x in units if any(match(x["name"], k) for k in p["inv"])]
        hos = {x["name"]: (x["ho"] or ho_fallback(x["name"])) for x in sel}
        if not hos:
            for k in p["inv"]: hos[k] = ho_fallback(k)
        qs = sorted({q for q in hos.values() if q}, key=qsort)
        res = [x for x in sel if RES(x)]
        com = [x for x in sel if x["b"] in ("retail", "office")]
        rows = []
        for b in ORDER:
            g = [x for x in res if x["b"] == b]
            if not g: continue
            sq = [x["sqm"] for x in g if x["sqm"] > 5]
            ppm = [x["price"] / x["sqm"] for x in g if x["sqm"] > 5]
            rows.append(dict(b=b, n=len(g), pmin=min(x["price"] for x in g), pmax=max(x["price"] for x in g),
                             smin=round(min(sq), 1) if sq else None, smax=round(max(sq), 1) if sq else None,
                             ppm=int(min(ppm)) if ppm else None, types=sorted({x["type"] for x in g})))
        crow = dict(n=len(com), pmin=min(x["price"] for x in com), kinds=sorted({x["b"] for x in com})) if com else None
        n_res = len(res)
        status = "selling"
        if n_res == 0: status = "commercial" if crow else "soldout"
        elif n_res <= 3: status = "last"
        if qs == ["Ready"] and status == "selling": status = "ready"
        stats[p["slug"]] = dict(handover=qs, ready=(qs == ["Ready"]), rows=rows, com=crow, n_res=n_res,
                                pmin=min(x["price"] for x in res) if res else None,
                                pmax=max(x["price"] for x in res) if res else None,
                                status=status, hsort=qsort(qs[-1] if qs else None))
    return asof, stats, sum(1 for x in units if RES(x)), len(units), raw["updated"]


if __name__ == "__main__":
    asof, st, nres, nall, upd = load()
    print(asof, upd, nres, nall)
    for k, v in st.items():
        print(f"{k:32} {v['status']:10} {v['handover']} res={v['n_res']} from={v['pmin']} rows={[r['b'] for r in v['rows']]}")
