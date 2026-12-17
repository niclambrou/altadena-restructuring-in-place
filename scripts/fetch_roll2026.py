"""Pull the 2026 assessor roll rows for every parcel in the Altadena parcel
layer (requires fetch_parcels.py to have run).

Source: County of Los Angeles, Assessor Parcel Data Roll 2026 (table, layer 0).
Lien date 1 January 2026, so RecordingDate is the last recorded transfer as
of the roll and Roll_LandBaseYear tells whether that transfer was reassessed
(a change in ownership resets the land base year to 2025 or 2026; a transfer
into a trust, between spouses or a correction does not).
Output: data/raw/roll2026_altadena.csv, plus .meta.json.
"""
import csv
import os

from common import LAYERS, RAW, ensure_dirs, esri_date, query_in, sidecar, write_csv

FIELDS = [
    "AIN", "RollYear", "UseType", "UseCode", "PropertyLocation", "SitusHouseNo", "SitusStreet",
    "SitusZIP5", "YearBuilt", "EffectiveYearBuilt", "SQFTmain", "Bedrooms", "Bathrooms", "Units",
    "totBuildingDataLines", "RecordingDate", "Roll_LandValue", "Roll_LandBaseYear", "Roll_ImpValue",
    "Roll_ImpBaseYear", "Roll_HomeOwnersExemp", "Roll_RealEstateExemp", "Roll_TotalValue",
    "netTaxableValue", "ParcelClassification",
]


def main() -> None:
    ensure_dirs()
    with open(os.path.join(RAW, "parcels_altadena.csv"), newline="", encoding="utf-8") as f:
        ains = [r["AIN"] for r in csv.DictReader(f) if r["AIN"]]
    url = LAYERS["roll2026"]
    feats = query_in(url, "AIN", ains, out_fields=",".join(FIELDS), page=1000)
    rows = []
    for ft in feats:
        a = ft["attributes"]
        a["RecordingDate"] = esri_date(a.get("RecordingDate"))
        rows.append(a)
    out = os.path.join(RAW, "roll2026_altadena.csv")
    write_csv(out, rows, FIELDS)
    sidecar(out, source=url, where=f"AIN IN (the {len(ains)} AINs of parcels_altadena.csv)", n=len(rows))
    print(f"roll 2026: {len(rows)} rows for {len(ains)} parcels")


if __name__ == "__main__":
    main()
