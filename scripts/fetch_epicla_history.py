"""Pull every EPIC-LA case on record for the parcels in the Altadena parcel
layer, fire-related or not (requires fetch_parcels.py to have run).

Source: County of Los Angeles, EPIC-LA_Case_History_view (layer 0), the
countywide case list of the Department of Regional Planning and Public
Works. Used to find second units permitted before the fire, which the
fire-tagged case layer does not carry.
Output: data/raw/epicla_history_altadena.csv, plus .meta.json.
"""
import csv
import os

from common import LACOUNTY, RAW, ensure_dirs, esri_date, query_in, sidecar, write_csv

URL = f"{LACOUNTY}/EPIC-LA_Case_History_view/FeatureServer/0"
FIELDS = ["CASENUMBER", "MODULENAME", "CASENAME", "WORKCLASS_NAME", "STATUS", "STAT_CLASS",
          "STRUCT_TYPE_DISP", "DISASTER_TYPE", "MAIN_AIN", "APPLY_DATE", "ISSUANCE_DATE",
          "COMPLETE_DATE", "ACCESSORY_DWELLING_UNIT", "NEW_DWELLING_UNITS", "JUNIOR_ADU",
          "USE_PROPOSED1", "USE_PROPOSED2", "REBUILD_PROGRESS", "DESCRIPTION"]


def main() -> None:
    ensure_dirs()
    with open(os.path.join(RAW, "parcels_altadena.csv"), newline="", encoding="utf-8") as f:
        ains = [r["AIN"] for r in csv.DictReader(f) if r["AIN"]]
    feats = query_in(URL, "MAIN_AIN", ains, out_fields=",".join(FIELDS), page=2000)
    rows = []
    for ft in feats:
        a = ft["attributes"]
        for k in ("APPLY_DATE", "ISSUANCE_DATE", "COMPLETE_DATE"):
            a[k] = esri_date(a.get(k))
        a["MAIN_AIN"] = (a.get("MAIN_AIN") or "").strip()
        rows.append(a)
    out = os.path.join(RAW, "epicla_history_altadena.csv")
    write_csv(out, rows, FIELDS)
    sidecar(out, source=URL, where=f"MAIN_AIN IN (the {len(ains)} AINs of parcels_altadena.csv)", n=len(rows))
    print(f"epicla history: {len(rows)} cases")


if __name__ == "__main__":
    main()
