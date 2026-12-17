"""Pull the 2023 building outlines (LARIAC) joined to CAL FIRE DINS for the
extent of the Altadena parcel layer, and the CAL FIRE DINS points for the
Eaton Fire.

Sources: County of Los Angeles, Buildings_2023_with_DINS (layer 4);
CAL FIRE, DINS_2025_Eaton_Public_View (layer 0).
Outputs: data/raw/buildings_2023_dins_altadena.geojson,
         data/raw/dins_eaton_points.csv, plus .meta.json files.
"""
import json
import os

from common import LAYERS, RAW, ensure_dirs, esri_date, query_all, sidecar, write_csv, write_geojson


def parcel_envelope() -> dict:
    with open(os.path.join(RAW, "parcels_altadena.geojson"), encoding="utf-8") as f:
        gj = json.load(f)
    xs, ys = [], []
    for ft in gj["features"]:
        g = ft["geometry"]
        if not g:
            continue
        polys = g["coordinates"] if g["type"] == "Polygon" else [p for mp in g["coordinates"] for p in mp]
        for ring in polys:
            for x, y in ring:
                xs.append(x)
                ys.append(y)
    return {"xmin": min(xs), "ymin": min(ys), "xmax": max(xs), "ymax": max(ys),
            "spatialReference": {"wkid": 4326}}


def main() -> None:
    ensure_dirs()
    env = parcel_envelope()
    extra = {"geometry": json.dumps(env), "geometryType": "esriGeometryEnvelope",
             "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
    url = LAYERS["buildings"]
    feats = query_all(url, geometry=True, extra=extra)
    out = os.path.join(RAW, "buildings_2023_dins_altadena.geojson")
    write_geojson(out, feats)
    sidecar(out, source=url, where="envelope of parcels_altadena.geojson", n=len(feats))
    print(f"buildings: {len(feats)} outlines")

    url = LAYERS["dins"]
    feats = query_all(url, geometry=True)
    rows = []
    for ft in feats:
        a = dict(ft["attributes"])
        for k in list(a):
            if k.upper().endswith("DATE") and isinstance(a[k], (int, float)):
                a[k] = esri_date(a[k])
        g = ft.get("geometry") or {}
        a["lon"], a["lat"] = g.get("x"), g.get("y")
        rows.append(a)
    out = os.path.join(RAW, "dins_eaton_points.csv")
    write_csv(out, rows)
    sidecar(out, source=url, where="1=1", n=len(rows))
    print(f"dins: {len(rows)} inspections")


if __name__ == "__main__":
    main()
