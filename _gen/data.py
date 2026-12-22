"""Inventory statistics per project page (from Binghatti's daily inventory Excel)."""
import json, re
from datetime import datetime
import pandas as pd
from projects import PROJECTS

INV = "data/inventory.xlsx"
HO = json.load(open("data/handover.json"))
HO.setdefault("BINGHATTI ELITE", None)


def match(name, key):
    return name == key or (key.endswith("*") and name.startswith(key[:-1]))


def handover_of(inv_name):
    exact = [v for k, v in HO.items() if k == inv_name]
    if exact: return exact[0]
    star = [v for k, v in HO.items() if k.endswith("*") and inv_name.startswith(k[:-1])]
    return star[0] if star else None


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


def load():
    raw = pd.read_excel(INV, header=None)
    disc = next((str(v) for v in raw[0] if "isclaimer" in str(v)), "")
    m = re.search(r"as of ([A-Za-z]{3} \d{1,2}, \d{4})", disc)
    asof = datetime.strptime(m.group(1), "%b %d, %Y").date() if m else None
    x = pd.read_excel(INV)
    x["Price"] = pd.to_numeric(x["Price"], errors="coerce")
    x = x[x["Unit No"].notna() & x["Price"].notna() & (x["Price"] > 0)].copy()
    x["b"] = x["Bedrooms"].map(bucket)
    x["sqm"] = pd.to_numeric(x["Total Area (SQM)"], errors="coerce")
    stats = {}
    for p in PROJECTS:
        sel = x[x["Project"].map(lambda n: any(match(n, k) for k in p["inv"]))]
        names = sorted(set(sel["Project"])) or [k.rstrip("*") for k in p["inv"]]
        hos = {}
        for n in sel["Project"].unique():
            hos[n] = handover_of(n)
        if not hos:
            for k in p["inv"]:
                hos[k] = HO.get(k) or handover_of(k)
        qs = sorted({q for q in hos.values() if q}, key=qsort)
        res = sel[~sel["b"].isin(["retail", "office", "other"])]
        com = sel[sel["b"].isin(["retail", "office"])]
        rows = []
        for b in ORDER:
            g = res[res["b"] == b]
            if g.empty: continue
            sq = g["sqm"][g["sqm"] > 5]
            ppm = (g["Price"] / g["sqm"])[g["sqm"] > 5]
            rows.append(dict(b=b, n=int(len(g)), pmin=int(g["Price"].min()), pmax=int(g["Price"].max()),
                             smin=round(float(sq.min()), 1) if len(sq) else None,
                             smax=round(float(sq.max()), 1) if len(sq) else None,
                             ppm=int(ppm.min()) if len(ppm) else None,
                             types=sorted(set(map(str, g["Bedrooms"])))))
        crow = None
        if len(com):
            crow = dict(n=int(len(com)), pmin=int(com["Price"].min()),
                        kinds=sorted(set(com["b"])))
        n_res = int(len(res))
        status = "selling"
        if n_res == 0: status = "commercial" if crow else "soldout"
        elif n_res <= 3: status = "last"
        if qs and qs[0] == "Ready" and len(qs) == 1 and status in ("selling", "last"):
            status = "ready" if status == "selling" else "last"
        stats[p["slug"]] = dict(
            names=names, handover=qs, ready=(qs == ["Ready"]), rows=rows, com=crow, n_res=n_res,
            pmin=int(res["Price"].min()) if n_res else None,
            pmax=int(res["Price"].max()) if n_res else None,
            status=status, hsort=qsort(qs[-1] if qs else None),
        )
    return asof, stats, int(len(x[~x["b"].isin(["retail", "office", "other"])])), int(len(x))


if __name__ == "__main__":
    asof, st, nres, nall = load()
    print(asof, nres, nall)
    for k, v in st.items():
        print(f"{k:32} {v['status']:10} {v['handover']} res={v['n_res']} from={v['pmin']} rows={[r['b'] for r in v['rows']]} com={v['com'] and v['com']['n']}")
