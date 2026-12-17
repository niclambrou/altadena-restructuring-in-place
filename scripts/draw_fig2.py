"""Draw Figure 2 (permits and sales across the destroyed residential lots of
the Eaton Fire area, by month) from a curves CSV and a summary JSON.

Defaults are the 3 November 2026 snapshot (data/snapshot_2026-11-03). For a
fresh run: python build_fig2_curves.py --cutoff YYYY-MM-DD, then
python draw_fig2.py --curves data/derived/fig2_curves_YYYY-MM-DD.csv
                    --summary data/derived/fig2_summary_YYYY-MM-DD.json
Output: figures/Figure2_permits_sales.pdf (and .svg, .png), 322 x 176 pt.
"""
import argparse
import json
import os

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from common import FIG, SNAPSHOT, ensure_dirs  # noqa: E402

plt.rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "svg.fonttype": "none"})
W_PT, H_PT = 322.0, 175.748


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--curves", default=os.path.join(SNAPSHOT, "fig2_curves.csv"))
    ap.add_argument("--summary", default=os.path.join(SNAPSHOT, "fig2_summary.json"))
    ap.add_argument("--out", default=os.path.join(FIG, "Figure2_permits_sales"))
    args = ap.parse_args()
    ensure_dirs()

    c = pd.read_csv(args.curves)
    s = json.load(open(args.summary))
    n = s["destroyed_residential_lots"]
    months = pd.PeriodIndex(c.month, freq="M")
    x = [(p.year - 2025) * 12 + p.month - 1 for p in months]
    sale_col = "sale" if "sale" in c else "transfer"

    fig = plt.figure(figsize=(W_PT / 72, H_PT / 72))
    ax = fig.add_axes([28.06 / W_PT, 1 - 145.87 / H_PT, 231.0 / W_PT, 121.27 / H_PT])
    ax.plot(x, c.application * 100, color="#1f4e79", lw=1.1, solid_capstyle="round")
    ax.plot(x, c.permit * 100, color="#2e6b9e", lw=1.1)
    ax.plot(x, c.complete * 100, color="#8c8c8c", lw=1.1)
    sale = c[c[sale_col].notna()]
    ax.plot([(p.year - 2025) * 12 + p.month - 1 for p in pd.PeriodIndex(sale.month, freq="M")], sale[sale_col] * 100,
            color="#cc4c02", lw=1.1, ls=(0, (3, 1.5)))

    ax.set_xlim(x[0], x[-1])
    ax.set_ylim(0, 70)
    ax.set_yticks([0, 20, 40, 60])
    ax.set_yticklabels(["0", "20", "40", "60%"], fontsize=6)
    ticks = [i for i in x if i % 3 == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([("Jan " + str(2025 + i // 12)) if i % 12 == 0 else ["Apr", "Jul", "Oct"][(i % 12) // 3 - 1] for i in ticks], fontsize=6)
    ax.tick_params(length=2, width=0.5, pad=2)
    ax.grid(axis="y", color="#e5e5e5", lw=0.4)
    ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_linewidth(0.5)
    ax.set_ylabel("share of destroyed residential parcels", fontsize=6, labelpad=4)

    last = c.iloc[-1]
    ax.text(x[-1] - 0.65, last.application * 100, f"rebuild application {last.application * 100:.0f}%", fontsize=5.5, color="#1f4e79", va="center")
    ax.text(x[-1] - 0.65, last.permit * 100, f"permit issued {last.permit * 100:.0f}%", fontsize=5.5, color="#2e6b9e", va="center")
    ax.text(x[-1] - 0.65, last.complete * 100 + 1.5, f"main dwelling complete {last.complete * 100:.0f}%", fontsize=5.5, color="#6e6e6e", va="center")

    month = x[-1]
    ax.text(x[0] + 0.5, 66, f"At month {month}: {s['share_no_application'] * 100:.0f}% of destroyed lots have no application;\n"
            f"{s['share_in_construction'] * 100:.0f}% are in construction by the county’s flag.", fontsize=5.5, color="#1a1a1a", va="top", linespacing=1.5)
    sales = s["lots_sold_reassessed_7jan_31dec_2025"]
    other = s["lots_transferred_7jan_31dec_2025"] - sales
    ax.text(x[0] + 0.5, 55, f"- - sold in year one: {sales / n * 100:.0f}% of destroyed lots ({sales:,} of {n:,}).\n"
            f"Another {other} recorded a transfer that was not a sale (trusts, spouses, corrections).", fontsize=5.5, color="#cc4c02", va="top", linespacing=1.5)

    fig.text(23.44 / W_PT, 1 - 14.9 / H_PT, f"Unincorporated Altadena, {n:,} destroyed residential lots", fontsize=7, va="baseline")
    fig.text(24 / W_PT, 1 - 166.5 / H_PT, "Sources: EPIC-LA fire-recovery cases; Assessor roll 2026 (reassessed sales recorded 7 Jan–31 Dec 2025);",
             fontsize=5, style="italic", color="#555555", va="baseline")
    fig.text(24 / W_PT, 1 - 172.2 / H_PT, f"LA County parcels with DINS. Accessed {s['accessed_label']}.", fontsize=5, style="italic", color="#555555", va="baseline")
    for ext in ("pdf", "svg", "png"):
        fig.savefig(f"{args.out}.{ext}", dpi=300)
    print("wrote", args.out + ".pdf")


if __name__ == "__main__":
    main()
