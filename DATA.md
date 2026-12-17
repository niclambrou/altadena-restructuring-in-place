# Data dictionary

Dates are ISO (YYYY-MM-DD). Shares are fractions of the 5,850 destroyed residential lots unless stated. Field names in the raw pulls are the publishers' own; only the fields listed in the fetch scripts are kept.

## data/raw

| File | Rows | Key fields |
|---|---|---|
| `parcels_altadena.csv` / `.geojson` | 10,369 parcels | `AIN`; situs address; `USECODE`, `USETYPE`; building lines `YEARBUILT1..3`, `UNITS1..3`, `SQFTMAIN1..3`; 2024 roll `ROLL_YEAR`, `ROLL_HOMEOWNERSEXEMP` (7000 = claimed), `ROLL_LANDBASEYEAR`, `LASTSALEDATE`, `LASTSALEAMOUNT`; `DAMAGE` (DINS class of the parcel), `DINS_COUNT` (inspected structures), `STRUCTURECATEGORY`, `TOTAL_UNITS`; debris status `STATUS_ROE_USACE`, `STATUS_HSA_USACE`, `DEBRIS_REMOVAL_EPICLA`; `LCITY`, `COMMUNITY`; polygon geometry (WGS84) |
| `epicla_eaton_cases.csv` | 7,137 cases | `CASENUMBER` (CREC = recovery plan case, CREB = recovery building permit, UNC-BLD* = unincorporated building permit, UNC-EXPR = express temporary housing); `WORKCLASS_NAME`; `STATUS`; `STRUCT_TYPE_DISP`; `MAIN_AIN`; `APPLY_DATE`, `ISSUANCE_DATE`, `COMPLETE_DATE`; `ACCESSORY_DWELLING_UNIT`, `NEW_DWELLING_UNITS`; `REBUILD_PROGRESS` and the milestone flags; `DESCRIPTION` |
| `epicla_history_altadena.csv` | 77,535 rows (54,977 cases; several rows per case) | as above, all years, plus `USE_PROPOSED1/2` |
| `roll2026_altadena.csv` | 10,359 parcels | `AIN`; `UseType`; `YearBuilt`, `SQFTmain`, `Units`; `RecordingDate` (last recorded transfer as of the 2026 roll); `Roll_LandBaseYear`, `Roll_ImpBaseYear`; `Roll_HomeOwnersExemp`; values |
| `buildings_2023_dins_altadena.geojson` | 24,687 outlines | `BLD_ID`, `HEIGHT`, `AREA` (sq ft), `DAMAGE`, `STRUCTURET` (from the DINS join; empty for uninspected outlines); polygon geometry (WGS84) |
| `dins_eaton_points.csv` | 18,428 inspections | CAL FIRE's fields: damage, structure type and category, year built, address fields, `lon`, `lat` |

Each file has a `.meta.json` sidecar with `source`, `where`, `n` and `accessed_utc`.

## data/derived and data/snapshot_2026-11-03

### `destroyed_residential_lots.csv`
The lot universe (5,850 rows): `AIN`, `SITUSZIP`, `COMMUNITY`, `LCITY`, `USECODE`, `YEARBUILT1`, `UNITS1`, `SQFTMAIN1`, `DAMAGE`, `DINS_COUNT`, `TOTAL_UNITS`.

### `fig2_curves_<cutoff>.csv` and `fig2_curves.csv`
One row per month from 2025-01. `application`, `permit`, `complete` (any dwelling), `complete_main` (SFR or MFR only), `transfer` (any recording 7 Jan–31 Dec 2025), `sale` (reassessed subset): cumulative shares of the 5,850 lots whose earliest qualifying event falls in or before the month; events after the cutoff are excluded. `transfer` and `sale` are defined through 2025-12 only (the 2026 roll's lien date). The snapshot file holds the published series recovered from the manuscript figure's vector file (`application`, `permit`, `complete`, `sale`).

### `fig2_summary_<cutoff>.json` and `fig2_summary.json`
Counts behind the figure annotations: lots with an application, with a dwelling permit, with a completed dwelling, in construction as of the access date, transferred and sold in 2025, buyers without an exemption on the 2026 roll, and the shares with no application and in construction. The snapshot file holds the published values.

### `block_tables_<cutoff>.csv` and `block_tables.csv`
One row per lot of the two Figure 1 blocks, anonymous lot ids.

| Field | Meaning |
|---|---|
| `block`, `lot_id` | A or B; A01… in street order |
| `yb1`, `sf1`, `yb2`, `sf2` | year built and floor area (sq ft) of the first and second building lines on the 2024 roll |
| `units24`, `units26` | units on the 2024 and 2026 rolls |
| `hox24`, `hox26` | homeowners' exemption claimed (1) or not (0) |
| `base_year_24`, `base_year_26` | land base year on each roll |
| `rec26` | last recording date on the 2026 roll |
| `transferred_2025`, `sold_2025` | recording 7 Jan–31 Dec 2025; the subset that reset the base year |
| `damage`, `dins_count`, `standing` | DINS class of the parcel; inspected structures; not destroyed |
| `n_cases`, `first_app` | EPIC-LA cases (not temporary housing, withdrawn or void) applied by the cutoff; earliest application date |
| `main_stage`, `adu_planned`, `adu_stage` | stage of the most advanced main-dwelling case; whether an ADU case exists and its stage |
| `like_for_like` | a case on the lot says like-for-like (not non-like-for-like) |
| `permitted_main_sf`, `permitted_adu_sf` | floor areas parsed from the case text |
| `prefire_main_sf` | sum of the 2024 roll's building lines |
| `prefire_adu_permit`, `second_unit` | an ADU building permit issued or approved before the fire; any second unit before the fire |
| `ratio` | (permitted main + ADU) / prefire |
| `as_of` | the cutoff date |

In the snapshot file the stage fields are as recorded on 3 November 2026; the fresh-cutoff files carry stages as of the access date.

### `fig1_geometry.json`
`blocks → block → lot_id → {parcel: [[x, y], …], buildings: [{ring, kind, damage, area_m2, year_class}]}` in local metres, origin at the block centroid, rotated so the street runs horizontally; orientation withheld. `kind` is dwelling, second_unit or outbuilding; `year_class` is pre-1930, 1930-49, 1950-69 or 1970+.

### `fig1_captions.json`
The caption lines printed under each panel group of the manuscript figure.
