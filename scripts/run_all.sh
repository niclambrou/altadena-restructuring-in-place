#!/usr/bin/env bash
# Pull the records, build the tables and draw both figures. Run from scripts/.
set -euo pipefail
python fetch_parcels.py
python fetch_epicla.py
python fetch_epicla_history.py
python fetch_roll2026.py
python fetch_buildings.py
python build_fig2_curves.py --cutoff 2026-11-03
python build_fig2_curves.py
if [ -f ../data/private/blocks.csv ]; then
  python build_block_tables.py --cutoff 2026-11-03
  python build_block_tables.py
fi
python draw_fig2.py
python draw_fig1.py
