# MNEME: roadmap técnico priorizado

Revisão de 10/12/2026. Este roadmap complementa o [ROADMAP original](../architecture/ROADMAP.md) (entregas E1 a E10) e é subordinado ao [Product Charter](../PRODUCT_CHARTER.md). Ele não redefine o produto: muda a **ordem** de trabalho a partir do diagnóstico em [MNEME_CURRENT_STATE.md](MNEME_CURRENT_STATE.md).

**Tamanho:** P (até 3 dias de trabalho focado), M (1 a 2 semanas), G (mais de 2 semanas ou contínuo). Não há datas prometidas. Cada etapa termina por critério objetivo, e todas entregam valor sozinhas.

---

## Visão geral

```mermaid
flowchart TD
  R0[R0 Verdade e higiene P] --> R1[R1 Instrumentos e custos reais M]
  R0 --> R2[R2 Contratos e livro-razão único M]
  R1 --> R2
  R2 --> R3[R3 Previsão v1: volatilidade, calibração, drift M]
  R2 --> R4[R4 Programa de pesquisa G contínuo]
  R3 --> R4
  R3 --> R5[R5 Decisão e risco v2 M]
  R4 --> R5
  R5 --> R6[R6 Sinais públicos medidos P/M]
  R5 --> R7[R7 Execução real controlada M]
  R4 --> R8[R8 Agentes com métrica M]
  R2 --> RC[RC Consolidação contínua]
```

**Regra de ouro:** se, ao fim da R4, nenhuma hipótese passar no holdout prospectivo, **não se avança para a R7**. Esse é um resultado válido do projeto, não um fracasso (como no roadmap original).

---

## R0 · Verdade e higiene (P) — imediato

**Objetivo:** a `main` verde, a documentação honesta e o período de prova definido.

| Tarefa | Critério de conclusão |
|---|---|
| Corrigir a regressão `janela_calendario_min`: decidir se é obrigatória para todo mercado ou só para Forex, e atualizar `Limites`, os testes e o `operacao.exemplo.json` | Os 15 testes do motor e do quadro passam |
| **Conferir o `dados/operacao.json` da A1**: o motor está recusando tudo? | O diário da A1 mostra operadas depois da data da mudança, ou a causa fica registrada |
| Corrigir a validação de `tradingview_xauusd` (aceita lote inválido) e investigar a falha da Fimathe em Londres (fuso) | Os testes passam em Linux e Windows |
| `scripts/sigilo.sh` é local e está no `.gitignore` por decisão do dono. Decidir como colaboradores o recebem (o `AGENTS.md` exige rodá-lo) | Decisão do dono registrada |
| CI Python **obrigatório** para o merge (`uv run pytest`) | Uma PR com teste vermelho é bloqueada |
| Atualizar o README (stack real, contagem de testes, XAU por aproximação) e a `RASTREABILIDADE.md` (o motor existe) | Nenhuma tecnologia citada que não seja importada |
| Registrar formalmente a **exposição da área selada** para a família reversão/Bollinger/RSI em ETH e **abrir o holdout prospectivo** com data de início | Nota no Vault e no `MNEME_DECISIONS.md` |
| Os limites de risco do paper decididos pelo dono, por mercado (a meta de 20% ao dia sai) | `operacao.json` com valores aprovados |

**Dependências:** nenhuma. **Risco de não fazer:** todo número de paper posterior pode estar errado.

---

## R1 · Instrumentos e custos reais (M)

**Objetivo:** cada mercado medido na modalidade em que seria operado.

| Tarefa | Critério |
|---|---|
| `Instrumento` único (símbolo, classe, fonte, volume real ou não, pip, sessão, custo medido ou hipótese) substituindo as cinco listas de pares | Um só lugar define os pares; grep sem listas duplicadas |
| Dukascopy **ASK** além do BID; spread por hora do dia | Histórico de spread de EUR/USD, USD/JPY e XAU/USD por hora |
| Sombra Forex e E9 em Forex passam a usar `laboratorio/forex.py` (R líquido, BID/ASK), e não o payout de 85% | Nenhum Forex avaliado com `liquidar_fixa` |
| XAU ao vivo: escolher a fonte (OANDA via webhook para todo o motor, ou outra gratuita e permitida); **retirar o PAXG da decisão** | O motor de XAU usa uma cotação de XAU |
| Custos cripto: tabela vigente (maker e taker, spot e perpétuo) e slippage pelo livro coletado | `custo_medido=True` com a fonte registrada |
| Expiração fixa: publicar a amostra de payout real da captura assistida (`digitais/captura.py`), por ativo e horário | Distribuição de payout com n declarado |

**Dependência:** R0.

---

## R2 · Contratos e livro-razão único (M)

**Objetivo:** a pesquisa, o paper e (no futuro) o real usam as mesmas peças.

| Tarefa | Critério |
|---|---|
| Contratos `Previsao`, `Intencao` e `PoliticaExecucao` (dataclasses congeladas) | O motor, o laboratório e a Fimathe usam os mesmos tipos |
| Interface de estratégia: `intencao(contexto) -> Intencao | None`. A confluência, a Fimathe e o seguir traders viram implementações | Uma estratégia nova não precisa de serviço nem carteira próprios |
| **Livro-razão único** de operações (coluna `carteira`, `origem` em backtest, paper, sombra ou real, custo, P&L em R e em moeda), migrando `diario`, `sombra_forex`, `carteira_*` e `digitais/banco` | Um relatório por carteira sai de uma consulta só |
| **Manifesto de experimento** (impressão dos dados, do código e da régua, custos, resultado) e **um** registro de tentativas no lugar de três | O DSR conta o N de todas as fontes |
| Relatório padrão de métricas (§4.5 da estratégia de pesquisa), com bootstrap por blocos de dias | Toda estratégia publica o mesmo quadro |

**Dependências:** R0. A R1 é desejável antes, para o contrato `Instrumento`.

---

## R3 · Previsão v1 (M)

**Objetivo:** levar à decisão o que o sistema já prevê bem.

| Tarefa | Critério |
|---|---|
| Modelo de volatilidade em produção: HAR-RV como referência, LightGBM como candidato; previsão ao vivo gravada antes do resultado | R² ao vivo contra o desenvolvimento, com o desvio relatado |
| Direção com probabilidade calibrada (isotônica com o passado) e ECE ao vivo | Uma probabilidade só aparece na tela quando a calibração é válida (ADR-0009) |
| Alvo triple-barrier e P(líquido > custo) para as modalidades com stop | Comparados à taxa base |
| Regime: comparar a regra atual com GMM e HMM pelo critério "melhora a estratégia fora da amostra" | Relatório que adota ou descarta |
| Drift: PSI por atributo e Brier móvel, com alarme que manda o modelo para a sombra | Alarme testado com dado deslocado |
| Retreino agendado em walk-forward (por exemplo, mensal), com versão e rollback | Cada modelo carrega sua janela de treino no manifesto |

**Dependência:** R2.

---

## R4 · Programa de pesquisa (G, contínuo)

Segue o [MNEME_QUANT_RESEARCH_STRATEGY.md](MNEME_QUANT_RESEARCH_STRATEGY.md).

| Ordem | Trabalho | Critério para encerrar cada item |
|---|---|---|
| 1 | H-VOL-1 e H-VOL-2 (dimensionar por σ̂ e não operar em regime ruim) | Relatório com holdout prospectivo |
| 2 | H-REV-1 em perpétuo com ordem limitada (seleção adversa simulada pelo livro) e H-REV-2 | Limite inferior da expectativa líquida |
| 3 | H-MOM-1 (1 dia a 1 semana) e H-FUND-1 (quando o OI tiver amostra) | Idem, com o poder declarado |
| 4 | H-SES-1 e H-EVT-1 em Forex com BID/ASK | Idem |
| 5 | Reavaliar a confluência (de 42 para algumas), a Fimathe, o seguir traders e a sombra Forex | Manter, modificar, isolar ou arquivar, com o número |
| Contínuo | E9 generativo com orçamento, sem retorno numérico à LLM, e promissoras para a fila prospectiva | N mensal registrado e incluído no DSR |

**Critério da fase:** pelo menos uma estratégia com limite inferior > 0 no holdout prospectivo, com o n que a régua exige, **ou** um relatório de que nenhuma passou.

---

## R5 · Decisão e risco v2 (M)

| Tarefa | Critério |
|---|---|
| A decisão usa o **limite inferior** da expectativa e só estratégias **promovidas** operam no paper principal; o resto fica em sombra | Nenhuma operação com o limite inferior ≤ 0 |
| Exposição agregada por ativo, moeda (USD em EUR/USD, USD/JPY e XAU) e cluster correlacionado (BTC, ETH, SOL) | Teste de propriedade: nenhuma sequência excede o teto |
| Tamanho = risco em R ÷ distância do stop, com σ̂ (H-VOL-1, se aprovada); nunca sobe depois de perda (mantido) | Testes de propriedade existentes mais os novos |
| Circuit breaker por qualidade de dados (lacuna, atraso, divergência entre fontes) | Fonte parada leva o motor a não abrir |
| Política de **sinais** separada da política **autônoma** (o sinal pode mostrar "em validação"; a operação autônoma só o que foi promovido) | Duas configurações e um só motor |

**Dependências:** R3 e R4 (para haver o que promover).

---

## R6 · Sinais públicos medidos (P/M)

| Tarefa | Critério |
|---|---|
| Telegram e extensão publicam **só** intenções de estratégias promovidas, com a probabilidade calibrada ou sem %; os testes aparecem separados (como a extensão já faz) | Todo sinal público tem estado e resultado apurado |
| Placar público por estratégia com intervalo | Página do site atualizada pelo livro-razão |
| Primeira mensagem real ao grupo com autorização do dono (pendência da E6) | Registro do envio |

---

## R7 · Execução real controlada (M) — bloqueada por evidência e pelo dono

| Tarefa | Critério |
|---|---|
| Adaptador Binance (testnet primeiro; chave sem saque) com estados da ordem, idempotência e reconciliação | 50 ou mais operações na testnet, com a diferença paper contra testnet medida |
| Testes de falha: desconexão, ordem parcial, reinício no meio da ordem | Todos os cenários cobertos |
| Capital mínimo, só para a estratégia promovida e só com a aprovação escrita do dono | Diferença real contra paper medida em 50 ou mais operações (critério do roadmap original) |

A expiração fixa automatizada continua sujeita à ADR-0015 (termos da corretora, risco à conta, autorização). A extensão continua "só desenha".

---

## R8 · Agentes com métrica (M)

| Tarefa | Critério |
|---|---|
| Gabarito de notícias de 48 para 300 ou mais itens; medir o leitor por campo | Exatidão por campo publicada |
| Relatório da manhã e explicações: a LLM redige, o código confere cada número citado | Zero números sem fonte em uma amostra auditada |
| Pesquisador (E9 generativo): taxa de promissoras por braço, custo de CPU, duplicatas | Painel mensal |
| LangGraph **só se** um fluxo exigir estado, retomada e mais de 3 passos | ADR nova antes de adotar |

---

## RC · Consolidação (contínua, em paralelo)

| Item | Ação |
|---|---|
| Atalhos (`ao_vivo.py`, `liquidacao.py`, `conectores/*`) | Remover |
| Três E9 (`aprendizado.py`, `e9/`, `core/pesquisa/`) | Uma fila de hipóteses e um registro |
| Fimathe em cinco arquivos | Um módulo de estratégia, um adaptador de laboratório; o serviço e a carteira próprios saem quando o livro-razão único existir |
| Holm duplicado | Uma implementação em `validacao.py` |
| `estudo/velas.py` | Arquivar se não houver uso |
| Bot TS legado (`src/`, `workers/bot/`) | Só correções (regra existente) |

---

## Estimativa agregada

| Etapa | Tamanho | Pode começar quando |
|---|---|---|
| R0 | P | Agora |
| R1 | M | Depois da R0 |
| R2 | M | Depois da R0 (melhor depois da R1) |
| R3 | M | Depois da R2 |
| R4 | G | Itens 1 e 2 depois da R3; o restante em paralelo |
| R5 | M | Depois da R3 e com um candidato da R4 |
| R6 | P/M | Depois da R5 |
| R7 | M | Depois da R6, com evidência e aprovação |
| R8 | M | Em paralelo, a partir da R2 |

## Decisões pendentes do dono

1. `janela_calendario_min`: obrigatória para todos os mercados ou só para Forex?
2. Limites de risco do paper por mercado.
3. Fonte de XAU ao vivo.
4. Data de início do holdout prospectivo e o orçamento mensal de tentativas do E9 generativo (vira a régua v2).
5. Aprovar a redução da confluência de 42 estratégias para poucas, e o desligamento das demais para a sombra.
