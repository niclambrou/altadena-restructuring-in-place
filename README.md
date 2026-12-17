# Restructuring in place after disaster: data and code for Figures 1 and 2

Nicole Lambrou, Department of Urban and Regional Planning, California State Polytechnic University, Pomona.

This repository holds the data extracts, the code and the figure files behind the two display items of the Perspective "Restructuring in place after disaster" (Nature Cities, submitted). Both figures are tabulations of public records published by the County of Los Angeles and by CAL FIRE as open feature services. The repository contains:

- the raw pulls from those services, each with a sidecar file giving the source URL, the query and the access time;
- the scripts that pull the records, derive the tables and draw the figures;
- the tables as of 3 November 2026, the date the manuscript's figures were made, and as of the access date of the raw pulls;
- the figure files.

## What the figures show

**Figure 1** draws two street segments ("blocks") in unincorporated Altadena before the Eaton Fire of January 2025, as inspected by CAL FIRE in January 2025, and as they stood in the county's permit and assessor records at month 22 (3 November 2026). Block A recorded no sale after the fire and is rebuilding larger and denser; Block B recorded more 2025 sales than any block of destroyed residential lots in the perimeter.

**Figure 2** plots, for the 5,850 destroyed residential lots of the Eaton Fire area in the county's Altadena parcel layer, the cumulative share with a rebuild application, with a building permit for a dwelling, with a completed main dwelling, and sold in 2025, by month after the fire.

## Sources

| Record | Publisher and service | Layer | Used for |
|---|---|---|---|
| Parcels of the Altadena fire area with 2024 roll attributes, CAL FIRE DINS damage class and debris-removal status | County of Los Angeles, `Parcels_Altadena_DebrisRemoval` | 10 | lot universe, 2024 roll, parcel geometry |
| EPIC-LA cases tagged to the Eaton Fire | County of Los Angeles, `EPICLA_Eaton_Palisades` | 0 | applications, permits, completions, rebuild progress, case text |
| EPIC-LA case history, countywide | County of Los Angeles, `EPIC-LA_Case_History_view` | 0 | cases on record before the fire (second units) |
| Assessor roll 2026 | County of Los Angeles, `Assessor Parcel Data Roll 2026` | 0 | 2026 units, exemption, last recording, base year |
| LARIAC 2023 building outlines joined to DINS | County of Los Angeles, `Buildings_2023_with_DINS` | 4 | footprints and damage class, Figure 1 |
| Damage Inspection (DINS), Eaton Fire | CAL FIRE, `DINS_2025_Eaton_Public_View` | 0 | reference copy of the inspection points |

All six are hosted on ArcGIS Online (`services.arcgis.com/RmCCgQtiZLDCtblq` for the county, `services1.arcgis.com/jUJYIo9tSA7EHvfZ` for CAL FIRE); the full URLs are in `scripts/common.py` and in each `*.meta.json`. The services are live views: the county updates case statuses continuously and corrects the roll, so a fresh pull differs from the November snapshot in the ways described below.

## Definitions

- **Destroyed residential lot**: a parcel in the Altadena parcel layer with DINS class "Destroyed (>50%)" and assessor use type "Residential". There are 5,850 (5,797 unincorporated, 53 in Pasadena).
- **Rebuild application**: the earliest application date of any EPIC-LA case on the lot other than a temporary-housing case.
- **Permit issued**: the earliest issuance date of a building-permit case (case numbers beginning CREB or UNC-BLD) whose structure type is SFR, MFR or ADU. The county's structure-type field is not reliable in separating main houses from accessory units, so the permit series counts any dwelling.
- **Main dwelling complete**: the earliest completion date of such a case.
- **In construction** and **no application** at a date: lots whose main-dwelling case carries the county's REBUILD_PROGRESS flag "Rebuild In Construction", and lots with no non-temporary case, as of the access date. These are statuses, not dated events; they cannot be rewound.
- **Sold in 2025**: a recording on the 2026 roll between 7 January and 31 December 2025 that reset the land base year to 2025 or 2026 (a reassessed change of ownership). Other recordings in that window (trusts, spousal transfers, corrections) are reported separately as transfers that were not sales.
- **Owner-occupied**: the homeowners' exemption claimed on the roll; a proxy, not observed occupancy.
- **Second unit before the fire**: more than one unit or more than one dwelling on the 2024 roll, a multi-family structure per DINS, or an accessory dwelling unit with a building permit issued or approved before 7 January 2025.
- **Like-for-like**: a case whose text says like-for-like and not non-like-for-like.
- **Permitted floor area**: parsed from the case text by the rule in `build_block_tables.py` (the first area attached to a main-dwelling term that is not a garage, porch, patio or similar term, skipping areas that describe the house that burned; ADU areas from ADU phrases). The parsed values for the two blocks were checked by hand against the case descriptions.
- **Stage** (Figure 1, panel c): the county's REBUILD_PROGRESS of the most advanced main-dwelling case, grouped as in construction; permit issued; plans or zoning in review (applications received, zoning cleared, plans received or approved); no application.

## Reproducing the figures

```
pip install -r requirements.txt
cd scripts
python fetch_parcels.py          # ~15 s
python fetch_epicla.py           # ~5 s
python fetch_epicla_history.py   # ~2 min
python fetch_roll2026.py         # ~4 min
python fetch_buildings.py        # ~20 s
python build_fig2_curves.py --cutoff 2026-11-03
python build_fig2_curves.py                       # today
python build_block_tables.py --cutoff 2026-11-03  # needs data/private/blocks.csv, see below
python draw_fig2.py                                # snapshot figure
python draw_fig1.py                                # snapshot figure
```

`draw_fig2.py` and `draw_fig1.py` draw the manuscript figures from `data/snapshot_2026-11-03/`. Pass `--curves`/`--summary` or `--table` to draw from a fresh build; `figures/*_2026-12-17.*` are examples drawn from the pulls of 17 December 2026.

### Snapshot against a fresh pull

Run with `--cutoff 2026-11-03`, the rebuilt pipeline reproduces the November series to within a few tenths of a point: applications 62.5% (published 63%), permits 40.2% (40%), completed dwellings 3.6% (4%), transfers 692 (680) of which 430 sales (423). The small differences come from roll corrections and withdrawn or voided cases recorded by the county since November. Two things cannot be reproduced from a later pull: the in-construction share, which is a status (32% in November, 29% on 17 December 2026, as the county reclassifies completed houses), and the rebuild stages in Figure 1, panel c, for the same reason. `data/snapshot_2026-11-03/` therefore holds the November values as published: the Figure 2 series as recovered from the figure's own vector file, and the per-lot stages as recorded on 3 November 2026.

### Privacy

The figure withholds street names, house numbers, orientation and parcel identifiers for the residents of the two blocks, and so does this repository. The two blocks are defined by `data/private/blocks.csv` (block, lot id, AIN), which is not deposited; `build_block_tables.py` needs it and will not run without it. The deposited per-lot tables carry anonymous lot ids, and `fig1_geometry.json` holds the parcel and building outlines in a local frame (metres from the block centroid, rotated so the street runs horizontally) with no georeference. The raw pulls are the county's public records, unaltered.

## Files

```
README.md, DATA.md, LICENSE, CITATION.cff, requirements.txt
scripts/      common.py, fetch_*.py, build_*.py, draw_*.py
data/raw/     the pulls of 17 December 2026 with *.meta.json sidecars
data/derived/ destroyed_residential_lots.csv; fig2_curves_<cutoff>.csv and
              fig2_summary_<cutoff>.json; block_tables_<cutoff>.csv;
              fig1_geometry.json
data/snapshot_2026-11-03/  the published values: fig2_curves.csv,
              fig2_summary.json, block_tables.csv, fig1_captions.json
figures/      Figure1_pair.*, Figure2_permits_sales.* (manuscript);
              *_2026-12-17.* (drawn from the fresh pull)
```

Field definitions are in `DATA.md`.

## Terms

The code is released under the MIT License. The county and CAL FIRE records are public data republished here unaltered for reproducibility, subject to their publishers' terms of use; they remain the property of the County of Los Angeles and the State of California.

## Citation

Lambrou, N. Data and code for "Restructuring in place after disaster". Zenodo (2026). https://doi.org/10.5281/zenodo.25342335 (all versions; this release: https://doi.org/10.5281/zenodo.25342336).
