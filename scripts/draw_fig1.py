"""Draw Figure 1 (two Altadena blocks, three panels each) from the per-lot
table and the local-frame geometry.

Inputs (defaults are the 3 November 2026 snapshot):
  --table     per-lot table, e.g. data/snapshot_2026-11-03/block_tables.csv
  --geometry  data/derived/fig1_geometry.json (parcel and building outlines in
              local metres, orientation withheld)
  --captions  JSON with the caption lines under each panel group; when the
              file is absent, captions are generated from the table
Output: figures/Figure1_pair.pdf (and .svg, .png)

Panel a  parcels (solid edge: homeowner exemption claimed on the 2024 roll;
         dashed: not claimed); dwellings filled by year built; second units
         hatched; garages and outbuildings open
Panel b  CAL FIRE DINS damage class of every inspected structure
Panel c  lots filled by the county's rebuild stage at the table's as-of date;
         orange edge: sold in 2025 (reassessed change of ownership); dashed:
         pre-fire footprints; squares: permitted floor area at true scale for
         the main house (open) and ADU (hatched), centred on the pre-fire
         main footprint; number: permitted ÷ pre-fire floor area
"""
import argparse
import json
import math
import os
import statistics

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon, Rectangle  # noqa: E402

from common import DERIVED, FIG, ROOT, SNAPSHOT, ensure_dirs  # noqa: E402

plt.rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "hatch.linewidth": 0.4, "svg.fonttype": "none"})

W_PT, H_PT = 510.236, 430.866  # 180 x 152 mm
AGE = {"pre-1930": "#4a4a4a", "1930-49": "#8c8c8c", "1950-69": "#b9b9b9", "1970+": "#e4e4e4", "unknown": "#ffffff"}
AGE_LABEL = {"pre-1930": "built before 1930", "1930-49": "built 1930–49", "1950-69": "built 1950–69", "1970+": "built after 1970"}
DINS = {"Destroyed (>50%)": "#662506", "Major (26-50%)": "#cc4c02", "Minor (10-25%)": "#f58a3a", "Affected (1-9%)": "#fdc38d", "No Damage": "#ffffff"}
DINS_LABEL = {"No Damage": "no damage", "Affected (1-9%)": "affected (1–9%)", "Minor (10-25%)": "minor (10–25%)", "Major (26-50%)": "major (25–50%)", "Destroyed (>50%)": "destroyed (>50%)"}
STAGE_FILL = {"in construction": "#2e6b9e", "complete": "#1f4e79", "permit issued": "#7fa8cf",
              "plans approved": "#c9daea", "plans in review": "#c9daea", "zoning cleared": "#c9daea", "application received": "#c9daea",
              "no application": "#ffffff", "no main-dwelling case": "#c9daea", "standing, no case": "#ffffff"}
SOLD = "#cc4c02"
SQFT_TO_M2 = 0.09290304


def pt_axes(fig, x, y_top, w, h):
    """Axes placed by points from the top-left corner."""
    return fig.add_axes([x / W_PT, 1 - (y_top + h) / H_PT, w / W_PT, h / H_PT])


def poly(ax, ring, **kw):
    ax.add_patch(Polygon(ring, closed=True, **kw))


def centroid(ring):
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def setup(ax, lots, title_letter, title, fig, x0, y_top):
    ax.set_facecolor("#ececec")
    xs = [p[0] for d in lots.values() for p in d["parcel"]]
    ys = [p[1] for d in lots.values() for p in d["parcel"]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), (max(ys) - min(ys)) * 141.33 / 95.65) * 1.06
    ax.set_xlim(cx - span / 2, cx + span / 2)
    ax.set_ylim(cy - span / 2 * 95.65 / 141.33, cy + span / 2 * 95.65 / 141.33)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(x0 / W_PT, 1 - y_top / H_PT, title_letter, fontsize=7, fontweight="bold", va="baseline")
    fig.text((x0 + 6.1) / W_PT, 1 - y_top / H_PT, title, fontsize=7, va="baseline")
    above = [max(p[1] for p in d["parcel"]) for d in lots.values() if centroid(d["parcel"])[1] < 0]
    below = [min(p[1] for p in d["parcel"]) for d in lots.values() if centroid(d["parcel"])[1] > 0]
    gap = (max(above) + min(below)) / 2 if above and below else cy
    ax.text(cx, gap, "street", fontsize=5.5, color="#777777", ha="center", va="center")


def street_side(lots):
    """Lots above (+1) or below (-1) the street, by the sign of the centroid y."""
    return {lot: (1 if centroid(d["parcel"])[1] > 0 else -1) for lot, d in lots.items()}


def panel_a(ax, lots, rows):
    for lot, d in lots.items():
        r = rows[lot]
        poly(ax, d["parcel"], fc="#ffffff", ec="#1a1a1a", lw=0.5, ls="-" if r.hox24 == 1 else (0, (1.6, 1.0)), joinstyle="miter")
    for lot, d in lots.items():
        for b in d["buildings"]:
            if b["kind"] == "outbuilding":
                poly(ax, b["ring"], fc="#ffffff", ec="#8c8c8c", lw=0.35)
            elif b["kind"] == "second_unit":
                poly(ax, b["ring"], fc=AGE[b["year_class"]], ec="#1a1a1a", lw=0.35, hatch="////")
            else:
                poly(ax, b["ring"], fc=AGE[b["year_class"]], ec="#1a1a1a", lw=0.35)


def panel_b(ax, lots):
    for lot, d in lots.items():
        poly(ax, d["parcel"], fc="#f7f7f7", ec="#9e9e9e", lw=0.35)
    for lot, d in lots.items():
        for b in d["buildings"]:
            poly(ax, b["ring"], fc=DINS.get(b["damage"], "#ffffff"), ec="#444444", lw=0.35)


def panel_c(ax, lots, rows):
    side = street_side(lots)
    for lot, d in lots.items():
        r = rows[lot]
        poly(ax, d["parcel"], fc=STAGE_FILL.get(r.main_stage, "#c9daea"), ec="#1a1a1a", lw=0.5)
    for lot, d in lots.items():
        r = rows[lot]
        if r.standing:
            for b in d["buildings"]:
                if b["kind"] == "outbuilding":
                    poly(ax, b["ring"], fc="#ffffff", ec="#8c8c8c", lw=0.3)
                else:
                    poly(ax, b["ring"], fc="#6e6e6e", ec="#1a1a1a", lw=0.35)
            continue
        for b in d["buildings"]:
            poly(ax, b["ring"], fill=False, ec="#8c8c8c", lw=0.4, ls=(0, (1.2, 0.8)))
    for lot, d in lots.items():
        r = rows[lot]
        if r.sold_2025:
            poly(ax, d["parcel"], fill=False, ec=SOLD, lw=1.1)
    for lot, d in lots.items():
        r = rows[lot]
        if r.standing:
            continue
        dw = [b for b in d["buildings"] if b["kind"] in ("dwelling", "second_unit")] or d["buildings"]
        cx, cy = centroid(dw[0]["ring"]) if dw else centroid(d["parcel"])
        main = r.permitted_main_sf
        adu = r.permitted_adu_sf
        if main and not pd.isna(main):
            s = math.sqrt(main * SQFT_TO_M2)
            ax.add_patch(Rectangle((cx - s / 2, cy - s / 2), s, s, fc="#ffffff", ec="#1a1a1a", lw=0.5))
            total = main + (adu if adu and not pd.isna(adu) else 0)
            label = f"{total / r.prefire_main_sf:.1f}×" if r.prefire_main_sf and not pd.isna(r.prefire_main_sf) else ""
            ax.text(cx, cy, label, fontsize=5, ha="center", va="center")
            if adu and not pd.isna(adu):
                a = math.sqrt(adu * SQFT_TO_M2)
                oy = side[lot] * (s / 2 + a / 2 + 0.6)
                ax.add_patch(Rectangle((cx - a / 2, cy + oy - a / 2), a, a, fc="#ffffff", ec="#1a1a1a", lw=0.5, hatch="////"))
        elif r.main_stage not in ("no application", "standing, no case") and r.like_for_like:
            ax.text(cx, cy, "l-f-l", fontsize=5, ha="center", va="center")


def legend(fig, x, y_top, items, ncol_x=None):
    """items: list of (label, dict(fc, ec, lw, ls, hatch)) drawn as 8.8 x 5.28 pt swatches."""
    for i, (label, st) in enumerate(items):
        col = 0 if ncol_x is None or i < ncol_x[0] else 1
        row = i if col == 0 else i - ncol_x[0]
        xx = x if col == 0 else ncol_x[1]
        yy = y_top + row * 7.59
        if st.get("line"):
            fig.add_artist(plt.Line2D([xx / W_PT, (xx + 8.8) / W_PT], [1 - (yy + 2.3) / H_PT] * 2, color="#8c8c8c", lw=0.6, ls=(0, (1.2, 0.8))))
        else:
            fig.add_artist(Rectangle((xx / W_PT, 1 - (yy + 5.28) / H_PT), 8.8 / W_PT, 5.28 / H_PT, transform=fig.transFigure,
                                     fc=st.get("fc", "#ffffff"), ec=st.get("ec", "#1a1a1a"), lw=st.get("lw", 0.4), ls=st.get("ls", "-"), hatch=st.get("hatch")))
        fig.text((xx + 13.2) / W_PT, 1 - (yy + 4.5) / H_PT, label, fontsize=5.5, va="baseline")


def caption(fig, x, y_top, lines, sources, src_y):
    for i, ln in enumerate(lines):
        fig.text(x / W_PT, 1 - (y_top + i * 5.43) / H_PT, ln, fontsize=5, style="italic", color="#555555", va="baseline")
    fig.text(x / W_PT, 1 - src_y / H_PT, sources, fontsize=5, style="italic", color="#555555", va="baseline")


def auto_captions(block, rows, lots):
    t = pd.DataFrame([r._asdict() if hasattr(r, "_asdict") else r for r in rows.values()])
    n = len(t)
    destroyed = int((~t.standing).sum())
    years = [int(y) for y in t.yb1.dropna()]
    med = int(statistics.median(t.prefire_main_sf.dropna()))
    n_struct = sum(len(d["buildings"]) for d in lots.values())
    n_out = sum(1 for d in lots.values() for b in d["buildings"] if b["kind"] == "outbuilding")
    active = t[~t.main_stage.isin(["no application", "standing, no case"])]
    lfl = int(active.like_for_like.sum())
    adu = int(active.adu_planned.sum())
    sold = int(t.sold_2025.sum())
    noapp = int((t.main_stage == "no application").sum())
    a = [f"{n} lots; {destroyed} destroyed. Houses built {min(years)}–{max(years)}, median {med:,} sq ft.",
         f"Second units before the fire on {int(t.second_unit.sum())} lots."]
    b = [f"The unit is the structure: {n_struct} inspected, {n_out} of them outbuildings.", "Tenure and second units have no field."]
    c = ["Number: permitted ÷ pre-fire floor area.",
         f"{lfl} of {len(active)} rebuilds like-for-like; {adu} add an ADU. {sold} lots sold in 2025.",
         f"{noapp} of {n} lots have no application."]
    return {"a": a, "b": b, "c": c}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=os.path.join(SNAPSHOT, "block_tables.csv"))
    ap.add_argument("--geometry", default=os.path.join(DERIVED, "fig1_geometry.json"))
    ap.add_argument("--captions", default=os.path.join(SNAPSHOT, "fig1_captions.json"))
    ap.add_argument("--out", default=os.path.join(FIG, "Figure1_pair"))
    args = ap.parse_args()
    ensure_dirs()

    table = pd.read_csv(args.table)
    geo = json.load(open(args.geometry))["blocks"]
    caps = json.load(open(args.captions)) if os.path.exists(args.captions) else None
    as_of = pd.Timestamp(table.as_of.iloc[0])
    month = (as_of.year - 2025) * 12 + as_of.month - 1
    title_c = f"Month {month}, {as_of.strftime('%B %Y')}"

    fig = plt.figure(figsize=(W_PT / 72, H_PT / 72))
    blocks = sorted(geo)
    for bi, block in enumerate(blocks):
        lots = geo[block]
        rows = {r.lot_id: r for r in table[table.block == block].itertuples()}
        y0 = 16.37 + bi * 215.43
        x0s = [13.36, 184.45, 355.55]
        letters = ["abc", "def"][bi]
        titles = [f"Block {block}, before the fire", "Damage inspection, January 2025", title_c]
        for pi, (x0, letter, title) in enumerate(zip(x0s, letters, titles)):
            ax = pt_axes(fig, x0, y0, 141.33, 95.65)
            setup(ax, lots, letter, title, fig, x0, y0 - 3.5)
            if pi == 0:
                panel_a(ax, lots, rows)
            elif pi == 1:
                panel_b(ax, lots)
            else:
                panel_c(ax, lots, rows)
        ly = y0 + 102.1
        legend(fig, 2.55, ly, [
            ("built before 1930", dict(fc=AGE["pre-1930"])), ("owner-occupied (exemption)", dict(fc="#ffffff", lw=0.6)),
            ("built 1930–49", dict(fc=AGE["1930-49"])), ("no exemption claimed", dict(fc="#ffffff", lw=0.6, ls=(0, (1.6, 1.0)))),
            ("built 1950–69", dict(fc=AGE["1950-69"])), ("second dwelling unit", dict(fc=AGE["1930-49"], hatch="////")),
            ("built after 1970", dict(fc=AGE["1970+"])), ("garage or outbuilding", dict(fc="#ffffff", ec="#8c8c8c"))], ncol_x=(4, 90.64))
        legend(fig, 173.64, ly, [
            ("no damage", dict(fc="#ffffff", ec="#444444")), ("major (25–50%)", dict(fc=DINS["Major (26-50%)"], ec="#444444")),
            ("affected (1–9%)", dict(fc=DINS["Affected (1-9%)"], ec="#444444")),
            ("destroyed (>50%)", dict(fc=DINS["Destroyed (>50%)"], ec="#444444")), ("minor (10–25%)", dict(fc=DINS["Minor (10-25%)"], ec="#444444"))], ncol_x=(3, 231.47))
        legend(fig, 344.74, ly, [
            ("in construction", dict(fc=STAGE_FILL["in construction"])), ("permitted area, main house", dict(fc="#ffffff", lw=0.6)),
            ("permit issued", dict(fc=STAGE_FILL["permit issued"])), ("permitted area, ADU", dict(fc="#ffffff", lw=0.6, hatch="////")),
            ("plans or zoning in review", dict(fc="#c9daea")),
            ("pre-fire footprint", dict(line=True)), ("no application", dict(fc="#ffffff")),
            ("sold in 2025", dict(fc="#ffffff", ec=SOLD, lw=1.1)), ("standing house", dict(fc="#6e6e6e"))], ncol_x=(5, 430.39))
        cap = caps[block] if caps else auto_captions(block, rows, lots)
        cy = y0 + 156.8
        caption(fig, 2.55, cy, cap["a"], "Sources: Assessor roll 2024; LARIAC 2023 outlines; EPIC-LA permits.", cy + 26.8)
        caption(fig, 173.64, cy, cap["b"], "Source: CAL FIRE DINS, Eaton Fire, on LARIAC outlines (LA County).", cy + 26.8)
        caption(fig, 344.74, cy, cap["c"], cap.get("c_sources", "Sources: EPIC-LA cases; Assessor roll and records to 30 Oct 2026."), cy + 30.4)

    for ext in ("pdf", "svg", "png"):
        fig.savefig(f"{args.out}.{ext}", dpi=300)
    print("wrote", args.out + ".pdf")


if __name__ == "__main__":
    main()
