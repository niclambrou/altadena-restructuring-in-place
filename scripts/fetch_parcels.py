"""Pull the Altadena parcel layer (2024 roll attributes, DINS damage class,
debris-removal status) with polygon geometry.

Source: County of Los Angeles, Parcels_Altadena_DebrisRemoval (layer 10).
Output: data/raw/parcels_altadena.geojson and .csv, plus .meta.json.
"""
import os

from common import LAYERS, RAW, ensure_dirs, query_all, sidecar, write_csv, write_geojson

KEEP = [
    "AIN", "APN", "SITUSHOUSENO", "SITUSFRACTION", "SITUSSTREET", "SITUSADDRESS",
    "SITUSCITY", "SITUSZIP", "USECODE", "USETYPE", "USEDESCRIPTION",
    "YEARBUILT1", "UNITS1", "SQFTMAIN1", "YEARBUILT2", "UNITS2", "SQFTMAIN2",
    "YEARBUILT3", "UNITS3", "SQFTMAIN3", "RECDATE", "RECDOCNO", "ROLL_YEAR",
    "ROLL_LANDVALUE", "ROLL_IMPVALUE", "ROLL_HOMEOWNERSEXEMP", "ROLL_LANDBASEYEAR",
    "ROLL_IMPBASEYEAR", "LASTSALEDATE", "LASTSALEAMOUNT", "CENTER_LAT", "CENTER_LON",
    "FIRE_NAME", "DAMAGE", "STRUCTURECATEGORY", "TOTAL_UNITS", "TOT_SQFT", "DINS_COUNT",
    "LCITY", "COMMUNITY", "STATUS_EPA", "STATUS_ROE_USACE", "STATUS_HSA_USACE",
    "DEBRIS_REMOVAL_EPICLA", "TEMPHOUSING_PERMIT_EPICLA", "REBUILD_PERMIT_EPICLA",
    "TT_ELIGIBLE", "Shape__Area",
]


def main() -> None:
    ensure_dirs()
    url = LAYERS["parcels"]
    feats = query_all(url, geometry=True)
    rows = [f["attributes"] for f in feats]
    write_csv(os.path.join(RAW, "parcels_altadena.csv"), rows, KEEP)
    write_geojson(os.path.join(RAW, "parcels_altadena.geojson"), feats,
                  props_fn=lambda a: {k: a.get(k) for k in KEEP})
    sidecar(os.path.join(RAW, "parcels_altadena.geojson"), source=url, where="1=1", n=len(feats))
    print(f"parcels: {len(feats)} features")


if __name__ == "__main__":
    main()
