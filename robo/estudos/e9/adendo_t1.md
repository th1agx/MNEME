# Adendo ao registro T1 (tese em sombra)

## 2026-12-14, antes de qualquer tese do serviço ao vivo

- **Regra de alvo corrigida.** Com o alvo no primeiro nível à frente, o teste de fumaça (velas de BTC de jan/2026, sem LLM) não gerava nenhum plano. O alvo passa a ser o primeiro nível que paga risco-retorno líquido de 1,5, até 6 ATR de 1 h. Os níveis no caminho são informados à LLM como obstáculos.
- O ATR de 1 h passa a constar no que a LLM lê.
- Teste de fumaça não conta para a avaliação.

## 2026-12-14 19:26 UTC, antes da primeira tese que conta

- **Hora do registro corrigida.** O campo `registrado_em` (22:00 UTC) está errado. A marca válida é o commit do registro, `fb0b918`, às 19:14 UTC. Contam só teses com momento a partir de 2026-12-14 20:00 UTC.
- **Gravador oficial:** um só, num Mac, com o código travado em `fb0b918`, modelo `qwen3:8b`, uma execução por hora (minuto 2), com os dados de mercado copiados do servidor em modo de leitura. Os testes anteriores foram gravados em pastas temporárias e não contam.
- **Lacunas esperadas:** horas com o Mac desligado, dormindo ou sem rede não têm tese e não são preenchidas depois.
- **Previsão do modelo de velas:** nos 7 dias anteriores, cerca de 1 em cada 5 previsões de fim de hora chegou depois do corte de 15 s. Nessas horas ela fica fora do dossiê.
