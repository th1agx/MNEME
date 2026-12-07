# Fimathe no XAUUSD M5 (TradingView)

Arquivo Pine: [mneme_fimathe_xauusd_m5.pine](mneme_fimathe_xauusd_m5.pine).

É uma **estratégia simulada** do Testador do TradingView. Exige `OANDA:XAUUSD` e 5 minutos, marca a sessão de Londres (08:00–17:00, fuso `Europe/London`) e usa os primeiros candles da sessão para formar o canal. Compra quando um candle fechado rompe o topo por uma amplitude completa; venda quando rompe o fundo por uma amplitude. O stop fica no lado oposto do canal e o alvo usa a relação risco/retorno configurada. A ordem simulada é preenchida pelo emulador no próximo tick.

## Configuração antes de habilitar

O script começa pausado e com os parâmetros incompletos. Compare com os valores definidos em Configurações → Fimathe no MNEME e preencha no Pine: tipo de marcação (pavios/corpos), quantidade de velas, tamanho do contrato, risco, alvo em R, exposição, mínimo/máximo/passo do lote, spread, slippage, comissão e limites diários. O script não escolhe valores por você.

1. No TradingView, abra `OANDA:XAUUSD` em `5m`, abra Pine Editor e cole o arquivo.
2. Adicione ao gráfico. Em **Propriedades**, defina o capital inicial e configure comissão e slippage para o instrumento/conta usados. O capital de segurança inicial do script é USD 1; altere-o nas Propriedades antes de simular.
3. Em **Entradas**, informe os parâmetros completos da configuração Fimathe. Os valores de spread/slippage/comissão nas entradas alimentam a estimativa de tamanho da posição; comissão e slippage efetivos do emulador são configurados separadamente em **Propriedades**. Confirme que ambos representam custos coerentes.
4. Marque a confirmação de que conferiu as Propriedades e, por último, **Habilitar simulação**. O Testador de Estratégia apresenta as operações e métricas simuladas.

## Limites do experimento

- Não envia ordens a uma corretora, não cria alertas e não salva negócios no diário Python do MNEME. A persistência no diário exige o fluxo separado de velas/webhook descrito em [TRADINGVIEW-XAUUSD-M5.md](TRADINGVIEW-XAUUSD-M5.md).
- A sessão usa horário de Londres com mudança de horário de verão. É necessário haver no gráfico o candle que abre às 08:00 para iniciar o canal daquele dia.
- Depois de uma saída, o script forma um novo canal com candles seguintes. O motor Python pode reconstruir o canal a partir das últimas velas; portanto os dois resultados podem divergir.
- O tamanho é estimado pelo risco e exposição a partir do fechamento que gerou o sinal. A ordem entra no próximo tick; gaps podem exceder o risco planejado. Confirme contratos/unidades do símbolo OANDA e custos do emulador.
- O emulador usa OHLC para decidir se stop ou alvo aconteceu primeiro quando ambos cabem na mesma vela. Use Bar Magnifier, se disponível, e registre isso na comparação.
- Resultado do Testador não valida rentabilidade nem autoriza dinheiro real. Registre período, parâmetros, custos, quantidade de negócios, resultado líquido e drawdown; valide fora da amostra e com custos/atraso estressados.
