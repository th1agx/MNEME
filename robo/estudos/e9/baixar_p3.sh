#!/usr/bin/env bash
# P3: klines 1h (spot, perpétuo, marcação) e funding de data.binance.vision, de 2021-01 a 2026-01. Sem chave.
# A lista de meses termina em 2026-01: a confirmação e o selado nunca são baixados.
#
#     bash estudos/e9/baixar_p3.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
BASE=https://data.binance.vision/data
DEST=dados/binance_vision/carry

meses() { for y in 2021 2022 2023 2024 2025; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do echo "$y-$m"; done; done; echo 2026-01; }

baixar() { # url destino
  [[ -s $2 ]] && return 0
  local tmp; tmp=$(mktemp)
  if curl -sf --retry 3 -o "$tmp" "$1"; then unzip -p "$tmp" > "$2"; else echo "falta: $1"; fi
  rm -f "$tmp"
}

for a in BTCUSDT ETHUSDT SOLUSDT; do
  mkdir -p "$DEST/spot/$a" "$DEST/perp/$a" "$DEST/marca/$a" "$DEST/funding/$a"
  for m in $(meses); do
    baixar "$BASE/spot/monthly/klines/$a/1h/$a-1h-$m.zip" "$DEST/spot/$a/$a-1h-$m.csv"
    baixar "$BASE/futures/um/monthly/klines/$a/1h/$a-1h-$m.zip" "$DEST/perp/$a/$a-1h-$m.csv"
    baixar "$BASE/futures/um/monthly/markPriceKlines/$a/1h/$a-1h-$m.zip" "$DEST/marca/$a/$a-1h-$m.csv"
    baixar "$BASE/futures/um/monthly/fundingRate/$a/$a-fundingRate-$m.zip" "$DEST/funding/$a/$a-fundingRate-$m.csv"
  done
done
echo "pronto: $(find $DEST -name '*.csv' | wc -l) arquivos"
