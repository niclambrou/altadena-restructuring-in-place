"""Shared helpers: ArcGIS REST paging, date handling, paths.

All sources are public ArcGIS feature services published by the County of
Los Angeles (eGIS, org RmCCgQtiZLDCtblq on services.arcgis.com) and by
CAL FIRE (org jUJYIo9tSA7EHvfZ on services1.arcgis.com). No credentials are
needed. Each pull writes a sidecar .json with the request, the record
count and the access timestamp.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
DERIVED = os.path.join(ROOT, "data", "derived")
SNAPSHOT = os.path.join(ROOT, "data", "snapshot_2026-11-03")
FIG = os.path.join(ROOT, "figures")

LACOUNTY = "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services"
CALFIRE = "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services"

LAYERS = {
    # Unincorporated Altadena and adjoining parcels in the Eaton Fire area,
    # with 2024 roll attributes, CAL FIRE DINS damage class and debris status.
    "parcels": f"{LACOUNTY}/Parcels_Altadena_DebrisRemoval/FeatureServer/10",
    # EPIC-LA cases tagged to the Eaton and Palisades fires (unincorporated).
    "epicla": f"{LACOUNTY}/EPICLA_Eaton_Palisades/FeatureServer/0",
    # Assessor roll 2026 (lien date 1 January 2026), countywide table.
    "roll2026": f"{LACOUNTY}/Assessor%20Parcel%20Data%20Roll%202026/FeatureServer/0",
    # LARIAC 2023 building outlines joined to DINS, Eaton and Palisades fires.
    "buildings": f"{LACOUNTY}/Buildings_2023_with_DINS/FeatureServer/4",
    # CAL FIRE Damage Inspection (DINS) points, Eaton Fire.
    "dins": f"{CALFIRE}/DINS_2025_Eaton_Public_View/FeatureServer/0",
}


def ensure_dirs() -> None:
    for d in (RAW, DERIVED, FIG):
        os.makedirs(d, exist_ok=True)


def _get(url: str, retries: int = 4, timeout: int = 180, data: dict | None = None) -> dict:
    """GET, or POST when `data` is given (long IN lists exceed the GET limit)."""
    last = None
    for attempt in range(retries):
        try:
            if data is None:
                req = urllib.request.Request(url)
            else:
                req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:  # network hiccups are routine on these services
            last = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"failed after {retries} attempts: {url[:200]} ({last})")


def layer_info(layer_url: str) -> dict:
    return _get(layer_url + "?f=json")


def count(layer_url: str, where: str = "1=1") -> int:
    p = {"f": "json", "where": where, "returnCountOnly": "true"}
    return _get(layer_url + "/query?" + urllib.parse.urlencode(p))["count"]


def query_all(layer_url: str, where: str = "1=1", out_fields: str = "*",
              geometry: bool = False, out_sr: int = 4326, page: int | None = None,
              extra: dict | None = None) -> list[dict]:
    """Return every feature matching `where`, paging with resultOffset."""
    info = layer_info(layer_url)
    page = page or min(int(info.get("maxRecordCount", 1000)), 2000)
    feats: list[dict] = []
    offset = 0
    while True:
        p = {
            "f": "json", "where": where, "outFields": out_fields,
            "returnGeometry": "true" if geometry else "false",
            "resultOffset": offset, "resultRecordCount": page,
            "orderByFields": info["objectIdField"] if "objectIdField" in info else "OBJECTID",
        }
        if geometry:
            p["outSR"] = out_sr
            p["geometryPrecision"] = 7
        if extra:
            p.update(extra)
        d = _get(layer_url + "/query", data=p)
        if "error" in d:
            raise RuntimeError(d["error"])
        batch = d.get("features", [])
        feats.extend(batch)
        if not d.get("exceededTransferLimit") and len(batch) < page:
            break
        if not batch:
            break
        offset += len(batch)
    return feats


def query_in(layer_url: str, field: str, values: list[str], out_fields: str = "*",
             chunk: int = 150, **kw) -> list[dict]:
    """Query `field IN (...)` in chunks (URL length limit)."""
    out: list[dict] = []
    vals = list(dict.fromkeys(values))
    for i in range(0, len(vals), chunk):
        part = ",".join("'" + v.replace("'", "''") + "'" for v in vals[i:i + chunk])
        out.extend(query_all(layer_url, where=f"{field} IN ({part})", out_fields=out_fields, **kw))
    return out


def esri_date(ms) -> str | None:
    """Esri epoch milliseconds (UTC) to ISO date, or None."""
    if ms in (None, "", 0):
        return None
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).date().isoformat()


def write_csv(path: str, rows: list[dict], fields: list[str] | None = None) -> None:
    if not rows:
        open(path, "w").close()
        return
    fields = fields or list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_geojson(path: str, features: list[dict], props_fn=None) -> None:
    """Esri JSON polygons/points (WGS84) to GeoJSON FeatureCollection."""
    out = []
    for f in features:
        g = f.get("geometry")
        geom = None
        if g is not None:
            if "rings" in g:
                geom = {"type": "Polygon", "coordinates": g["rings"]} if len(g["rings"]) == 1 \
                    else {"type": "MultiPolygon", "coordinates": [[r] for r in g["rings"]]}
            elif "x" in g:
                geom = {"type": "Point", "coordinates": [g["x"], g["y"]]}
        props = props_fn(f["attributes"]) if props_fn else f["attributes"]
        out.append({"type": "Feature", "geometry": geom, "properties": props})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": out}, fh)


def sidecar(path: str, **meta) -> None:
    meta = dict(meta)
    meta["accessed_utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(path + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
