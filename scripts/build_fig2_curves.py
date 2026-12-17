"""Build the Figure 2 series: cumulative shares of the destroyed residential
lots of the Eaton Fire area (unincorporated Altadena and adjoining parcels)
with a rebuild application, a dwelling permit, a completed main dwelling,
and a recorded transfer, by month after the fire.

Definitions (these reproduce the 3 November 2026 snapshot to within a few
tenths of a point when run with --cutoff 2026-11-03):
  destroyed residential lot  parcel in the Altadena parcel layer with CAL FIRE
                             DINS class "Destroyed (>50%)" and assessor use
                             type Residential (n = 5,850)
  application                earliest APPLY_DATE of any EPIC-LA case on the lot
                             other than a temporary-housing case
  permit                     earliest ISSUANCE_DATE of a building-permit case
                             (CREB or UNC-BLD prefix) for a dwelling: SFR, MFR
                             or ADU structure type
  complete                   earliest COMPLETE_DATE of a building-permit case
                             for a dwelling
  in construction            lots whose main-dwelling permit case carries the
                             county's REBUILD_PROGRESS flag "Rebuild In
                             Construction" as of the access date (a status, not
                             a dated event; reported for the cutoff month only)
  transfer                   RecordingDate on the 2026 roll between 7 January
                             and 31 December 2025 (any recorded transfer)
  sale                       the subset of transfers that reset the land base
                             year to 2025 or 2026, i.e. reassessed changes of
                             ownership

Usage: python build_fig2_curves.py [--cutoff YYYY-MM-DD]
Output: data/derived/fig2_curves_<cutoff>.csv and fig2_summary_<cutoff>.json
"""
import argparse
import json
import os

import pandas as pd

from common import DERIVED, RAW, ensure_dirs

FIRE = pd.Timestamp("2025-01-07")
DWELLING = {"SFR - Single Family Residence", "MFR - Multi Family Residence", "ADU - Accessory Dwelling Unit"}
MAIN = {"SFR - Single Family Residence", "MFR - Multi Family Residence"}


def destroyed_lots() -> pd.DataFrame:
    p = pd.read_csv(os.path.join(RAW, "parcels_altadena.csv"), dtype=str)
    d = p[(p.DAMAGE == "Destroyed (>50%)") & (p.USETYPE == "Residential")].copy()
    return d


def load_cases(ains) -> pd.DataFrame:
    e = pd.read_csv(os.path.join(RAW, "epicla_eaton_cases.csv"), dtype=str)
    e["MAIN_AIN"] = e.MAIN_AIN.fillna("").str.strip()
    e = e[e.MAIN_AIN.isin(ains)].copy()
    for c in ("APPLY_DATE", "ISSUANCE_DATE", "COMPLETE_DATE"):
        e[c] = pd.to_datetime(e[c], errors="coerce")
    e["is_temp"] = e.WORKCLASS_NAME.fillna("").str.contains("Temporary")
    e["is_permit_case"] = e.CASENUMBER.str.match(r"^(CREB|UNC-BLD)")
    e["is_dwelling"] = e.STRUCT_TYPE_DISP.isin(DWELLING)
    e["is_main"] = e.STRUCT_TYPE_DISP.isin(MAIN)
    return e


def cumulative(dates: pd.Series, months: pd.PeriodIndex, n: int) -> pd.Series:
    per = dates.dt.to_period("M").value_counts().reindex(months, fill_value=0).cumsum()
    return per / n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutoff", default=pd.Timestamp.today().strftime("%Y-%m-%d"),
                    help="count events dated on or before this day (default: today)")
    args = ap.parse_args()
    cutoff = pd.Timestamp(args.cutoff)
    ensure_dirs()

    lots = destroyed_lots()
    n = len(lots)
    months = pd.period_range(FIRE.to_period("M"), cutoff.to_period("M"), freq="M")
    e = load_cases(set(lots.AIN))
    e = e[~e.is_temp]

    def first(sub: pd.DataFrame, col: str) -> pd.Series:
        s = sub[sub[col].notna() & (sub[col] <= cutoff)]
        return s.groupby("MAIN_AIN")[col].min()

    app = first(e, "APPLY_DATE")
    permit = first(e[e.is_permit_case & e.is_dwelling], "ISSUANCE_DATE")
    complete = first(e[e.is_permit_case & e.is_dwelling], "COMPLETE_DATE")
    complete_main = first(e[e.is_permit_case & e.is_main], "COMPLETE_DATE")

    roll = pd.read_csv(os.path.join(RAW, "roll2026_altadena.csv"), dtype=str)
    m = lots[["AIN"]].merge(roll[["AIN", "RecordingDate", "Roll_LandBaseYear", "Roll_HomeOwnersExemp"]], on="AIN", how="left")
    rd = pd.to_datetime(m.RecordingDate, errors="coerce")
    window = (rd >= FIRE) & (rd <= pd.Timestamp("2025-12-31")) & (rd <= cutoff)
    reassessed = window & m.Roll_LandBaseYear.isin(["2025", "2026"])
    transfer = rd[window]
    sale = rd[reassessed]

    out = pd.DataFrame({
        "month": [str(p) for p in months],
        "application": cumulative(app, months, n).values,
        "permit": cumulative(permit, months, n).values,
        "complete": cumulative(complete, months, n).values,
        "complete_main": cumulative(complete_main, months, n).values,
        "transfer": cumulative(transfer, months, n).values,
        "sale": cumulative(sale, months, n).values,
    })
    # transfers are only defined through December 2025 (the 2026 roll's lien date)
    out.loc[pd.PeriodIndex(out.month, freq="M") > pd.Period("2025-12", "M"), ["transfer", "sale"]] = None

    in_cons = e[e.is_permit_case & e.is_main & (e.REBUILD_PROGRESS == "Rebuild In Construction")].MAIN_AIN.nunique()
    summary = {
        "cutoff": args.cutoff,
        "destroyed_residential_lots": int(n),
        "lots_with_application": int(len(app)),
        "lots_with_dwelling_permit": int(len(permit)),
        "lots_with_completed_dwelling": int(len(complete)),
        "lots_with_completed_main_dwelling": int(len(complete_main)),
        "lots_in_construction_main_dwelling_as_of_access": int(in_cons),
        "lots_transferred_7jan_31dec_2025": int(window.sum()),
        "lots_sold_reassessed_7jan_31dec_2025": int(reassessed.sum()),
        "buyers_without_exemption_2026_all_transfers": int((window & (pd.to_numeric(m.Roll_HomeOwnersExemp, errors="coerce").fillna(0) == 0)).sum()),
        "share_no_application": round(1 - len(app) / n, 4),
        "share_in_construction": round(in_cons / n, 4),
    }
    tag = args.cutoff
    lots[["AIN", "SITUSZIP", "COMMUNITY", "LCITY", "USECODE", "YEARBUILT1", "UNITS1", "SQFTMAIN1", "DAMAGE", "DINS_COUNT", "TOTAL_UNITS"]].to_csv(
        os.path.join(DERIVED, "destroyed_residential_lots.csv"), index=False)
    out.to_csv(os.path.join(DERIVED, f"fig2_curves_{tag}.csv"), index=False, float_format="%.5f")
    with open(os.path.join(DERIVED, f"fig2_summary_{tag}.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
