"""Pull every EPIC-LA case tagged to the Eaton Fire (unincorporated county).

Source: County of Los Angeles, EPICLA_Eaton_Palisades (layer 0). The layer is
the live case list: one row per case with its current status, milestone
flags and the dates the county records for application, permit issuance and
completion. It is not an archive, so statuses are as of the access date.
Output: data/raw/epicla_eaton_cases.csv, plus .meta.json.
"""
import os

from common import LAYERS, RAW, ensure_dirs, esri_date, query_all, sidecar, write_csv

DATE_FIELDS = ["APPLY_DATE", "COMPLETE_DATE", "EXPIRE_DATE", "LAST_INSPECTION_DATE", "ISSUANCE_DATE"]
FIELDS = [
    "CASENUMBER", "MODULENAME", "CASENAME", "WORKCLASS_NAME", "STATUS", "STAT_CLASS",
    "STRUCT_TYPE_DISP", "DISASTER_TYPE", "MAIN_AIN", "MAIN_ADDRESS", "APPLY_DATE",
    "ISSUANCE_DATE", "COMPLETE_DATE", "EXPIRE_DATE", "LAST_INSPECTION_DATE",
    "PERMIT_VALUATION", "ACCESSORY_DWELLING_UNIT", "NEW_DWELLING_UNITS", "JUNIOR_ADU",
    "REBUILD_PROGRESS_NUM", "REBUILD_PROGRESS", "REBUILD_APP_RECEIVED", "ZONING_REV_CLEARED",
    "BUILD_PLAN_REV_PROC", "BUILD_PLAN_APPROVED", "BUILD_PERMIT_ISSUED", "REBUILD_IN_CONS",
    "CONS_COMPLETED", "STYLE_CATEGORY", "PROJECT_NAME", "DESCRIPTION", "CSSLink",
]


def main() -> None:
    ensure_dirs()
    url = LAYERS["epicla"]
    where = "DISASTER_TYPE LIKE 'Eaton%'"
    feats = query_all(url, where=where)
    rows = []
    for f in feats:
        a = f["attributes"]
        for k in DATE_FIELDS:
            a[k] = esri_date(a.get(k))
        a["MAIN_AIN"] = (a.get("MAIN_AIN") or "").strip()
        rows.append(a)
    out = os.path.join(RAW, "epicla_eaton_cases.csv")
    write_csv(out, rows, FIELDS)
    sidecar(out, source=url, where=where, n=len(rows))
    print(f"epicla: {len(rows)} cases")


if __name__ == "__main__":
    main()
