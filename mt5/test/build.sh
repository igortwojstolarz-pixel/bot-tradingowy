#!/bin/sh
# Buduje testy i backtest z aktualnego GoldGrid.mq5. Wynik w mt5/test/build/
set -e
cd "$(dirname "$0")"
mkdir -p build
python3 mql2cpp.py ../GoldGrid.mq5 build/ea.hpp
for t in backtest scenariusze; do
  if [ -f $t.cpp ]; then ${CXX:-g++} -std=c++17 -O3 -march=native -w -Ibuild -I. $t.cpp -o build/$t; fi
done
