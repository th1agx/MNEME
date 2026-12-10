# MNEME: estratégia de pesquisa quantitativa

Revisão de 10/12/2026. Este plano é subordinado ao [Product Charter](../PRODUCT_CHARTER.md) e à régua `e9/regua.py` v1. Ele não promete encontrar uma estratégia lucrativa. Ele define **como descobrir, com o menor custo, onde existe vantagem e onde não existe**.

---

## 1. O que os dados do próprio MNEME já ensinaram

Ponto de partida obrigatório. Os números são do desenvolvimento (até 31/07/2026) e estão em `robo/conhecimento/setups.md`.

| Fato medido | Implicação para a pesquisa |
|---|---|
| Direção em 1 a 60 min: AUC de 0,52 a 0,54. Logística equivale às árvores | O sinal de direção existe, mas é fraco. Modelos mais complexos não vão criá-lo |
| O sinal é de **reversão**: RSI e Bollinger extremos pesam a favor; rompimento, reteste e FVG pesam contra. Continuação perde sempre | A família "mean reversion de curto prazo" é a única com rastro interno. Momentum só tem chance em horizontes **longos** (horas a dias), que quase não foram testados |
| Expiração de 1 min não se sustenta: com 1 min de atraso, BTC cai de 55,93% para 50,73% | Horizontes muito curtos são dominados por latência |
| Spot: todas as 54 combinações perdem de -0,16% a -0,27% por operação, com custo de 0,24% | O movimento esperado em 5 a 60 min tem a ordem de grandeza do custo. **O horizonte precisa crescer ou o custo precisa cair** |
| Volatilidade: R² de 0,38 a 0,72, de 9% a 30% melhor que a referência | **É o melhor produto preditivo.** Serve para dimensionar o risco, filtrar momentos e escolher quando não operar |
| Ao redor de CPI e payroll, o movimento em 15 min é 14% a 18% maior. A surpresa não previu a direção (n de 13 a 26) | Eventos servem como veto e para ajustar o tamanho. A direção por surpresa exige muito mais amostra |
| Juntar metodologias (SMC, Fibonacci, Ichimoku) não melhorou a AUC | Parar de adicionar indicadores. Pesquisar **outras fontes de informação** (fluxo, funding, cruzamento entre mercados, horário) |

---

## 2. Princípios

1. **Hipótese com mecanismo antes do dado.** Toda hipótese diz *por que* o efeito existiria: quem paga a vantagem, que restrição gera a ineficiência e por que ela não foi arbitrada. Sem mecanismo, vira exploração e não aprova nada (o `e9/hipoteses.py` já exige um vocabulário fechado).
2. **Medir na modalidade em que vai operar.** Expiração fixa usa payout e empate. Spot, perpétuo, Forex e ouro usam R líquido de spread, taxa e slippage, com BID e ASK. Resultado de uma modalidade não vale para outra.
3. **Expectativa líquida com intervalo**, nunca acerto isolado. O critério de entrada é o **limite inferior** do intervalo (bootstrap por blocos de dias) acima de zero, não a média.
4. **Contar todas as tentativas.** Incluem-se as do E9 generativo, as tentativas visuais no TradingView e as variações de parâmetro. O número entra no DSR e na família do Holm.
5. **Um holdout só se usa uma vez por hipótese**, e o holdout limpo agora é **prospectivo**. Ver §4.
6. **Simples primeiro.** A regra, depois a logística, depois o LightGBM. Um modelo mais complexo só entra se vencer o anterior fora da amostra, já com custos.
7. **Níveis de evidência separados no relatório:** literatura, backtest de terceiros, desenvolvimento do MNEME, confirmação do MNEME, paper prospectivo e capital real. Nunca se promove de um nível para outro por analogia.

---

## 3. Mercados e horizontes: por onde começar

| Ordem | Mercado | Por quê | Horizonte inicial | Modalidade de medição |
|---|---|---|---|---|
| **1** | BTC, ETH e SOL (Binance) | 24 meses de 1 min, volume e agressão reais, trades, livro, funding e OI coletados desde 05/11, custo público | **1h a 1 dia** para direção e momentum; 5 a 15 min só como filtro ou para expiração fixa | Perpétuo (taxa menor que spot e permite vender) e spot; expiração fixa em paralelo, quando o payout for medido |
| **2** | EUR/USD e USD/JPY | Dukascopy com 24 meses; eventos macro frequentes e bem datados; sessões claras | **1h a 4h**; eventos em janela de 15 a 60 min | Com stop e alvo, BID/ASK (baixar o ASK), sem volume |
| **3** | XAU/USD | Interesse do dono e a Fimathe. Falta fonte ao vivo confiável (hoje é PAXG ou webhook) | 1h | Com stop e alvo, spread medido |
| **4** | Expiração fixa (estilo Quotex) | Só faz sentido com **payout e preço da plataforma medidos** (`digitais/captura.py`) | 5 a 15 min (1 min reprovado) | Payout real e empate |
| **5** | Solana on-chain e seguir traders | Dados e custos específicos (DEX, slippage) | Eventos | Slippage modelado (`slippage-modeling`) |

Ações ficam para depois, como define o Charter.

---

## 4. Protocolo de validação (corrige a situação atual)

### 4.1 Particionamento do tempo

| Bloco | Período | Uso |
|---|---|---|
| Exploração | Até 31/01/2026 | Livre, sem correção. Nada é aprovado aqui |
| Confirmação histórica | 01/02 a 31/07/2026 | **Só para hipóteses novas** (famílias não tocadas). Uma execução por hipótese, com lacre por impressão (padrão do C1). **Os pesos do motor não podem ser treinados aqui** se forem confirmados aqui |
| Selado antigo | 01/08 a 09/12/2026 | **Declarar formalmente como "exposto"** para a família reversão, Bollinger e RSI em ETH. Para famílias novas e não tocadas, continua usável como confirmação final, **uma vez** |
| **Holdout prospectivo** | A partir da data de registro de cada hipótese | **O único teste limpo para os candidatos atuais.** A hipótese é registrada, o motor ou a sombra grava antes do resultado, e o placar é apurado depois. É o que o `previsor.py` e o `e9/variantes.py` já fazem |

### 4.2 Validação dentro do desenvolvimento

- **Walk-forward expansivo com purga e embargo** (já existe). Adicionar a **CPCV** (*Combinatorial Purged Cross-Validation*, López de Prado 2018, cap. 12) para obter uma distribuição de Sharpe por caminho, e não um número só.
- **Placebo e rótulo embaralhado** obrigatórios (já existem).
- **Atraso de 1 vela e de 1 minuto** obrigatórios (já existem).
- **Estabilidade:** resultado por trimestre, por ativo, por regime e por sessão. Nenhuma dimensão crítica pode piorar (já está na régua).
- **Sensibilidade a parâmetros:** a vizinhança dos parâmetros escolhidos precisa ser "um platô", não "um pico". Relatar o mapa de calor, não só o melhor ponto.

### 4.3 Correção para muitos testes

- **Holm** dentro da família mensal de confirmações (régua v1).
- **DSR** (Bailey e López de Prado, 2014) com N = **todas** as tentativas da família, inclusive as do E9 generativo.
- **PBO por CSCV** (Bailey, Borwein, López de Prado e Zhu, 2017) quando o candidato vem de uma seleção entre muitas variantes.
- Para comparar contra uma referência entre muitas estratégias: o **Reality Check de White** (2000) ou o **SPA de Hansen** (2005) com bootstrap estacionário. Avaliar a implementação em `laboratorio/validacao.py`.
- Referência de rigor: Harvey, Liu e Zhu (2016) propõem t > 3 como barreira para novos fatores sob múltiplos testes. É uma ordem de grandeza útil, **não uma lei**.

### 4.4 Orçamento do E9 generativo

O laço de hora em hora da LLM sobre a mesma janela é *data snooping* adaptativo. Regras propostas:

1. Um **orçamento de tentativas por braço e por mês**, registrado na régua, que entra no N do DSR.
2. A LLM **não recebe os acertos numéricos** dos melhores, só as **falhas qualitativas** (para não repetir) e a lista de mecanismos já tentados.
3. As promissoras vão para a **fila prospectiva**, não para a janela histórica de confirmação, que já foi consumida por outros programas.

### 4.5 Métricas obrigatórias no relatório

Por estratégia, já líquidas de custo, com intervalo de 95% por bootstrap em blocos de dias:

| Grupo | Métricas |
|---|---|
| Resultado | Expectativa (R ou unidade de aposta), fator de lucro, resultado total, custo total e custo em % do bruto |
| Risco | Desvio, drawdown máximo, duração do drawdown, Sortino, Calmar, recovery factor, pior sequência |
| Ajustado | Sharpe anualizado **e** por operação; DSR com N declarado; PBO quando houver seleção |
| Atividade | Número de operações, por dia, duração média, exposição (% do tempo posicionado) |
| Estabilidade | Por trimestre, ativo, regime, sessão e dia da semana; número de períodos positivos |
| Previsão | AUC, Brier, erro de calibração (ECE), curva de confiabilidade, fração com calibração válida |
| Robustez | Com atraso, com custo dobrado, placebo, rótulo embaralhado, parâmetros vizinhos |

O `laboratorio/avaliacao.metricas` já calcula expectativa, fator de lucro, pior queda, Sharpe e Sortino. Faltam Calmar, recovery, exposição, duração, custos totais e intervalos por blocos. **Não há limiar universal**: a amostra mínima sai de `regua.amostra_minima` para o efeito mínimo e o poder declarados.

### 4.6 Custos (medir, não supor)

| Mercado | O que medir | Fonte |
|---|---|---|
| Cripto spot e perpétuo | Taxa maker e taker vigente, spread do topo do livro, slippage por tamanho (já há livro desde 05/11) | Tabela pública da corretora e `binance_fluxo.py` |
| Forex e XAU | Spread BID/ASK por hora do dia; alargamento em eventos; *swap* para posições overnight | Dukascopy ASK; depois, a corretora-alvo |
| Expiração fixa | Payout por ativo e horário; diferença entre o preço da plataforma e a referência | `digitais/captura.py` e `conciliacao.py` |

---

## 5. Famílias de hipóteses (priorizadas)

Formato: **ID · hipótese · mecanismo · definição · dados · referência · falsificação**. As referências de literatura são de nível "literatura" e **não foram reproduzidas no MNEME**.

### Prioridade 1: usar o que já é forte

**H-VOL-1 · Exposição ajustada pela volatilidade prevista**
- **Mecanismo:** a volatilidade é persistente e previsível, mas o retorno esperado não sobe na mesma proporção. Reduzir a exposição na vol alta melhora o Sharpe.
- **Definição:** tamanho_t = alvo_σ / σ̂_t, com σ̂ do modelo de volatilidade atual (`laboratorio/previsao.py`) comparado ao **HAR-RV** (Corsi, 2009) como referência.
- **Dados:** cripto 1 min, de 1h a 1 dia.
- **Referência:** Moreira e Muir (2017), *Volatility-Managed Portfolios*.
- **Falsificação:** o Sharpe e o drawdown de qualquer estratégia candidata não melhoram com o dimensionamento por σ̂ contra o tamanho fixo, fora da amostra.
- **Por que primeiro:** não depende de achar direção. Melhora o risco de tudo.

**H-VOL-2 · Filtro de não operar**
- **Hipótese:** a reversão de curto prazo funciona melhor em regime calmo e sem tendência. Desenvolvimento: 58,4% contra 53,6% em ETH 15m.
- **Definição:** operar só quando σ̂ estiver abaixo do percentil q do passado e a eficiência do movimento estiver abaixo de e. Tanto q quanto e são definidos na exploração.
- **Falsificação:** no holdout prospectivo, a diferença entre os regimes some.
- **Observação:** é o C1 do E9 (pré-registrado em 11/11). Usar o resultado já lacrado.

### Prioridade 2: reversão, a única família com rastro interno

**H-REV-1 · Reversão após movimento extremo, em perpétuo, com custo maker**
- **Mecanismo:** pressão de liquidez transitória (ordens grandes, liquidações) empurra o preço além do equilíbrio. Quem fornece liquidez recebe o prêmio.
- **Definição:** z = r_{t−k,t} / σ̂_t. Se z < −z*, compra; se z > z*, vende. Saída por tempo h ou barreiras em σ̂. Entrada com ordem limitada, e se não executar, não conta.
- **Dados:** cripto de 5 a 60 min, livro para estimar a probabilidade de execução.
- **Referência:** Jegadeesh (1990) e Lehmann (1990) para a reversão de curto prazo; sobre o efeito em cripto, só o estudo citado em `setups.md` (2021).
- **Falsificação:** a expectativa líquida (com a taxa maker e a **seleção adversa** da ordem limitada) tem limite inferior ≤ 0.
- **Risco conhecido:** a ordem limitada é executada justamente quando o preço continua contra (seleção adversa). Simular com o livro, não supor.

**H-REV-2 · Reversão contra rompimento curto**
- **Hipótese:** o rompimento acerta só de 43% a 44% em 15 min (desenvolvimento). Operar contra ele.
- **Status:** registrada em `setups.md` como "hipótese nova". Precisa de pré-registro antes da medição.

### Prioridade 3: horizontes longos e outras fontes de informação

**H-MOM-1 · Momentum de série temporal em cripto (1 dia a 1 semana)**
- **Mecanismo:** subreação e fluxo de tendência; em cripto, atenção e entrada de investidores.
- **Definição:** sinal = sign(r_{t−L,t}) com L ∈ {1, 3, 7, 14} dias, tamanho por σ̂, rebalanceamento diário.
- **Referência:** Moskowitz, Ooi e Pedersen (2012), *Time Series Momentum*; Hurst, Ooi e Pedersen (2017), *A Century of Evidence on Trend-Following*; Liu e Tsyvinski (2021), *Risks and Returns of Cryptocurrency* (momentum semanal).
- **Falsificação:** não supera comprar e segurar ajustado pela volatilidade, depois de custos.
- **Observação:** é o oposto do que o MNEME estudou até agora (minutos). Exige poucos trades, então o **custo deixa de dominar**, mas a amostra efetiva é pequena (24 meses ≈ 100 semanas). Poder estatístico baixo: usar `mneme-poder-estatistico`.

**H-FUND-1 · Funding extremo como aglomeração de posições**
- **Mecanismo:** funding muito positivo indica alavancagem comprada concentrada, com risco de desmonte (liquidações em cascata).
- **Definição:** z do funding contra o seu histórico; z do OI. Retorno nas próximas 8h a 3 dias, condicionado aos dois.
- **Referência:** Schmeling, Schrimpf e Todorov (2023), *Crypto Carry*, BIS Working Paper.
- **Dados:** funding (há histórico), OI (29 dias de histórico, mais a coleta). **Amostra de OI insuficiente hoje**: acumular.
- **Falsificação:** sem diferença de retorno condicional após Holm.

**H-FLOW-1 · Desequilíbrio do livro e da agressão como previsão de curtíssimo prazo**
- **Mecanismo:** o desequilíbrio de ordens no topo do livro prevê a variação de preço seguinte.
- **Definição:** OFI (*order flow imbalance*) agregado por minuto, mais o delta de agressão.
- **Referência:** Cont, Kukanov e Stoikov (2014), *The Price Impact of Order Book Events*.
- **Expectativa realista:** a vantagem dura segundos. No MNEME (decisão em minutos e custo taker), o uso provável é **como atributo** do modelo de volatilidade e do filtro de execução (quando entrar com a ordem limitada), não como estratégia própria.
- **Falsificação:** o OFI não melhora a AUC nem o R² do modelo de 5 min fora da amostra.

**H-XM-1 · Liderança entre ativos (BTC para ETH e SOL)**
- **Mecanismo:** o preço de BTC incorpora informação antes dos outros (liquidez maior).
- **Definição:** r_{ETH, t+1..t+h} regredido em r_{BTC, t−k..t}, com erro HAC.
- **Falsificação:** o coeficiente não é significativo com 1 minuto de atraso, ou o efeito some depois do custo.

**H-XM-2 · Dólar e juros como contexto de EUR/USD, USD/JPY e XAU**
- **Mecanismo:** diferencial de juros e força do dólar movem os três.
- **Dados:** o calendário (consenso e surpresa) já existe; faltam os rendimentos dos Treasuries.
- **Uso esperado:** regime e contexto de 1h a 1 dia, não um gatilho.

### Prioridade 4: sessão, horário e eventos

**H-SES-1 · Efeitos de sessão em Forex**
- **Mecanismo:** liquidez e fluxo de *hedge* concentrados na abertura de Londres e Nova York e no *fix* de Londres às 16h.
- **Referência:** Melvin e Prins (2015), *Equity hedging and exchange rates at the London 4 p.m. fix*.
- **Definição:** retorno e volatilidade por bloco de 15 min, por dia da semana. Teste de diferença com bootstrap por dia.
- **Falsificação:** nenhuma janela sobrevive ao Holm sobre as 96 janelas.

**H-EVT-1 · Reação a anúncios macro (Forex e ouro)**
- **Mecanismo:** a surpresa padronizada contra o consenso move o câmbio nos minutos seguintes.
- **Referência:** Andersen, Bollerslev, Diebold e Vega (2003), *Micro Effects of Macro Announcements*.
- **Definição:** surpresa padronizada S = (divulgado − consenso) / σ(surpresas). Retorno de t+1min a t+h.
- **Diferenciar** expectativa (consenso), fato (divulgado), surpresa (S) e reação (retorno observado). **O sentimento da notícia não entra aqui.**
- **Amostra:** cerca de 12 CPI por ano por país. Com 24 meses, o poder é baixo. Começar pelo efeito sobre a **volatilidade** (já confirmado: de +14% a +18%) e usá-lo como veto ou para reduzir o tamanho.

**H-NEWS-1 · Notícias como condicionante, não como gatilho**
- **Hipótese:** o acerto das estratégias existentes difere com a notícia a favor, contra ou ausente.
- **Status:** medido em sombra (63,0% contra 52,3%), com intervalos sobrepostos. Continuar acumulando. Critério: intervalos separados e um teste pareado.

### Prioridade 5: reavaliar o que existe

| Estratégia atual | Ação de pesquisa |
|---|---|
| Confluência do motor (42 estratégias) | Reduzir a **uma estratégia por família e ativo**, escolhida na exploração. Medir no holdout prospectivo com limite inferior. Desligar as variantes sem evidência |
| Fimathe XAUUSD | Rodar o backtest com dados Dukascopy BID/ASK e a política de stop. Pré-registrar n mínimo. Decidir manter ou arquivar pelo número, não pela origem |
| Seguir traders | Refazer a medição corrigindo o viés de sobrevivência (Fase 2 do roadmap original). Comparar com comprar o mesmo token sem os traders |
| Sombra Forex (baseline e H1) | Remedir em R com BID/ASK; o resultado binário atual não vale como evidência de Forex |
| Engolfo e OTC (extensão) | Só coleta manual. Sem investimento de pesquisa até o payout e o preço OTC serem medidos |

### Famílias deliberadamente adiadas

- **Arbitragem estatística (pares cointegrados em cripto):** cointegração instável, custos de duas pernas. Baixa prioridade.
- **Deep learning e RL:** só depois de um modelo tabular vencer a referência e houver um simulador validado (ADR-0010, roadmap Fase 10).
- **Elliott, harmônicos e SMC discricionários:** sem definição matemática estável. Só entram se forem formalizados como regra testável.

---

## 6. Prediction Engine: alvos e modelos

| Alvo | Referência simples | Candidatos | Saída para a decisão |
|---|---|---|---|
| σ̂ (1h, 4h, 1 dia) | HAR-RV, EWMA | LightGBM com atributos de fluxo e calendário | σ̂ e intervalo (regressão quantílica) |
| P(sobe em h) | Taxa base, logística | LightGBM, XGBoost | p calibrada (isotônica com passado), ECE |
| P(alvo antes do stop) | Taxa base por σ̂ | Logística, LightGBM sobre triple-barrier | p calibrada |
| P(retorno líquido > custo) | | Logística sobre o retorno líquido | p e expectativa em R |
| Regime | Regra atual (tendência 60 min e percentil de σ) | GMM com 2 a 4 componentes; HMM gaussiano de 2 a 3 estados (Hamilton, 1989) | Rótulo e probabilidade do regime |
| Incerteza | | Conformal (split, com o passado) | Intervalo e cobertura medida |

**Critério para o regime:** um detector só "vence" se **condicionar uma estratégia melhora a expectativa fora da amostra**, não pela qualidade do ajuste estatístico (verossimilhança, BIC).

**Drift:** PSI por atributo e Brier móvel da previsão ao vivo. Quando um alarme dispara, o modelo volta à sombra até ser retreinado e revalidado.

---

## 7. Fluxo de uma hipótese até a operação

```mermaid
flowchart LR
  A[Ideia: literatura, LLM, dossiê] --> B[Registro: mecanismo, definição, régua, N tentativas]
  B --> C[Exploração]
  C -->|promissora| D[Confirmação: uma vez, com lacre]
  D -->|candidata| E[Sombra prospectiva: n por poder]
  E -->|limite inferior > 0| F[Paper operado, com risco]
  F -->|dono aprova| G[Sinal público / capital mínimo]
  C & D & E & F -->|falha| X[Arquivo de falhas: entra no N]
```

Toda etapa grava um manifesto: impressão dos dados, impressão do código, régua, custos e resultado. O registro já existe em três formatos; **unificar** (ver Roadmap).
