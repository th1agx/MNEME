# MNEME: estado real do sistema

**Revisão de 10/12/2026**, sobre o commit `acd4fc0` da `main`. O repositório tem 223 commits, de 27/10 a 10/12/2026. Este documento é subordinado ao [Product Charter](../PRODUCT_CHARTER.md).

**Escopo da revisão.** Fiz uma auditoria estática do código, dos testes e da documentação, e rodei a suíte Python localmente. Não acessei a Oracle A1, os bancos `dados/*.db`, o Parquet de mercado nem o Vault. Por isso, números de operação ao vivo citados aqui vêm da documentação do próprio repositório e estão marcados como **(doc)**.

**Skills usadas como referência:** `mneme-auditoria-backtest` e `doubt-driven-development`.

**Regra de leitura deste documento.** "Implementado" quer dizer que o código existe. "Funcional" quer dizer que roda e tem teste de ponta a ponta. "Validado quantitativamente" quer dizer que há evidência fora da amostra de que agrega valor. Nenhum componente do MNEME está hoje no último nível como fonte de vantagem operacional.

---

## 1. Resumo em dez linhas

1. **A infraestrutura de pesquisa é o ativo mais valioso do projeto.** O laboratório tem validação com purga e embargo, corte e calibração só com o passado, placebo, detector de "olha o futuro", Holm, Sharpe deflacionado (DSR), PBO e registro de toda tentativa. Está acima da média de projetos desse porte e deve ser preservado.
2. **Nenhuma estratégia tem vantagem demonstrada líquida de custos.** O melhor candidato é a reversão de curto prazo em ETH, "20% mais confiantes", com 57,19% no desenvolvimento. Ele depende de um payout suposto (85%) e da área selada, e essa área já foi exposta para a família Bollinger/reversão.
3. **O que os dados preveem bem é a volatilidade** (R² de 0,38 a 0,72). Esse resultado ainda não é usado pelo motor nem pelo risco.
4. **O motor (Decision → Risk → Signal → Execução paper → Diário) existe e roda** desde 06/11 (doc). A documentação de rastreabilidade ainda diz que ele "não existe".
5. **Regressão encontrada:** 13 testes do motor falham porque o Risk Engine passou a exigir `janela_calendario_min`. Com essa configuração ausente, ele recusa **toda** operação.
6. **Forex é avaliado como opção binária** (payout de 85%) na carteira sombra e no E9. Isso não mede a modalidade em que Forex seria operado (stop, alvo e spread).
7. **O ouro ao vivo é aproximado pelo PAXG da Binance**, que é outro instrumento, ou chega pelo webhook do TradingView (OANDA) só para a Fimathe.
8. **A stack anunciada não está no código:** PostgreSQL, pgvector, DuckDB, MLflow, LangGraph e Pydantic não são importados em nenhum módulo.
9. **Há cinco a seis registros de "carteira simulada" diferentes e três ciclos de aprendizado (E9)** que se sobrepõem.
10. **O risco é por estratégia, não por carteira.** Não há exposição agregada por ativo ou moeda, correlação nem dimensionamento por volatilidade.

---

## 2. Execução da suíte de testes

Rodei `uv run python -m pytest -q` em `robo/`, no Windows, com Python 3.12. O ambiente virtual ficou fora do repositório, porque o caminho longo do Windows corrompia a instalação.

| Resultado | Quantidade |
|---|---:|
| Passaram | 1.077 |
| Falharam | 28 |
| Pulados | 1 |

O README fala em 659 testes. A contagem está desatualizada: hoje são 1.106 coletados em Python.

| Falhas | Causa | Gravidade |
|---|---|---|
| 13 em `test_motor.py` | `Limites` ganhou o campo `janela_calendario_min` (commit `3260b19`, de 18/11/2026, da proteção Forex). O Risk Engine recusa quando qualquer limite está vazio (`limite sem valor`), e a fixture `LIMITES` dos testes não tem esse campo. **Se o `operacao.json` da A1 também não tiver o campo, o motor não opera nada e tudo vai para a sombra.** | **Alta**: confirmar na A1 |
| 2 em `test_quadro_risco.py` | Mesma causa, porque o quadro reutiliza o `avaliar` do risco | Alta, mesma raiz |
| 2 em `test_tradingview_xauusd.py` | A validação do lote não recusa ativo, intervalo ou OHLC incorretos (`DID NOT RAISE ValueError`) | Média: uma entrada malformada pode ser gravada |
| 1 em `test_fimathe.py` | O canal de abertura de Londres forma no horário errado (08:40 contra 08:25). Pode depender do fuso do sistema | Média: investigar se acontece também em Linux |
| 1 em `test_quadro_isolamento.py` | O `compose.yaml` não permite desligar o quadro por *profile*, ao contrário do que o teste espera | Baixa |
| 1 em `test_skills.py` | `ORIGEM.txt` não foi encontrado com o caminho longo do Windows | Ambiente local, não é defeito |
| 8 restantes | São variações paramétricas das falhas acima | |

**Conclusão:** a `main` está vermelha. O CI Python não bloqueia merges, e a Fase 0 do roadmap ("rodar testes Python no CI") não está cumprida de forma efetiva.

---

## 3. Estado por domínio

Legenda: ✅ funcional · 🟡 parcial · 👻 roda só em sombra, sem efeito · 🔌 implementado e desconectado · ❌ ausente · ⚠️ divergente da documentação.

### A. Market Data Engine (`robo/mneme/dados/`)

| Capacidade | Estado | Evidência e observação |
|---|---|---|
| Velas de 1 min BTC/ETH/SOL, histórico de 24 meses e ao vivo | ✅ | `binance.py`, `coleta.py` e `armazem.py`: Parquet por dia, troca atômica, `recebido_em` por linha |
| Validação de vela | ✅ | `velas.py`. Os indicadores são conferidos com o TA-Lib nos testes |
| Trades, livro, funding, OI e liquidações | 🟡 | `binance_fluxo.py` e `coleta_fluxo.py` coletam desde 05/11 (doc). Só funding vira atributo; o resto **não alimenta modelo** |
| Forex e ouro, histórico | 🟡 | `dukascopy.py` baixa **só BID**. Não há spread nem ASK. O volume é de ticks, e o delta é anulado de propósito, o que está correto e documentado |
| Forex ao vivo | 🟡 | `forex_ao_vivo.py` lê o Yahoo (sem volume e sem spread). Não há garantia de pontualidade nem termos de uso conferidos |
| XAU/USD ao vivo | ⚠️ | Usa o **PAXG/USDT** (token cripto, 24/7) como aproximação no motor. O OANDA:XAUUSD M5 chega pelo webhook do TradingView (`tradingview_xauusd.py`) e só serve à Fimathe |
| Calendário econômico (agenda, consenso, divulgado, surpresa) | ✅ | `calendario.py`, `resultados_macro.py` e `eventos.py`, versionados pela hora de chegada. O fuso foi corrigido (UTC-5 fixo) |
| BCB (PTAX, Copom) | 🔌 | `banco_central.py` coleta, mas nada consome |
| Notícias (Fed, ECB, BEA) e o gate Hugin | 🟡 | `noticias.py` e `corvo/gate.py`, com regras por regex e pesos chamados de "hipóteses a medir". O funcionamento no servidor não está confirmado (doc) |
| X (Twitter) | 🔌 | `social.py` fica desligado sem credencial |
| Solana on-chain e carteiras | 🟡 | `mercados/carteiras/` tem auditoria e hipóteses registradas. Não há coleta on-chain própria (usa o DexScreener) |
| Monitoramento de qualidade | 🟡 | Há batimento por serviço e health check no Compose. Não existe painel de lacunas ou atraso por fonte |
| Postgres e DuckDB | ⚠️ ❌ | Documentados como "adotar" e **inexistentes no código**. Tudo roda em SQLite e Parquet lido com pandas |

### B. Market Intelligence Engine

| Capacidade | Estado | Evidência |
|---|---|---|
| Indicadores (RSI, MACD, Bollinger, ATR, ADX, OBV, VWAP, médias) | ✅ | `indicadores.py`, com erro relativo máximo de 3e-8 contra o TA-Lib (doc) |
| Estrutura, S/R, rompimentos, padrões de vela | ✅ | `leitura.py` |
| Fibonacci, FVG, Order Block, Ichimoku, perfil de volume, varredura, Wyckoff spring | ✅ calculados / 🔌 sem valor medido | `desenho.py`, `metodologias.py` e `laboratorio/tecnicas.py`. **Não acrescentaram previsão** (AUC de 0,5341 com eles contra 0,5345 sem eles) |
| Order flow como atributo | 🔌 | `fluxo.py` existe, mas falta histórico. O livro tem cerca de 35 dias |
| Detecção de regime | 🟡 | `laboratorio/avaliacao.regimes` é uma **regra fixa**: tendência de 60 min combinada com o percentil de volatilidade. Não há HMM nem GMM. O modelo de "eficiência" mostrou quase nenhum sinal. O script da skill `regime-detection` é de terceiros e não está ligado ao robô |
| Leitura de notícias por LLM | 🟡 | `analista.py` e `motor/leitor.py` usam o `qwen3:1.7b` (Ollama). O sentimento ficou melhor que a regra (75% contra 65%), mas a **extração de ativos foi pior** (28% contra 76%). Respondeu certo 0 de 8 perguntas técnicas (doc) |
| Efeito das notícias sobre a decisão | 👻 | `motor/conhecimento.efeito_do_contexto`: 63,0% com a notícia a favor contra 52,3% com a notícia contra. Os intervalos de 95% **se sobrepõem** (doc), então não há evidência |
| RAG (Biblioteca e Vault) | 🟡 | `biblioteca.py` usa SQLite com `fastembed`, **não pgvector**. A relevância é fraca (ETH 5 min trouxe a nota de ETH 15 min). Ele chega à decisão só como "contexto" gravado, sem peso |

### C. Prediction Engine

| Alvo | Estado | Resultado (fora da amostra, desenvolvimento) |
|---|---|---|
| Direção (logística, LightGBM, XGBoost) | 🟡 | AUC de 0,517 a 0,544. Os três modelos são equivalentes, e a logística empata ou vence. `previsor.py` grava previsões ao vivo sem operar |
| Direção, 20% mais confiantes | 🟡 candidato | ETH 15m 57,19% (n = 6.036), ETH 5m 56,21%, BTC 15m 56,19%. 91% dos sinais são reversão |
| Volatilidade | 🔌 | R² de 0,38 a 0,72, de 9% a 30% melhor que a referência. **Não é usada no motor** |
| Probabilidade de alvo antes do stop (triple-barrier) | 🟡 | A liquidação com barreiras existe (`mercados/liquidacao.py`), mas não há modelo dedicado a esse alvo |
| P(superar custos) | ❌ | Não existe como alvo |
| Incerteza (intervalos, conformal) | ❌ | Só há intervalo de Wilson e bootstrap por dias, no agregado |
| Calibração | 🟡 | `calibrar_com_passado` (isotônica) existe e o Brier é medido. O motor usa `forca = |p − 0,5|`, documentada como "não é probabilidade", o que está correto |
| Drift e mudança de distribuição | ❌ | Não há monitor. Os pesos do motor foram treinados até 31/07/2026 e não são retreinados automaticamente |

### D. Quantitative Research Engine (`robo/mneme/laboratorio/`, `e9/`, `core/pesquisa/`)

| Capacidade | Estado | Observação |
|---|---|---|
| Walk-forward com purga e embargo | ✅ | `validacao.dobras_walk_forward` com janela expansiva |
| Corte de confiança e calibração só com o passado | ✅ | `avaliacao.selecionar_com_passado`. Corrigiu um vazamento real: de 58,53% para 54,30% |
| Placebo, rótulo embaralhado, detector de futuro | ✅ | `backtest.placebo_direcao` e `backtest.olha_o_futuro` |
| Holm, DSR e PBO (CSCV) | ✅ | `validacao.py`. **O Holm está duplicado** em `e9/regua.py` |
| Registro de toda tentativa | ✅ | `laboratorio/registro.py`, `e9/hipoteses.jsonl` e `core/pesquisa/arquivo.py`: **três registros distintos** |
| Régua travada por hash | ✅ | `e9/regua.py` v1, aceita pelo dono em 08/11 |
| Área selada | ⚠️ | `SELADO_DESDE = 2026-08-01`. Foi **exposta** pelo teste visual no TradingView (Bollinger ETH 15m: 52,75% no selado contra 58,02% no desenvolvimento). Além disso, a janela de "confirmação" (02 a 07/2026) é reutilizada pelo C1, pelo E9 enumerativo, pelo E9 generativo e pelo **treino dos pesos do motor**, que vai até 31/07 |
| CPCV (validação cruzada combinatória purgada) | ❌ | A PBO usa CSCV sobre a matriz. Não há distribuição de caminhos |
| E9 generativo (a LLM escreve a estratégia) | 🟡 | `core/pesquisa/` roda de hora em hora (cron). A sandbox e a checagem de AST são boas. **Risco de *data snooping* adaptativo**: tentativas ilimitadas na mesma janela de 6 meses, com os melhores resultados devolvidos à LLM |
| Backtest de Forex com BID/ASK | 🔌 | `laboratorio/forex.py` existe com `RegraSaida` (ATR, trailing), mas **não está ligado** à sombra nem ao E9 |

### E. Strategy Engine

| Estratégia | Onde | Estado | Evidência |
|---|---|---|---|
| Confluência com pesos aprendidos (motor) | `laboratorio/confluencia.py` e `motor/` | 👻 e operando em paper | É uma logística sobre cerca de 28 técnicas binárias. O motor roda 42 combinações de ativo, candle, expiração e modalidade |
| 9 setups clássicos | `setups/__init__.py` | ❌ sem vantagem | 54 combinações, nenhuma aprovada. A reversão fica acima de 50%, mas abaixo do empate |
| Seguir traders (Solana) | `estrategias/seguir_traders.py` | 🟡 roda na A1 | Não há resultado agregado publicado no repositório. A medição do acerto tem viés de sobrevivência a corrigir (roadmap, Fase 2) |
| Fimathe (canais) XAUUSD M5 | 5 arquivos (ver §5) | 🟡 paper | Só testes sintéticos. "Não há resultado fora da amostra" (`docs/fimathe.md`) |
| Sombra Forex (baseline e filtro H1/EMA50) | `motor/sombra_forex.py` | 👻 | Mede Forex como **expiração fixa com payout de 85%** |
| Scan de engolfo e estudo OTC (extensão) | `extensao/` | 🟡 manual | O engolfo isolado ficou entre 49,4% e 50,0% nos dados da Binance. OTC é preço sintético da corretora |
| Carteira por técnica | `carteira_tecnicas.py` | 👻 | É o placar ao vivo por técnica |

### F. Decision and Risk Engine (`motor/decisao.py`, `motor/risco.py`)

| Verificação | Estado |
|---|---|
| Só o risco cria `Aprovacao` (token) e o executor recusa o resto | ✅ é um bom desenho |
| Sem martingale: tamanho fixo | ✅ |
| Kill switch (arquivo `PARAR`), limite diário, perdas seguidas, drawdown, dados velhos | ✅ |
| Vetos de calendário e multi-timeframe para Forex | ✅ |
| "Não operar" como decisão registrada (sombra) | ✅ todo sinal é apurado |
| Expectativa usando limite inferior, não estimativa pontual | ❌ opera se `expectativa > 0` pela média |
| Correção pelo número de estratégias ligadas | ❌ são 42 estratégias, e a melhor "positiva" é escolhida por acaso com alta chance |
| Exposição agregada por ativo, moeda e correlação | ❌ só `max_simultaneas_total` |
| Tamanho por volatilidade e risco em R | ❌ |
| Spread e slippage medidos | ❌ `custo_medido` e `payout_medido` são `False` por padrão |
| Limites decididos pelo dono | ❌ "Os valores atuais não foram decididos pelo dono" (ROADMAP). Uma meta diária de 20% não faz sentido |

### G. Execution Engine

| Verificação | Estado |
|---|---|
| Paper com a mesma liquidação do backtest | ✅ `digitais/liquidacao.py` e `mercados/liquidacao.py` são compartilhados entre laboratório e motor |
| Gap e stop ambíguo contados contra a estratégia | ✅ |
| Idempotência (chave por decisão) e reinício sem duplicar | ✅ por desenho. 🟡 o teste `test_reiniciar_nao_duplica` está vermelho pela regressão do risco |
| Executor real | ❌ por decisão (E10 bloqueado). Correto |
| Reconciliação, ordens parciais, desconexão | ❌ não se aplica ainda |
| Preço de apuração da expiração fixa | ⚠️ apura com o preço da Binance ou do Yahoo, **não com o da corretora** |

### H. Intelligence Agents

| Capacidade | Estado |
|---|---|
| Quadro de evidências (F1): especialistas `technical`, `quant`, `order_flow`, `market_intel`, `knowledge`, `risco` | 👻 roda em sombra, grava e não decide. Bom desenho |
| Coordenador em código | ✅ `quadro/coordenador.py`, sem LLM |
| LangGraph | ❌ (⚠️ citado no README) |
| Pesquisador LLM (E9 generativo) | 🟡 ver D |
| Propositor de hipóteses (dossiê, LLM, registro) | 🟡 `e9/propositor.py` |
| Relatório da manhã | ✅ `manha.py` |

---

## 4. Divergências entre documentação e código

| Documento | Afirma | Realidade |
|---|---|---|
| `README.md` (stack) | MLflow, LangGraph, PostgreSQL + pgvector, DuckDB | Nenhum deles é importado. RAG em SQLite com fastembed, registro em JSONL |
| `README.md` | "659 testes" | 1.106 em Python, com 28 falhando |
| `README.md` (diagrama) | "Agentes LangGraph sob demanda" | Não existem |
| `RASTREABILIDADE.md` (12/11) | Decision, Risk e Signal Engine "**não existe**"; paper trading "**não existe**" | O motor existe e roda desde 06/11 |
| `ROADMAP.md` | "Estado real em 07/11" | Ficou um mês sem atualização: não cita sombra Forex, Fimathe, quadro, E9 generativo nem extensão |
| `TECH_STACK.md` | Pydantic e Postgres "Adotar, Fase 1" | Contratos em `dataclass` e SQLite. A Fase 1 foi pulada sem registro de decisão |
| `AGENTS.md` | "Antes de cada commit, rode `bash scripts/sigilo.sh`" | O script **não está no repositório por decisão**: está no `.gitignore` desde o commit `3932dfc` (05/11/2026) e fica só na máquina do dono, porque lê os termos do `.env`. Colaboradores e o CI não conseguem rodar a varredura sem recebê-lo |
| `robo/LEIA-ME.md` | "Moedas (Yahoo) e ouro (PAXG...)" para o motor prever Forex e ouro | Está correto, mas o README fala em "Forex e ouro" sem mencionar a aproximação |

---

## 5. Duplicações e código obsoleto

| Item | Arquivos | Recomendação |
|---|---|---|
| Atalhos de compatibilidade | `ao_vivo.py`, `liquidacao.py`, `conectores/binance.py`, `conectores/solana.py` | Remover depois de conferir os imports |
| Fimathe em cinco lugares | `fimathe.py`, `estrategias/fimathe.py`, `laboratorio/fimathe.py`, `carteira_fimathe.py`, mais o serviço `fimathe` no Compose | Isolar como um plugin de estratégia (ver Decisões) |
| Carteiras simuladas | `carteira.py` (traders), `carteira_tecnicas.py`, `carteira_fimathe.py`, `motor/sombra_forex.py`, `motor/diario.py`, `digitais/banco.py`, mais o *paper training* no D1 (`functions/api/training*`) | Um único livro-razão de operações simuladas, com coluna `carteira` |
| Ciclos de aprendizado | `aprendizado.py` (E9 v1, enumeração), `e9/` (v2), `core/pesquisa/` (generativo) | Uma só fila de hipóteses e um só registro de tentativas |
| Listas de pares divergentes | `forex.PARES_MONITORADOS` (EURUSD, EURGBP, USDJPY, EURJPY), `sombra_forex.PARES` (EURUSD, GBPUSD, USDJPY), `aprendizado.PARES` (8 pares), `forex_ao_vivo` (inclui USDCAD), `motor/ciclo.ASSUNTOS` | Um catálogo de instrumentos único (símbolo, classe, fonte, custo, sessão, tamanho do pip) |
| Holm | `laboratorio/validacao.py` e `e9/regua.py` | Uma implementação |
| `estudo/velas.py` | Atributos do "primeiro estudo" | Sem uso no motor; verificar e arquivar |
| Bot TS legado | `src/`, `workers/bot/` | Já marcados como legado. Manter só correções |

---

## 6. O que tem teste, mas não tem evidência de validade

- **Confluência no motor:** os testes provam que o ciclo funciona, não que a estratégia ganha.
- **Fimathe:** os testes usam preços sintéticos, como o próprio documento admite.
- **Quadro de evidências:** reprodução bit a bit está testada, mas o poder preditivo de cada especialista não foi medido.
- **Gate de notícias:** os pesos por tema são "hipóteses a medir".
- **Pine (TradingView):** é gerado a partir dos pesos, mas o resultado visual no TradingView já mostrou degradação (52,75%).
- **Extensão (Scan):** a leitura por imagem não verifica período nem idade da cotação, como a própria extensão declara.

---

## 7. O que funciona só com dados simulados ou aproximados

| Item | Aproximação |
|---|---|
| Payout da expiração fixa | 85% suposto. A captura real (`digitais/captura.py`, "entrei + payout") existe, mas a amostra não está publicada |
| Preço da expiração fixa | Binance, Yahoo ou PAXG, e não a cotação da corretora |
| Custo spot e Forex | Valores de tabela (`custo_bps`), com `custo_medido=False` |
| XAU ao vivo no motor | PAXG |
| Volume e delta de Forex | Inexistentes; corretamente anulados |

---

## 8. Evidência quantitativa consolidada

| Nível | O que existe |
|---|---|
| Literatura | Referências citadas em `validacao.py` e na Biblioteca. Não foram conferidas em massa |
| Backtest no desenvolvimento (até 31/07/2026) | 54 setups e 756 técnicas: 4 passam o empate após correção, todas de reversão em ETH (Bollinger e RSI). As 54 combinações perdem em spot. Volatilidade prevista com R² de 0,38 a 0,72 |
| Confirmação (02 a 07/2026) | Contaminada para o motor, porque os pesos foram treinados até 31/07. O C1 tem lacre por impressão, e o resultado está no Vault (não inspecionado) |
| Área selada (desde 08/2026) | Exposta para Bollinger ETH 15m: 52,75% (n = 546), abaixo do empate de 54,05% |
| Paper ao vivo (motor) | Cerca de 200 operações em 2 dias, 62,2%, com pior sequência de 7 perdas (doc, 07/11). Amostra curta e preço de referência que não é o da corretora. Números posteriores não estão no repositório |
| Capital real | Nenhum. Correto |

**Diagnóstico quantitativo.** O sinal mais consistente é a reversão de curto prazo em cripto, com acerto de 54% a 57% em 5 a 15 minutos. Na expiração fixa, ele fica no limite do empate e depende do payout real. Em spot, ele é **menor que o custo**, que é de 20 a 24 bps por ida e volta na taxa de tabela. O segundo sinal robusto, a volatilidade, é **o mais forte e o menos explorado**.
