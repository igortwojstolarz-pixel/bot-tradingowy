#!/bin/bash
# fetch_all.sh SYMBOL  – pobiera wiele interwałów dla jednej pary (głębokość dobrana do liczby świec)
S=$1
d() { date -u -d "$1 days ago" +%Y-%m-%d; }
python3 fetch_bitget.py $S 1m  $(d 90)   data/${S}_1m.csv
python3 fetch_bitget.py $S 5m  $(d 365)  data/${S}_5m.csv
python3 fetch_bitget.py $S 15m $(d 730)  data/${S}_15m.csv
python3 fetch_bitget.py $S 30m $(d 1095) data/${S}_30m.csv
python3 fetch_bitget.py $S 1H  $(d 2190) data/${S}_1H.csv
python3 fetch_bitget.py $S 12H 2021-01-01 data/${S}_12H.csv
