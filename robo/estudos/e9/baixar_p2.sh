#!/usr/bin/env bash
# P2: baixa só o funding (mensal) de data.binance.vision, bloco de exploração (2024-12 a 2026-01). Sem chave. Destino: dados/binance_vision/fundingRate.
#
#     bash estudos/e9/baixar_p2.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
DEST=dados/binance_vision/fundingRate
for a in BTCUSDT ETHUSDT SOLUSDT; do
  mkdir -p "$DEST/$a"
  for m in 2024-12 2025-01 2025-02 2025-03 2025-04 2025-05 2025-06 2025-07 2025-08 2025-09 2025-10 2025-11 2025-12 2026-01; do
    arq="$DEST/$a/$a-fundingRate-$m.csv"
    [[ -s $arq ]] && continue
    tmp=$(mktemp)
    if curl -sf --retry 3 -o "$tmp" "https://data.binance.vision/data/futures/um/monthly/fundingRate/$a/$a-fundingRate-$m.zip"; then unzip -p "$tmp" > "$arq"; else echo "falta: $a $m"; fi
    rm -f "$tmp"
  done
done
echo "pronto: $(find $DEST -name '*.csv' | wc -l) arquivos"
