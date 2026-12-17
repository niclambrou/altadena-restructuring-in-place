"""Build the per-lot tables and the local-frame geometry behind Figure 1 for
the two Altadena blocks, from the raw pulls.

The two blocks are identified by a private file, data/private/blocks.csv
(columns block, lot_id, AIN), which is not deposited: the figure withholds
street names, house numbers, orientation and parcel identifiers for
residents' privacy, and so does this repository. Without that file the
script cannot run, but every rule it applies is stated here and in the
README, and the public tables it produced are in data/snapshot_2026-11-03
(as of 3 November 2026) and data/derived (as of the access date).

Per-lot fields
  yb1, sf1, units24, hox24, base_year_24  2024 roll (parcel layer): year built
                                          and floor area of the main building
                                          line, units, homeowner exemption
                                          claimed (1/0), land base year
  yb2, sf2                                second building line, if any
  units26, hox26, base_year_26, rec26     2026 roll
  transferred_2025, sold_2025             any recording 7 Jan-31 Dec 2025;
                                          the subset that reset the land base
                                          year (a reassessed change of
                                          ownership)
  damage, dins_count, standing            CAL FIRE DINS class of the parcel,
                                          number of inspected structures,
                                          standing = not destroyed
  n_cases, first_app                      EPIC-LA cases other than temporary
                                          housing, withdrawn or void; earliest
                                          application date
  main_stage, adu_stage                   county REBUILD_PROGRESS of the most
                                          advanced main-dwelling case and ADU
                                          case, in short form
  like_for_like                           a main-dwelling case whose text says
                                          like-for-like (not "non-like-for-like")
  permitted_main_sf, permitted_adu_sf     floor areas parsed from the case text
  prefire_main_sf                         sum of the 2024 roll's building lines
  prefire_adu_permit, second_unit         an ADU permitted before the fire;
                                          any second unit on the lot before it
  ratio                                   (permitted main + ADU) / prefire

Usage: python build_block_tables.py [--cutoff YYYY-MM-DD]
Outputs: data/derived/block_tables_<cutoff>.csv (public fields),
         data/derived/fig1_geometry.json (local frame, metres),
         data/private/block_tables_<cutoff>_private.csv (with identifiers)
"""
import argparse
import json
import math
import os
import re

import pandas as pd
from pyproj import Transformer
from shapely.geometry import shape

from common import DERIVED, RAW, ROOT, ensure_dirs

PRIVATE = os.path.join(ROOT, "data", "private")
FIRE = pd.Timestamp("2025-01-07")
STAGE = {
    "Rebuild Applications Received": "application received",
    "Zoning Reviews Cleared": "zoning cleared",
    "Full Building Plans Received": "plans in review",
    "Building Plans Approved": "plans approved",
    "Building Permits Issued": "permit issued",
    "Rebuild In Construction": "in construction",
    "Construction Completed": "complete",
}
STAGE_RANK = {k: i for i, k in enumerate(STAGE)}
MAIN_WORDS = r"(SFR|SFD|SINGLE[- ]FAMILY|RESIDENCE|DWELLING|MAIN HOUSE|PRIMARY HOUSE|HOME)"
NUM = r"(\d{1,2},\d{3}|\d{3,4}(?:\.\d)?)"
NOT_HOUSE = r"(GARAGE|CARPORT|PORCH|PATIO|DECK|TRELLIS|BALCON|STORAGE|SHED|POOL|CELLAR|BASEMENT|ATTIC|LANDING|ENTRY|COVERED)"


def num(s: str) -> float:
    return float(s.replace(",", ""))


def parse_sizes(desc: str) -> tuple[float | None, float | None]:
    """Main-house and ADU floor areas stated in a case description.

    Rule: the first area attached to a main-dwelling term that is not an
    outbuilding term, skipping areas that describe the house that burned;
    ADU area from the first area attached to an ADU term.
    """
    d = " ".join((desc or "").upper().split())
    main = adu = None
    # ADU: "500 SF ATTACHED SECOND STORY ADU", "1,099 SF ADU", "ADU 800 SF", "ADU OF 752 SF"
    m = re.search(NUM + r"\s*(?:SQ\.?\s*FT\.?|SF|S\.F\.|SQFT)\s*(?:[A-Z\-]+\s+){0,4}?(?:ADU|ACCESSORY DWELLING)", d)
    if not m:
        m = re.search(r"(?:ADU|ACCESSORY DWELLING UNIT)[^.;]{0,40}?" + NUM + r"\s*(?:SQ\.?\s*FT\.?|SF|S\.F\.|SQFT)", d)
    if m:
        adu = num(m.group(1))
    # main house: "1,704 SF SFR", "1704 SF SINGLE FAMILY RESIDENCE", "SFR OF 1,627 SF", "1,135 SF SFR"
    cands = []
    for m in re.finditer(NUM + r"\s*(?:SQ\.?\s*FT\.?|SF|S\.F\.|SQFT)\.?\s*(?:[A-Z0-9\-]+\s+){0,3}?" + MAIN_WORDS, d):
        between = d[m.start():m.end()]
        if re.search(NOT_HOUSE, between) or re.search(r"\bADU\b", between):
            continue
        before = d[max(0, m.start() - 60):m.start()]
        if re.search(r"(FORMER|PREVIOUS|PRIOR|ORIGINAL|EXISTING|OLD|LOST|DESTROYED|BURNED|REPLAC)", before[-40:]):
            continue
        cands.append(num(m.group(1)))
    for m in re.finditer(MAIN_WORDS + r"\s+(?:OF\s+)?" + NUM + r"\s*(?:SQ\.?\s*FT\.?|SF|S\.F\.|SQFT)", d):
        cands.append(num(m.group(2)))
    # "1,736 SFR" with no unit word
    for m in re.finditer(NUM + r"\s+(?:SFR|SFD)\b", d):
        cands.append(num(m.group(1)))
    cands = [c for c in cands if 400 <= c <= 9000 and c != adu]
    if cands:
        main = cands[0]
    return main, adu


def is_main_case(desc: str) -> bool:
    d = (desc or "").upper()
    if re.search(r"NEW DETACHED[^.;]{0,30}ADU|^\s*(\d\.\s*)?EATON FIRE REBUILD - NEW DETACHED", d) and not re.search(MAIN_WORDS, d.split("ADU")[0]):
        return False
    return bool(re.search(MAIN_WORDS, d))


def is_adu_case(desc: str, flag) -> bool:
    d = (desc or "").upper()
    return bool(re.search(r"\bADU\b|ACCESSORY DWELLING", d)) or str(flag) == "1"


def like_for_like(desc: str) -> bool:
    d = (desc or "").upper()
    hits = [m for m in re.finditer(r"LIKE[\s\-]*FOR[\s\-]*LIKE|\bL4L\b", d)
            if not re.search(r"NON[\s\-]*$", d[max(0, m.start() - 6):m.start()])]
    return bool(hits)


def year_class(y) -> str:
    try:
        y = int(y)
    except (TypeError, ValueError):
        return "unknown"
    return "pre-1930" if y < 1930 else "1930-49" if y < 1950 else "1950-69" if y < 1970 else "1970+"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", default=pd.Timestamp.today().strftime("%Y-%m-%d"))
    args = ap.parse_args()
    cutoff = pd.Timestamp(args.cutoff)
    ensure_dirs()
    blocks = pd.read_csv(os.path.join(PRIVATE, "blocks.csv"), dtype=str)

    parcels = pd.read_csv(os.path.join(RAW, "parcels_altadena.csv"), dtype=str).set_index("AIN")
    roll = pd.read_csv(os.path.join(RAW, "roll2026_altadena.csv"), dtype=str).set_index("AIN")
    cases = pd.read_csv(os.path.join(RAW, "epicla_eaton_cases.csv"), dtype=str)
    cases["MAIN_AIN"] = cases.MAIN_AIN.fillna("").str.strip()
    for c in ("APPLY_DATE", "ISSUANCE_DATE", "COMPLETE_DATE"):
        cases[c] = pd.to_datetime(cases[c], errors="coerce")
    # every case on record for these parcels, fire-related or not (pre-fire second units)
    hist = pd.read_csv(os.path.join(RAW, "epicla_history_altadena.csv"), dtype=str).drop_duplicates("CASENUMBER")
    hist["MAIN_AIN"] = hist.MAIN_AIN.fillna("").str.strip()
    hist["APPLY_DATE"] = pd.to_datetime(hist.APPLY_DATE, errors="coerce")
    hist["adu_text"] = (hist.DESCRIPTION.fillna("") + " " + hist.USE_PROPOSED1.fillna("") + " " + hist.USE_PROPOSED2.fillna("")).str.contains(r"\bADU\b|ACCESSORY DWELLING", case=False, regex=True) | (hist.ACCESSORY_DWELLING_UNIT == "1")

    with open(os.path.join(RAW, "parcels_altadena.geojson"), encoding="utf-8") as f:
        pgeo = {ft["properties"]["AIN"]: shape(ft["geometry"]) for ft in json.load(f)["features"] if ft["geometry"]}
    with open(os.path.join(RAW, "buildings_2023_dins_altadena.geojson"), encoding="utf-8") as f:
        bgeo = [(shape(ft["geometry"]), ft["properties"]) for ft in json.load(f)["features"] if ft["geometry"]]
    to_m = Transformer.from_crs("EPSG:4326", "EPSG:26911", always_xy=True)

    rows, private_rows, geometry = [], [], {}
    for block, grp in blocks.groupby("block"):
        for _, b in grp.iterrows():
            ain, lot = b.AIN, b.lot_id
            p = parcels.loc[ain]
            r = roll.loc[ain] if ain in roll.index else None
            lines = [(p.get(f"YEARBUILT{i}"), p.get(f"SQFTMAIN{i}"), p.get(f"UNITS{i}")) for i in (1, 2, 3)]
            lines = [(y, float(s), int(float(u or 0))) for y, s, u in lines if s not in (None, "", "0") and not pd.isna(s)]
            sf1 = lines[0][1] if lines else None
            yb1 = lines[0][0] if lines else None
            yb2, sf2 = (lines[1][0], lines[1][1]) if len(lines) > 1 else (None, None)
            prefire = sum(s for _, s, _ in lines) if lines else None
            units24 = int(float(p.TOTAL_UNITS or 0)) or sum(u for _, _, u in lines) or 1
            hox24 = 1 if float(p.ROLL_HOMEOWNERSEXEMP or 0) > 0 else 0
            rec26 = pd.to_datetime(r.RecordingDate, errors="coerce") if r is not None else pd.NaT
            in_window = pd.notna(rec26) and FIRE <= rec26 <= pd.Timestamp("2025-12-31")
            sold = in_window and str(r.Roll_LandBaseYear) in ("2025", "2026")
            damage = p.DAMAGE
            standing = damage != "Destroyed (>50%)"

            cs = cases[(cases.MAIN_AIN == ain) & (cases.APPLY_DATE <= cutoff)
                       & ~cases.WORKCLASS_NAME.fillna("").str.contains("Temporary")
                       & ~cases.STATUS.isin(["Withdrawn", "Void"])].copy()
            cs["main"] = [is_main_case(d) for d in cs.DESCRIPTION]
            cs["adu"] = [is_adu_case(d, f) for d, f in zip(cs.DESCRIPTION, cs.ACCESSORY_DWELLING_UNIT)]
            cs["rank"] = [STAGE_RANK.get(x, -1) for x in cs.REBUILD_PROGRESS]
            # a second unit permitted before the fire: a building permit for an ADU that was issued or finaled
            prefire_cases = hist[(hist.MAIN_AIN == ain) & (hist.APPLY_DATE < FIRE)
                                 & hist.STATUS.isin(["Issued", "Finaled", "Completed", "Approved Pending Clearances"])
                                 & hist.CASENUMBER.str.match(r"^(UNC-BLD|RRP)")]
            prefire_adu = bool(prefire_cases.adu_text.any())

            def stage_of(sub):
                if sub.empty:
                    return "no application"
                top = sub.sort_values("rank").iloc[-1]
                return STAGE.get(top.REBUILD_PROGRESS, "application received")

            main_cases = cs[cs["main"].astype(bool)]
            adu_cases = cs[cs["adu"].astype(bool)]
            lfl = any(like_for_like(d) for d in cs.DESCRIPTION)
            main_sf = adu_sf = None
            for _, c in cs.sort_values("rank", ascending=False).iterrows():
                m, a = parse_sizes(c.DESCRIPTION)
                if main_sf is None and m and c.main:
                    main_sf = m
                if adu_sf is None and a:
                    adu_sf = a
            permitted = (main_sf or 0) + (adu_sf or 0) if main_sf else None
            ratio = round(permitted / prefire, 3) if permitted and prefire else None
            row = {
                "block": block, "lot_id": lot, "yb1": yb1, "sf1": sf1, "yb2": yb2, "sf2": sf2,
                "units24": units24, "units26": int(float(r.Units)) if r is not None and r.Units else None,
                "hox24": hox24, "hox26": (1 if r is not None and float(r.Roll_HomeOwnersExemp or 0) > 0 else 0),
                "base_year_24": p.ROLL_LANDBASEYEAR, "base_year_26": r.Roll_LandBaseYear if r is not None else None,
                "rec26": rec26.date().isoformat() if pd.notna(rec26) else None,
                "transferred_2025": bool(in_window), "sold_2025": bool(sold),
                "damage": damage, "dins_count": int(float(p.DINS_COUNT or 0)), "standing": standing,
                "n_cases": int(len(cs)), "first_app": cs.APPLY_DATE.min().date().isoformat() if len(cs) else None,
                "main_stage": "standing, no case" if standing and cs.empty else stage_of(main_cases) if not main_cases.empty else ("no application" if cs.empty else "no main-dwelling case"),
                "adu_planned": bool(len(adu_cases)), "adu_stage": stage_of(adu_cases) if len(adu_cases) else None,
                "like_for_like": lfl,
                "permitted_main_sf": main_sf, "permitted_adu_sf": adu_sf, "prefire_main_sf": prefire,
                "prefire_adu_permit": prefire_adu,
                "second_unit": bool(units24 > 1 or len(lines) > 1 or prefire_adu or (p.STRUCTURECATEGORY or "").startswith("Multiple")),
                "ratio": ratio, "as_of": args.cutoff,
            }
            rows.append(row)
            private_rows.append({**row, "AIN": ain, "house_no": b.no, "address": p.SITUSADDRESS,
                                 "case_numbers": "; ".join(cs.CASENUMBER), "descriptions": " || ".join(cs.DESCRIPTION.fillna(""))})

            # geometry: parcel ring and the outlines whose representative point falls inside
            poly = pgeo[ain]
            blds = []
            for g, props in bgeo:
                if poly.contains(g.representative_point()):
                    blds.append((g, props))
            blds.sort(key=lambda t: -t[0].area)
            out_b = []
            for i, (g, props) in enumerate(blds):
                st = (props.get("STRUCTURET") or "")
                m2 = g.area * (111320 * math.cos(math.radians(poly.centroid.y))) * 111320
                kind = "dwelling" if ("Residence" in st or (not st and i == 0 and m2 > 50)) else "outbuilding"
                out_b.append({"ring": None, "geom": g, "kind": kind, "damage": props.get("DAMAGE"), "area_m2": round(m2, 1)})
            # second unit: smaller dwelling on two-dwelling lots; largest outbuilding where an ADU was permitted
            dw = [x for x in out_b if x["kind"] == "dwelling"]
            multi = units24 > 1 or len(lines) > 1 or (p.STRUCTURECATEGORY or "").startswith("Multiple")
            if len(dw) > 1 and multi:
                for x in dw[1:]:          # the smaller dwelling on a two-dwelling lot
                    x["kind"] = "second_unit"
            elif len(dw) == 1 and multi:
                dw[0]["kind"] = "second_unit"  # one footprint holding more than one unit (a duplex)
            elif prefire_adu:
                ob = [x for x in out_b if x["kind"] == "outbuilding"]
                if ob:
                    ob[0]["kind"] = "second_unit"
            for j, x in enumerate(out_b):
                x["year_class"] = year_class(yb1 if j == 0 else (yb2 or yb1))
            geometry.setdefault(block, {})[lot] = {"parcel": poly, "buildings": out_b, "attrs": row}

    # local frame per block: metres, origin at block centroid, street horizontal
    out_geo = {}
    for block, lots in geometry.items():
        pts = []
        for lot, g in lots.items():
            c = g["parcel"].centroid
            pts.append(to_m.transform(c.x, c.y))
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        # dominant edge direction of the parcel boundaries (mod 90 degrees), length-weighted:
        # side lot lines run perpendicular to the street, so the street comes out horizontal
        sx = sy = 0.0
        for g in lots.values():
            ring = [to_m.transform(lon, lat) for lon, lat in g["parcel"].exterior.coords]
            for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                L = math.hypot(x2 - x1, y2 - y1)
                a = math.atan2(y2 - y1, x2 - x1)
                sx += L * math.cos(4 * a)
                sy += L * math.sin(4 * a)
        theta = math.atan2(sy, sx) / 4.0  # one of the two dominant directions
        # choose the rotation that makes the longer side of the block's extent horizontal
        best = None
        for cand in (theta, theta + math.pi / 2):
            c, s_ = math.cos(-cand), math.sin(-cand)
            rx = [(x - cx) * c - (y - cy) * s_ for x, y in pts]
            ry = [(x - cx) * s_ + (y - cy) * c for x, y in pts]
            spread = (max(rx) - min(rx)) - (max(ry) - min(ry))
            if best is None or spread > best[0]:
                best = (spread, cand)
        theta = best[1]
        ct, st = math.cos(-theta), math.sin(-theta)

        def local(ring):
            out = []
            for lon, lat in ring:
                x, y = to_m.transform(lon, lat)
                x, y = x - cx, y - cy
                out.append([round(x * ct - y * st, 2), round(x * st + y * ct, 2)])
            return out

        out_geo[block] = {}
        for lot, g in lots.items():
            pr = local(list(g["parcel"].exterior.coords))
            bl = []
            for x in g["buildings"]:
                geom = x["geom"]
                rings = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
                for gg in rings:
                    bl.append({"ring": local(list(gg.exterior.coords)), "kind": x["kind"], "damage": x["damage"],
                               "area_m2": x["area_m2"], "year_class": x["year_class"]})
            out_geo[block][lot] = {"parcel": pr, "buildings": bl}

    pd.DataFrame(rows).to_csv(os.path.join(DERIVED, f"block_tables_{args.cutoff}.csv"), index=False)
    pd.DataFrame(private_rows).to_csv(os.path.join(PRIVATE, f"block_tables_{args.cutoff}_private.csv"), index=False)
    with open(os.path.join(DERIVED, "fig1_geometry.json"), "w") as f:
        json.dump({"crs": "local metres; origin at block centroid; rotated so the street runs horizontally; orientation withheld",
                   "blocks": out_geo}, f)
    print(pd.DataFrame(rows)[["block", "lot_id", "yb1", "prefire_main_sf", "hox24", "damage", "main_stage", "adu_stage", "like_for_like", "permitted_main_sf", "permitted_adu_sf", "ratio", "sold_2025"]].to_string())


if __name__ == "__main__":
    main()
