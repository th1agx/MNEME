#!/usr/bin/env bash
# P1: baixa de data.binance.vision só o bloco de exploração (2024-12-01 a 2026-01-31) dos futuros USDⓈ-M.
# Registro: estudos/e9/registro_p1_posicionamento.json. Dados públicos, sem chave. Destino: dados/binance_vision (fora do Git).
#
#     bash estudos/e9/baixar_p1.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
DEST=dados/binance_vision
BASE=https://data.binance.vision/data/futures/um
ATIVOS="BTCUSDT ETHUSDT SOLUSDT"

lista() {
  for a in $ATIVOS; do
    d=2024-12-01
    while [[ "$d" < "2026-02-01" ]]; do
      for t in metrics bookDepth; do echo "$BASE/daily/$t/$a/$a-$t-$d.zip $DEST/$t/$a"; done
      d=$(date -j -v+1d -f %Y-%m-%d "$d" +%Y-%m-%d 2>/dev/null || date -d "$d + 1 day" +%Y-%m-%d)
    done
    for m in 2024-12 2025-01 2025-02 2025-03 2025-04 2025-05 2025-06 2025-07 2025-08 2025-09 2025-10 2025-11 2025-12 2026-01; do
      echo "$BASE/monthly/klines/$a/1m/$a-1m-$m.zip $DEST/klines_1m/$a"
    done
  done
}

baixa() {
  url=$1; pasta=$2; arq=$pasta/$(basename "$url" .zip).csv
  [[ -s $arq ]] && return 0
  mkdir -p "$pasta"
  tmp=$(mktemp)
  if curl -sf --retry 3 -o "$tmp" "$url"; then unzip -p "$tmp" > "$arq"; else echo "falta: $url"; fi
  rm -f "$tmp"
}
export -f baixa

lista | xargs -P 8 -L 1 bash -c 'baixa "$0" "$1"'
echo "pronto: $(find $DEST -name '*.csv' | wc -l) arquivos"
