# MNEME: revisão da arquitetura

Revisão de 10/12/2026. O diagnóstico está em [MNEME_CURRENT_STATE.md](MNEME_CURRENT_STATE.md), e as decisões em [MNEME_DECISIONS.md](MNEME_DECISIONS.md). Subordinado ao [Product Charter](../PRODUCT_CHARTER.md).

**Sobre o escopo.** O pedido desta revisão lista BTC, ETH, SOL, EUR/USD, USD/JPY e XAU/USD. O Charter também inclui expiração fixa (estilo Quotex), Solana/Jupiter e outros pares. Nada disso sai do escopo aqui. Apenas a **ordem** de prioridade muda, pela disponibilidade de dados e pela possibilidade de validar.

---

## 1. Veredito

O princípio arquitetural está certo e já está codificado: **"a LLM interpreta, o ML estima, o quantitativo mede e o código determinístico decide, protege e executa"**. O motor não chama a LLM. Só o Risk Engine emite a `Aprovacao`. O executor recusa qualquer outra origem, e todo sinal é apurado, inclusive os que não foram operados.

**Não reescreva.** Os problemas não estão na forma da arquitetura. Estão em quatro pontos:

1. **O motor mede a coisa errada para alguns mercados.** Forex é medido como opção binária, e o ouro, por um token cripto.
2. **A decisão usa evidência pontual e escolhida entre muitas candidatas**, sem limite inferior e sem correção.
3. **O ativo mais forte, a previsão de volatilidade, não chega à decisão nem ao risco.**
4. **A pesquisa se espalhou em três ciclos E9 e cinco carteiras**, e a área de validação foi consumida. O processo de prova perdeu limpeza.

---

## 2. Os domínios pedidos contra o código

| Domínio | Onde vive hoje | Acomoda o pedido? | O que falta |
|---|---|---|---|
| **A. Market Data** | `dados/` (Parquet por dia, `recebido_em`, troca atômica) | **Sim.** O armazém *point-in-time* é bom | Catálogo de instrumentos; BID **e** ASK em Forex; fonte real de XAU; métricas de qualidade por fonte (lacunas, atraso, desvio entre fontes); separar dados centralizados (cripto, com volume e agressão reais) de dados descentralizados (FX e XAU, só cotação de um formador de preço) |
| **B. Market Intelligence** | `indicadores.py`, `leitura.py`, `desenho.py`, `metodologias.py`, `fluxo.py`, `noticias.py`, `corvo/` | **Sim** | Regime como componente próprio (hoje é uma função em `avaliacao.py`); atributos de fluxo a partir do livro e dos trades acumulados; notícias com "expectativa → fato → surpresa → reação" (o calendário já tem os três primeiros) |
| **C. Prediction** | `laboratorio/previsao.py`, `previsor.py`, `motor/treino.py` | **Parcialmente** | Um alvo por previsão (direção, volatilidade, triple-barrier, P(líquido > custo)) com contrato comum; calibração; incerteza; drift; retreino agendado |
| **D. Quant Research** | `laboratorio/`, `e9/`, `core/pesquisa/` | **Sim, com sobra de ferramentas** | Um registro e uma fila de hipóteses; holdout prospectivo novo; manifesto de experimento (dados, código, régua, custos) |
| **E. Strategy** | `setups/`, `estrategias/`, `laboratorio/confluencia.py` | **Fraco** | Interface única de estratégia (`intencao(ctx) -> Intencao | None`). Hoje a Fimathe, o seguir traders e a confluência têm cada um o próprio ciclo e a própria carteira |
| **F. Decision & Risk** | `motor/decisao.py`, `motor/risco.py` | **Sim no desenho, raso no conteúdo** | Limite inferior da expectativa; exposição por ativo, moeda e cluster correlacionado; tamanho por volatilidade; custo medido |
| **G. Execution** | `motor/execucao.py`, `motor/diario.py`, `*/liquidacao.py` | **Sim.** O contrato compartilhado entre backtest e paper existe | Adaptador por corretora (testnet primeiro), reconciliação, estados da ordem; apurar a expiração fixa no preço da plataforma |
| **H. Agents** | `quadro/` (especialistas e coordenador em código), `e9/propositor.py`, `core/pesquisa/gerador.py`, `analista.py` | **Sim, sem LangGraph** | Métricas por papel; orçamento de tentativas; nenhuma promoção automática (a régua já exige o dono) |

---

## 3. Pontos fortes a preservar

1. **Laboratório honesto** (`laboratorio/validacao.py`, `avaliacao.py`, `backtest.py`): entrada na abertura seguinte, stop primeiro em vela ambígua, gap executado na abertura, uma aposta por vez, placebo, `olha_o_futuro`, Holm, DSR, PBO e corte só com o passado.
2. **Liquidação compartilhada** entre laboratório, backtest, motor e simulado (`digitais/liquidacao.py`, `mercados/liquidacao.py`). Essa é a base para o backtest e a produção não divergirem.
3. **Capacidade do risco por token** (`_SO_O_RISCO_CRIA`). É simples, testável e impede atalhos.
4. **Diário com sombra:** toda decisão é registrada e apurada, e um sinal ruim não some do placar.
5. **Régua travada por hash** (`e9/regua.py`): o critério de aprovação não muda sem uma nova versão aprovada pelo dono.
6. **Dados com hora de chegada** e calendário versionado.
7. **Sandbox do E9 generativo**, com AST permitido, container sem rede e checagem de futuro por prefixos.
8. **Quadro de evidências em sombra:** é a forma certa de introduzir "agentes" sem colocá-los no caminho da ordem.
9. **Monólito modular em Python, Docker Compose e custo zero** (ADRs 0001, 0012 e 0013). Combina com a escala real do sistema.

---

## 4. Problemas, por gravidade

### Críticos (invalidam medições ou decisões)

| # | Problema | Onde | Consequência |
|---|---|---|---|
| C1 | O risco exige `janela_calendario_min`, e testes e configuração não foram atualizados | `motor/modalidades.Limites`, `motor/risco.avaliar` | Com a configuração antiga, o motor recusa tudo. A `main` está vermelha (13 + 2 testes) |
| C2 | **Forex medido como expiração fixa com payout de 85%** | `motor/sombra_forex.py` (`P0 = 1/1.85`), `aprendizado.PAYOUT`, `MINUTOS_POR_PAR` | O "acerto" do Forex não diz nada sobre o P&L de Forex à vista com spread. `laboratorio/forex.py` (BID/ASK) existe e está desligado |
| C3 | A decisão opera quando a `expectativa > 0` **pontual**, entre 42 estratégias | `motor/decisao.decidir_operacao`, `motor/treino.py` | Maldição do vencedor: as estratégias "positivas" tendem a ser as que tiveram sorte no desenvolvimento |
| C4 | Validação consumida | `SELADO_DESDE`, janela de confirmação reutilizada, pesos treinados até 31/07 | Hoje não existe um período limpo para confirmar os candidatos atuais. Só a coleta prospectiva é limpa |
| C5 | XAU no motor via PAXG | `dados/forex_ao_vivo.py` | Instrumento, horário e liquidez diferentes. Qualquer medição do "ouro" no motor é de outro ativo |

### Altos (limitam o produto)

| # | Problema | Consequência |
|---|---|---|
| A1 | A volatilidade prevista não chega ao risco nem à decisão | O melhor sinal do sistema fica sem uso |
| A2 | O risco não agrega exposição | BTC, ETH e SOL (correlação alta) e várias estratégias no mesmo ativo podem abrir juntas |
| A3 | Sem retreino nem monitor de drift | O modelo envelhece sem alarme |
| A4 | O E9 generativo pesquisa em laço, na mesma janela, com retorno dos melhores resultados | *Data snooping* adaptativo. O número efetivo de testes é muito maior que a família de confirmação usada no Holm |
| A5 | Payout e custo supostos | A expectativa calculada é hipótese, não medida |
| A6 | A apuração da expiração fixa não usa o preço da corretora | A diferença entre a referência e a plataforma (especialmente no OTC) não é medida |

### Médios (custo de manutenção)

- Cinco a seis carteiras simuladas, três E9, cinco arquivos da Fimathe e listas de pares divergentes.
- Documentação que anuncia uma stack inexistente. Isso cria expectativas e confunde IAs que leem o README.
- CI que não impede a `main` vermelha.

---

## 5. Arquitetura-alvo (evolução, sem reescrita)

```mermaid
flowchart LR
  subgraph Dados
    INS[Catálogo de instrumentos] --> COL[Coletores]
    COL --> PIT[(Parquet point-in-time)]
    COL --> QUAL[Qualidade por fonte]
  end
  subgraph Inteligencia
    PIT --> FEAT[Atributos por família]
    PIT --> REG[Regime]
    NEWS[Notícias e calendário] --> CTX[(Contexto com validade)]
    LLM[LLM: leitura e hipóteses] -.assíncrono.-> CTX
  end
  subgraph Previsao
    FEAT --> P1[Volatilidade]
    FEAT --> P2[Direção calibrada]
    FEAT --> P3[Triple-barrier / P líquido > custo]
    REG --> P1 & P2 & P3
  end
  subgraph Estrategias
    P1 & P2 & P3 & CTX --> S[Estratégias: intencao ctx]
  end
  S --> DEC[Decisão: limite inferior da expectativa]
  DEC --> RISK{Risco: carteira, vol, correlação}
  RISK --> POL1[Política de sinais]
  RISK --> POL2[Política autônoma]
  POL1 --> TG[Telegram / extensão / site]
  POL2 --> EXE[Execução: backtest = paper = real]
  EXE & TG --> LEDGER[(Livro-razão único)]
  LEDGER --> LAB[Laboratório e E9]
  LAB -->|promoção pelo dono| S
```

### Contratos novos, pequenos e em `dataclass`

| Contrato | Campos essenciais | Substitui |
|---|---|---|
| `Instrumento` | símbolo, classe (`cripto_cex`, `fx_otc`, `metal_otc`, `dex`, `digital`), fonte, tem volume real, pip, sessão, custo por venue (medido ou hipótese) | As cinco listas de pares |
| `Previsao` | alvo, horizonte, valor, calibrada (bool), intervalo, versão do modelo, `conhecido_em` | Saídas ad hoc do `previsor` e do motor |
| `Intencao` | estratégia, instrumento, lado, horizonte ou barreiras, evidência (ponteiros para previsões), expectativa com limite inferior | `Decisao` (estende) |
| `PoliticaExecucao` | modalidade (fixa ou com stop), entrada (abertura seguinte + atraso), saída, custo | Parâmetros espalhados entre `treino` e `ciclo` |
| `Operacao` (livro-razão) | carteira, origem (backtest, paper, sombra, real), chave idempotente, preços, custos, P&L em R e em moeda | `diario`, `sombra_forex`, `carteira_*` e `digitais/banco` |

**Sinais e operação autônoma compartilham** instrumento, previsão, intenção, risco e livro-razão. Eles **diferem só na política**. O sinal pode publicar uma intenção com evidência mais baixa, marcada como "em validação". A operação autônoma exige a promoção.

---

## 6. Avaliação da stack

| Tecnologia | Hoje | Recomendação | Motivo |
|---|---|---|---|
| Python, pandas, NumPy, scikit-learn, LightGBM, XGBoost, SciPy | Em uso | **Manter** | Bastam. A logística empatou com as árvores: não há pressão por modelos mais pesados |
| Parquet | Em uso | **Manter** | Funciona, com 152 MB para cerca de 3 milhões de velas (doc) |
| DuckDB | Não usado (doc diz "adotar") | **Adotar só para pesquisa ad hoc**, como dependência de dev | Consulta SQL sobre Parquet sem carregar tudo. Não entra no caminho do motor |
| Polars | Não usado | **Não adotar agora** | Duas APIs de DataFrame dobram a manutenção. Só com um gargalo medido |
| SQLite (WAL) | Em uso | **Manter** para o operacional | Processo único por banco. Postgres só quando houver mais de um escritor concorrente ou acesso remoto. Ver Decisões |
| PostgreSQL e pgvector | Não usado (doc diz "adotar") | **Adiar e retirar do README** | 1.002 documentos no RAG cabem em SQLite com fastembed. Postgres na A1 custa memória |
| Statsmodels | Não usado | **Adotar** | Erros HAC (Newey-West) para regressões de retorno sobreposto, HAR-RV e testes de quebra estrutural |
| hmmlearn ou sklearn `GaussianMixture` | Não usado | **Experimental** | Para comparar com a regra de regime atual. Só fica se melhorar uma métrica de estratégia fora da amostra |
| MLflow | Não usado | **Não adotar** | O `registro.jsonl`, a régua por hash e os manifestos já cobrem a rastreabilidade. Basta formalizar um manifesto por experimento |
| VectorBT | Não usado | **Não adotar** | Licença com Commons Clause (`TECH_STACK.md`), e o backtest próprio já tem as regras de custo, atraso e ambiguidade que importam |
| LEAN | Não usado | **Não adotar** | C#, pesado para a A1, duplicaria o motor. O valor dele (modelos de corretora) não cobre a expiração fixa e exige integrar os dados do MNEME |
| FastAPI | Não usado | **Só quando houver cliente** | Hoje o serviço `sinais` atende a extensão. Se o site precisar ler o motor, FastAPI é a opção leve |
| Next.js | Não usado (site estático no Pages) | **Não adotar agora** | O painel atual atende. Trocar o framework não melhora a vantagem estatística |
| LangGraph | Não usado (doc diz "adotar") | **Retirar do plano até haver um fluxo com mais de 3 passos e retomada** | Os papéis da LLM hoje são chamadas únicas em lote |
| Pydantic | Não usado | **Só nas bordas** (webhook do TradingView, configuração da tela) | Os `dataclass(frozen)` internos funcionam e são testados |
| Rust | | **Não** | Não há gargalo medido. O motor decide em segundos e o horizonte é de minutos |

---

## 7. Agentes: o mínimo que funciona

| Papel | Implementação recomendada | Entrada | Saída | Métrica |
|---|---|---|---|---|
| News Analyst | `analista.py` e `leitor.py` (já existem) | Notícia normalizada | Evento estruturado (tipo, entidades, direção esperada, confiança) | Exatidão em um gabarito rotulado (hoje 48 itens: ampliar para 300 ou mais) |
| Market Analyst | **Código** (quadro: `technical`, `market_intel`) e a LLM só para explicar | Contexto do quadro | Texto explicativo | Fidelidade: a explicação cita só evidências presentes |
| Research Agent | `core/pesquisa/gerador.py` | Resumo do arquivo | Hipótese **com mecanismo** e código | Fração que passa na exploração, **com orçamento** |
| Quant Analyst / Statistical Reviewer | **Código** (régua, Holm, DSR, PBO, checklists da skill `mneme-auditoria-backtest`), com a LLM opcional para comentar | Resultado do experimento | Lista de falhas | Não aprova nada |
| Strategy Analyst | **Código**: placar pareado (`e9/placar.py`) | Livro-razão | Ranking com intervalo | |
| Report Agent | `manha.py` e a LLM para a redação | Placar e eventos | Relatório | Sem números inventados: tudo é conferido com a fonte |

Nenhum agente aprova estratégia. **A promoção é sempre: régua, depois holdout prospectivo, depois o dono** (ADR-0011 e `Regua.promocao_e_rollback = "dono"`).

---

## 8. O que remover ou congelar

| Item | Ação | Justificativa |
|---|---|---|
| Atalhos de compatibilidade (`ao_vivo.py`, `liquidacao.py`, `conectores/*`) | Remover | Sem função |
| PAXG como XAU no motor | Remover da decisão (manter só como atributo cripto, se medido) | Outro instrumento |
| Expiração fixa de 85% para avaliar Forex | Substituir pelo backtest BID/ASK (`laboratorio/forex.py`) | Modalidade errada |
| Fibonacci, FVG, Order Block e Ichimoku como **atributos preditivos** | Congelar a expansão; manter no `desenho.py` para explicar e para o gráfico | Não acrescentaram informação medida |
| Votação simples entre técnicas | Já descartada; manter descartada | 48% a 49% |
| Stack anunciada e não usada | Tirar do README e manter no TECH_STACK como "não adotado ainda" | Honestidade documental |
| Scan de engolfo (extensão) como produto de sinal | Congelar a evolução; manter como ferramenta manual de captura de dados demo | O engolfo isolado é aleatório nos dados de referência. OTC é preço sintético da plataforma |
