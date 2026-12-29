#!/bin/sh
# Backtest trzech okresów naraz. Dodatkowe argumenty idą do bota, np.: ./backtest.sh InpRiskPercent=2 InpDirection=2
cd "$(dirname "$0")"
for x in "2015-2020_m15.csv 900" "2020-2023_m5.csv 300" "2023-2026_m5.csv 300"; do
  plik=${x% *}; tf=${x#* }
  ( o=$(build/backtest "dane/$plik" "$tf" 100000 --rozgrzewka dane/rozgrzewka_h4.csv "$@"); echo "$plik  $o" ) &
done
wait
