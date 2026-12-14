#!/usr/bin/env bash
# P5: klines de 1 min do perpétuo (data.binance.vision), de 2021-01 a 2024-11. Sem chave.
# 2024-12 a 2026-01 já estão em dados/binance_vision/klines_1m. Nada de 2026-02 em diante é baixado.
#
#     bash estudos/e9/baixar_p5.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
BASE=https://data.binance.vision/data/futures/um/monthly/klines
DEST=dados/binance_vision/klines_1m

meses() { for y in 2021 2022 2023 2024; do for m in 01 02 03 04 05 06 07 08 09 10 11 12; do [[ "$y-$m" == 2024-12 ]] || echo "$y-$m"; done; done; }

for a in BTCUSDT ETHUSDT SOLUSDT; do
  mkdir -p "$DEST/$a"
  for m in $(meses); do
    destino="$DEST/$a/$a-1m-$m.csv"
    [[ -s $destino ]] && continue
    tmp=$(mktemp)
    if curl -sf --retry 3 -o "$tmp" "$BASE/$a/1m/$a-1m-$m.zip"; then unzip -p "$tmp" > "$destino"; else echo "falta: $a $m"; fi
    rm -f "$tmp"
  done
done
# O arquivo mensal da SOL vem sem 5 dias de 2022; os diários têm. Linhas repetidas são ignoradas na leitura.
for dia in 2022-02-26 2022-02-27 2022-02-28 2022-04-01 2022-04-02; do
  destino="$DEST/SOLUSDT/SOLUSDT-1m-${dia%-*}.csv"
  marca=$(( $(date -u -j -f "%Y-%m-%d %H:%M:%S" "$dia 00:00:00" +%s 2>/dev/null || date -u -d "$dia" +%s) * 1000 ))
  grep -q "^$marca," "$destino" && continue
  tmp=$(mktemp)
  curl -sf --retry 3 -o "$tmp" "https://data.binance.vision/data/futures/um/daily/klines/SOLUSDT/1m/SOLUSDT-1m-$dia.zip" && unzip -p "$tmp" >> "$destino" || echo "falta: SOLUSDT $dia"
  rm -f "$tmp"
done

echo "pronto: $(find "$DEST" -name '*.csv' | wc -l) arquivos"
