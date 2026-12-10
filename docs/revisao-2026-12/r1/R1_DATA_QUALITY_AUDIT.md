# R1 — Auditoria da qualidade dos dados

Auditoria de 10/12/2026, feita só no código (commit `337d4ca`). **Nenhuma contagem de duplicatas, lacunas ou divergências foi medida**: os dados ficam na A1 e não estão no Git. Esses números precisam ser levantados com os comandos de `R1_CURRENT_DATA_STATE.md`, seção 6, e da seção 7 abaixo.

## 1. O que já protege o sistema

| Proteção | Onde | O que garante | Situação |
|---|---|---|---|
| Validação de vela | `dados/velas.py` (`validar`) | Preços presentes e positivos; máxima ≥ abertura, fechamento e mínima; mínima ≤ abertura e fechamento; volumes ≥ 0; volume comprador ≤ volume; abertura alinhada ao intervalo; vela já fechada | **Comprovado** (testes em `tests/test_mercado.py`) |
| Quarentena | `ArmazemVelas._quarentena` | Vela ruim vai para `quarentena/<PAR>.jsonl`, nunca é corrigida | **Comprovado** |
| Primeira versão fica | `ArmazemVelas.gravar` (`drop_duplicates(keep="first")`) | A hora de chegada original não é reescrita; sem duplicata por minuto | **Comprovado** |
| Escrita atômica | `ArmazemVelas._trocar` (`os.replace`) | Arquivo nunca fica pela metade | **Comprovado** |
| Ponto no tempo | `ArmazemVelas.ler(como_de=...)`, `ArmazemEventos.ler(como_de=...)` | Só vela fechada e, se coletada ao vivo, já recebida | **Comprovado**; usada pelo motor, previsor e E9 |
| Reprodução sem futuro | `motor/__main__.py` (`VelasAte`) | O replay entrega a cada minuto só o que existia | **Comprovado** |
| Área selada | `laboratorio/confluencia.py` (`SELADO_DESDE` = 01/08/2026), `motor/treino.py`, `VelasAte` | Treino e replay cortam antes de qualquer cálculo | **Comprovado** no código. A exposição de 06/11 já está registrada em `RASTREABILIDADE.md` |
| Validação cruzada temporal | `laboratorio/validacao.py`, `motor/treino.py` (`dobras_walk_forward`, embargo) | Walk-forward com purga e embargo | **Comprovado** |
| Recuperação de lacunas | `dados/coleta.py` (`recuperar`) | Toda reconexão busca por REST o que faltou | **Comprovado** só para a Binance |
| Lote do TradingView | `tradingview_xauusd.validar_lote` | Ordem crescente, intervalo de 5 min, vela fechada, símbolo e tempo certos | **Comprovado** (corrigido na R0) |
| Notícia suspeita | `motor/leitor.py` | Texto marcado como suspeito não chega à LLM | **Comprovado** |

## 2. Problemas encontrados

Ordenados por impacto na pesquisa e na decisão.

### Q1. Séries diferentes com o mesmo nome (crítico)

`XAUUSD` guarda ouro à vista da Dukascopy (BID) no histórico e o token PAXG da Binance ao vivo. `EURUSD` e os outros pares guardam Dukascopy BID no histórico e Yahoo (lado não declarado) ao vivo. Detalhes em `R1_CURRENT_DATA_STATE.md`, seção 2.

- **Efeito:** o motor treina pesos em um instrumento (`motor/treino.py`) e decide e liquida em outro (`motor/ciclo.py`). Qualquer resultado de Forex ou ouro no simulado mede a combinação, não a estratégia.
- **Detecção hoje:** nenhuma. A coluna `origem` existe e não é lida.

### Q2. Atributos de volume que mudam de sentido entre treino e uso (crítico para Forex e ouro)

| Atributo | Dukascopy (histórico) | Yahoo (Forex ao vivo) | PAXG (ouro ao vivo) |
|---|---|---|---|
| `volume` | Volume de ticks | **0** | Volume do token na Binance |
| `volume_comprador` | **Inventado**: `volume / 2` (`dukascopy.ler_dia`) | 0 | Real, do token |
| `negocios` | 0 | 0 | Real, do token |
| `f_delta_*`, `delta` (`indicadores.py:76`) | Sempre 0 | `NaN` (divisão por zero protegida) | Valor real do token |
| OBV, VWAP, Volume Profile (`indicadores.py`, `metodologias.py`) | Com volume de ticks | Sem volume: degenerados | Com volume de um mercado diferente |

O dataset de ML (`laboratorio/dataset.py:90-95`) e as técnicas usam essas colunas. Em cripto não há problema. Em Forex e ouro, qualquer técnica ou família `f_` treinada no histórico recebe ao vivo uma distribuição diferente, ou vazia.

### Q3. Correção silenciosa no Yahoo

`velas_yahoo` grava `max(h, o, c)` e `min(low, o, c)`. A vela inconsistente é corrigida em vez de ir para a quarentena, o que contraria a regra do próprio armazém ("vela ruim nunca é corrigida"). Não se sabe com que frequência isso acontece.

### Q4. Horário do ouro fixo no inverno dos EUA

`forex_ao_vivo.ouro_aberto` usa pausa diária de 22:00 a 23:00 UTC o ano todo. No horário de verão dos EUA, a pausa real é de 21:00 a 22:00 UTC. Durante cerca de oito meses por ano, a coleta de PAXG grava uma hora em que o ouro à vista está fechado e descarta uma em que está aberto. O PAXG negocia 24 horas, então os dados gravados existem, mas não correspondem ao horário do ouro.

### Q5. Lacunas sem recuperação fora da Binance

| Fonte | Recupera lacuna? |
|---|---|
| Binance | Sim, por REST em toda reconexão |
| Yahoo | Só os últimos 30 min (`JANELA`); queda maior vira lacuna permanente |
| PAXG | Só os últimos 30 min |
| TradingView | Não: o Pages recusa vela com mais de 15 min (`functions/api/market/tradingview.ts`) |
| Dukascopy | Importação manual; dias que falham voltam em `dias_com_falha` e dependem de nova execução |

`ArmazemVelas.lacunas` só lista as lacunas sob demanda. Nada registra lacuna no momento em que ela acontece, e nada separa fim de semana e feriado de falha real em Forex e ouro.

### Q6. Minutos sem negócio viram lacuna na Dukascopy

`dukascopy.ler_dia` descarta minutos com volume 0 ("mercado fechado"). Em horários de pouca liquidez, minutos abertos e sem tick também somem. `continuas` (`laboratorio/backtest.py`) transforma isso em `NaN`, e `liquidar_posicao` pula essas velas. Isso é honesto, mas a contagem de lacunas mistura mercado fechado com minuto sem tick.

### Q7. Lado da cotação não registrado

Nenhuma vela diz se o preço é BID, ASK, médio ou último negócio. Para cripto é último negócio (correto para spot). Para Dukascopy é BID. Para Yahoo, a fonte não declara. Para TradingView OANDA, o gráfico padrão mostra BID, o que não foi verificado no código. Sem esse campo, não é possível calcular custo de entrada e saída nem comparar fontes.

### Q8. Precisão e unidade de preço

- Não existe especificação de casas decimais nem de tamanho do tick por instrumento. Só `dukascopy.ESCALAS` (por par) e `RegraFimathe.pip_size`.
- `laboratorio/forex.simular` e `medir` usam `pip=0.0001` por padrão, que está errado para `USDJPY` e `EURJPY` (0,01) se quem chama esquecer de passar o valor.
- Os preços do Yahoo chegam como `float` da API, com ruído binário, e não são arredondados ao tick.

### Q9. Convenção de horário

Todas as fontes gravam o horário de **abertura** da vela, em UTC (`abertura_em`). Isso está coerente, e foi a causa da falha da Fimathe na R0 (o teste supunha fechamento). Pontos de atenção:

- `fimathe.ler_csv` depende de `csv_utc_offset_minutes` configurado à mão para o CSV do MT5. Um fuso errado desloca toda a série, e o horário de verão do servidor da corretora não é tratado.
- `resultados_macro` corrige um UTC-5 fixo da fonte (`DESLOCAMENTO_DA_FONTE`). Está documentado no código e correto se a fonte não mudar.
- O dia operacional é o de Brasília (`motor`); o dia do armazém é o de UTC. Não é erro, mas precisa estar explícito no contrato.

### Q10. Histórico importado sem hora de chegada

Velas e eventos importados têm `recebido_em` vazio. `como_de` os considera conhecidos assim que fecham. Para preços isso é aceitável. Para o calendário e os resultados macro, o consenso e o "anterior" do histórico podem já estar revisados; o código avisa disso em `resultados_macro.py`, mas não marca a linha como "valor revisado".

### Q11. Sem relatório de qualidade

Quarentena em JSONL, batimentos (`coleta.batimento`, `forex.batimento`) e `resumo` existem. Não existe um relatório persistido por fonte e por dia (velas esperadas, recebidas, recusadas, lacunas, atraso, divergência de outra fonte). Nenhum consumidor consegue recusar dados por qualidade: hoje só a idade da última vela é conferida (`idade_maxima_dados_min` no Risk Engine).

### Q12. Notícias

`noticias.py` grava `publicado_em` (da fonte, pode faltar) e `recebido_em` (do MNEME). O leitor e o previsor usam `recebido_em`, que é o correto para não olhar o futuro. Limitações:

- A validade do contexto é contada a partir de `recebido_em` + 6 h, não da publicação.
- Uma notícia antiga republicada recebe `recebido_em` novo e pode parecer recente; a deduplicação é pelo link (`id`).

## 3. Diferenças entre backtest e produção

| Aspecto | Backtest e treino | Produção (motor ao vivo) |
|---|---|---|
| Fonte de Forex | Dukascopy BID | Yahoo |
| Fonte de ouro | Dukascopy BID, ouro à vista | PAXG, token |
| Volume em Forex | Ticks | 0 |
| Liquidação de expiração fixa | Velas da referência (`digitais/liquidacao.py`) | As mesmas velas de referência; a corretora usa a própria cotação, conferida só pela conciliação (`digitais/conciliacao.py`) |
| Preço de entrada | Abertura da vela seguinte | Abertura da vela seguinte |
| Custo | `custo_bps` fixo (hipótese) | O mesmo |
| Código dos atributos | `laboratorio/dataset.construir` | O mesmo (previsor). **Bom:** sem duplicação de cálculo |

## 4. Vazamento de futuro

Não encontrei vazamento novo no código. Os pontos que exigem cuidado:

1. `VelasAte` (replay) ignora `recebido_em`. Está certo para dados importados, mas o replay de um período com dados ao vivo trataria a vela como conhecida no fechamento, não na chegada.
2. A mistura de fontes (Q1) não é vazamento, mas invalida a comparação entre período de treino e período ao vivo.
3. O "anterior" revisado dos resultados macro (Q10) é vazamento leve, documentado no código.

## 5. Treino e validação

- A separação em tempo é sólida: walk-forward, purga, embargo e área selada.
- Ela não protege contra **troca de fonte** no meio da série (Q1 e Q2): um modelo validado em Dukascopy não foi validado em Yahoo.
- O registro de experimentos (`laboratorio/registro.py`) já grava uma impressão dos dados (`impressao_dos_dados`: qualquer vela diferente muda o hash) e o commit. Ele não grava a fonte nem o lado da cotação: dois conjuntos com fontes diferentes só se distinguem pelo hash, sem dizer por quê. O treino do motor (`motor/treino.py`) também anota a impressão no registro.

## 6. O MNEME rejeita dados inválidos?

| Tipo de defeito | Rejeitado? |
|---|---|
| Vela com OHLC inconsistente | Sim (exceto no Yahoo, que corrige: Q3) |
| Vela aberta ou no futuro | Sim |
| Minuto desalinhado | Sim |
| Duplicata | Sim, fica a primeira |
| Fora de ordem | Reordenado na gravação; o TradingView recusa o lote |
| Preço fora da realidade (salto de 10 %, zero de fonte) | **Não**: não há teste de salto nem comparação com outra fonte |
| Preço parado (fonte congelada repetindo o último valor) | **Não** |
| Fonte errada para o instrumento | **Não** |
| Lacuna | Só listada sob demanda |
| Dado velho na decisão | Sim, no Risk Engine (`idade_maxima_dados_min`) |

## 7. Medições a fazer na A1

Além dos itens de `R1_CURRENT_DATA_STATE.md`, seção 6:

1. Para cada par de Forex e para `XAUUSD`: data da troca de `dukascopy` para `yahoo` ou `binance:PAXGUSDT`, e se há sobreposição.
2. Para os minutos em que existam as duas fontes (se houver), diferença média e máxima de fechamento. Se não houver sobreposição, importar um dia de Dukascopy recente num diretório temporário fora de `dados/` e comparar com o Yahoo do mesmo dia.
3. Quantas velas do Yahoo teriam ido para a quarentena sem a correção de máxima e mínima. Exige recoletar a janela de 30 min com o código antigo em modo de leitura; não é possível no histórico.
4. Lacunas por par fora dos fins de semana.
5. Linhas na quarentena por par e por motivo.
