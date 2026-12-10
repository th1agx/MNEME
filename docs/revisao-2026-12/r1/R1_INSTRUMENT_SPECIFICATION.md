# R1 — Especificação dos instrumentos

Auditoria de 10/12/2026, feita no código (commit `337d4ca`). As seções 1 a 4 descrevem o que existe. As seções 5 e 6 trazem a proposta, que **não foi implementada**.

## 1. Como os instrumentos são representados hoje

Não existe um catálogo de instrumentos. Cada módulo guarda o que precisa em dicionários próprios:

| Onde | O que guarda |
|---|---|
| `robo/operacao.exemplo.json` → `motor/modalidades.py` (`Estrategia.mercado`, `Estrategia.ativo`) | Mercado (`cripto`, `forex`, `ouro`) e o nome do ativo |
| `forex.py` (`PARES_MONITORADOS`, `moedas_do_par`) | Quais pares de Forex têm calendário |
| `motor/ciclo.py` (linha 35) | Moedas e temas de notícia por ativo, inclusive `"XAUUSD": ("OURO", "USD", "JUROS_EUA")` |
| `motor/pine.py` (`ATIVOS`) | Mercado por ativo, para o script do TradingView |
| `motor/conhecimento.py` | Termos de busca no RAG por ativo |
| `dados/dukascopy.py` (`ESCALAS`) | Divisor de preço por par (`1e5`, `1e3`) |
| `dados/forex_ao_vivo.py` (`MOEDAS`, `PROXY_OURO`) | Símbolo do Yahoo por par; `XAUUSD` → `PAXGUSDT` |
| `digitais/plataformas.py` (`REFERENCIA`) | Ativo da plataforma de expiração fixa → série do armazém (`BTCUSD` → `BTCUSDT`) |
| `quadro/esquema.py` (`LOCAL_POR_MERCADO`) | Fonte e tipo por mercado (`forex: ("dukascopy", "spot")`) |
| `estrategias/fimathe.py` (`RegraFimathe`) | Contrato, lote mínimo e máximo, passo, spread, slippage, comissão, pip (só para a Fimathe, vindos da tela) |
| `e9/variantes.py` (`REGISTRO["ativos"]`) | Lista própria de ativos |
| `vault.py` (`ATIVO_MERCADO`) | Nome do mercado para as notas |

São pelo menos dez listas, com conteúdos diferentes. Exemplo: `GBPUSD` está no coletor, no E9, no Pine e no Vault, mas não em `PARES_MONITORADOS` nem no `operacao.exemplo.json`.

## 2. Ficha atual por instrumento

| Atributo | BTC | ETH | SOL | EUR/USD | USD/JPY | EUR/GBP | EUR/JPY | XAU/USD |
|---|---|---|---|---|---|---|---|---|
| Chave no armazém | `BTCUSDT` | `ETHUSDT` | `SOLUSDT` | `EURUSD` | `USDJPY` | `EURGBP` | `EURJPY` | `XAUUSD` |
| Classe declarada | `cripto` | `cripto` | `cripto` | `forex` | `forex` | `forex` | `forex` | `ouro` |
| Tipo efetivo do dado | Spot Binance | Spot Binance | Spot Binance | Indicativo Yahoo (ao vivo); BID Dukascopy (histórico) | Idem | Idem | Idem | **Token PAXG** (ao vivo); BID à vista Dukascopy (histórico); CFD/spot OANDA via TradingView (só Fimathe) |
| Moeda de cotação | USDT (tratado como USD) | USDT | USDT | USD | JPY | GBP | JPY | USD (PAXG: USDT) |
| Precisão | Não declarada | Não declarada | Não declarada | Implícita `1e-5` (Dukascopy) | Implícita `1e-3` | Implícita `1e-5` | Implícita `1e-3` | Implícita `1e-3` (Dukascopy); PAXG: tick da Binance |
| Lote mínimo, unidade | Não modelados (o motor usa fração da banca) | Idem | Idem | Não modelado no motor; `unidades=1000` em `laboratorio/forex.medir` | Idem | Idem | Idem | Só na Fimathe (`contract_size`, `min_lots`, `lot_step`) |
| Volume | Base e cotação reais | Idem | Idem | Ticks (histórico), 0 (ao vivo) | Idem | Idem | Idem | Ticks (histórico), volume do token (ao vivo), nenhum (TradingView) |
| Fuso | UTC | UTC | UTC | UTC | UTC | UTC | UTC | UTC |
| Sessão | 24 x 7 (não declarada) | Idem | Idem | Não modelada; lacunas de fim de semana ficam no dado | Idem | Idem | Idem | `ouro_aberto` (horário de inverno fixo, ver Q4 da auditoria de qualidade) |
| Calendário econômico | Não | Não | Não | Sim (EUR, USD) | Sim (USD, JPY) | Sim (EUR, GBP) | Sim (EUR, JPY) | **Não** (só temas de notícia) |
| Modalidades no exemplo | Expiração fixa (payout 0,85) e posição com stop (`custo_bps` 20, só compra) | Idem | Idem | **Só expiração fixa** (payout 0,85) | Idem | Idem | Idem | Expiração fixa e posição com stop (`custo_bps` 3, vende) |

## 3. Ativos diferentes tratados como iguais

| Tratados como iguais | Onde | Por que não são |
|---|---|---|
| `PAXGUSDT` e XAU/USD | `forex_ao_vivo._ouro` grava PAXG com a chave `XAUUSD` | Token ERC-20 negociado 24 x 7 em uma corretora de cripto, com prêmio ou desconto, liquidez própria e cotação em USDT |
| Dukascopy BID e Yahoo | Mesma chave para Forex | Lados de cotação diferentes; Yahoo não declara qual é |
| Dukascopy XAU/USD e OANDA XAU/USD | `XAUUSD` (motor) e `OANDA_XAUUSD` (Fimathe) | Fornecedores diferentes; spreads e horários de pausa podem diferir. Aqui não há mistura, mas não há conciliação |
| USDT e USD | Todo o cripto | Diferença normalmente pequena, mas não é zero em estresse |
| `BTCUSD` da plataforma de expiração fixa e `BTCUSDT` Binance | `digitais/plataformas.REFERENCIA` | A plataforma tem cotação própria; o código já declara isso como aproximação e mede pela conciliação |
| Spot e perpétuo | `binance_fluxo` lê funding e open interest do perpétuo como atributo do spot | Correto como atributo; não seria correto como preço de execução (não é usado assim) |

## 4. Ouro: o uso do PAXG

### Onde aparece

| Arquivo | Uso |
|---|---|
| `dados/forex_ao_vivo.py` | `OURO, PROXY_OURO = "XAUUSD", "PAXGUSDT"`; `_ouro` busca na Binance, filtra por `ouro_aberto` e grava como `XAUUSD` com `origem = "binance:PAXGUSDT"` |
| `vault.py` (linha 668) | Texto explicando a aproximação |
| `README.md` | Aviso adicionado na R0 |

### Quem depende do `XAUUSD` do armazém (e, portanto, do PAXG ao vivo)

| Consumidor | Dependência |
|---|---|
| `motor/ciclo.py` | Decide e liquida o mercado `ouro` |
| `motor/treino.py` | Treina com o histórico Dukascopy da mesma chave |
| `e9/variantes.py` | `XAUUSD` está na lista de ativos |
| `digitais/plataformas.py` | Referência de `XAUUSD` das plataformas de expiração fixa |
| `quadro` (especialistas) | Lê o armazém por ativo |
| `motor/pine.py`, `motor/conhecimento.py`, `noticias.py` | Só o nome; não leem preço |

A carteira Fimathe **não** depende do PAXG: lê `velas_5m/OANDA_XAUUSD`.

### Como substituir sem quebrar os contratos

O contrato que os consumidores usam é `ArmazemVelas.ler("XAUUSD", ...)`, que devolve as colunas de `velas.COLUNAS`. A troca pode ser feita sem mudar nenhum consumidor:

1. **Separar o PAXG.** Gravar o token com a chave honesta `PAXGUSDT` (instrumento próprio, mercado cripto). Ele continua útil como atributo de "ouro 24 x 7".
2. **Reservar `XAUUSD` para ouro à vista de verdade**, com fonte e lado declarados no catálogo (seção 5).
3. **Escolher a fonte ao vivo** (ver `R1_PROVIDER_EVALUATION.md`): as opções gratuitas viáveis são Dukascopy com atraso, OANDA em conta demo e o webhook do TradingView já existente.
4. **Tratar as velas PAXG já gravadas como `XAUUSD`.** Não apagar. Mover para `PAXGUSDT` (ou deixar e filtrar por `origem`) com um script de migração reversível, testado em cópia.
5. **Retreinar e remedir** o mercado `ouro` depois da troca. Resultados anteriores do motor em ouro ficam marcados como "medidos em PAXG".

Enquanto não houver fonte de XAU/USD ao vivo, o mercado `ouro` do motor deve ficar em sombra, com o motivo "sem fonte de XAU/USD". Isso é uma decisão do dono (`R1_DECISIONS.md`, D2).

## 5. Forex: quem usa payout e quem usa preço

| Módulo | Como apura | Fonte de preço | Custo |
|---|---|---|---|
| `motor/modalidades.liquidar_fixa` (Forex no `operacao.exemplo.json`) | **Payout** (0,85): ganha ou perde pela direção entre abertura e expiração | Yahoo ao vivo; Dukascopy no treino | Nenhum (payout é o custo) |
| `motor/sombra_forex.py` | **Payout** (`P0 = 1/1.85`, `liquidar_fixa`) | Yahoo (M1 e H1) | Nenhum |
| `e9/variantes.py` | **Payout** (`payout_principal` 0,85) | Mistura do armazém | Nenhum |
| `carteira_tecnicas.py` | **Payout** 0,85 | Binance (só cripto, pelos pares padrão) | Nenhum |
| `digitais/*` | **Payout** da plataforma (capturado ou configurado) | Referência do armazém, conferida pela conciliação | Nenhum |
| `motor/modalidades.liquidar_stop` (`com_stop`) | **Preço**: stop, alvo e tempo (`mercados/liquidacao.liquidar_posicao`) | Velas de 1 min, um só preço | `custo_bps` fixo, hipótese. **Nenhuma estratégia Forex usa `com_stop` no exemplo** |
| `laboratorio/forex.py` | **Preço com BID e ASK**: compra no ASK, sai no BID | Nenhuma fonte de ASK no repositório | Spread observado + `custo_extra_pips` (0,5 hipotético) |
| `laboratorio/backtest.py` (`CustoSpot`) | Preço | Velas de 1 min | Taxa e slippage por ponta (cripto) |
| `estrategias/fimathe.py` | Preço, lotes, contrato | OANDA via TradingView (M5) | Spread, slippage e comissão por lote, vindos da tela |

**Conclusão:** expiração fixa em Forex é uma modalidade legítima do produto (Charter, estilo Quotex) e deve continuar. O que falta é a outra modalidade do Charter para Forex, **compra e venda com stop, alvo e tamanho de posição**: ela só existe no laboratório (`laboratorio/forex.py`, sem dados de ASK) e na Fimathe (só ouro). O motor não tem uma estratégia Forex com preço executável.

Diferenças de preço entre os módulos:

- Todos usam a **abertura** da vela seguinte como entrada e o **fechamento** da vela de expiração como saída (`digitais/liquidacao.py`, `mercados/liquidacao.py`).
- Nenhum usa preço médio. Dukascopy é BID. Yahoo não declara. Com expiração fixa, o lado importa pouco, desde que entrada e saída usem o mesmo; com posição, a diferença entre BID e ASK é o custo principal.

## 6. Contrato recomendado

Reutiliza as estruturas existentes. Nenhuma biblioteca nova.

### 6.1 `Instrumento` (novo, pequeno)

Um `@dataclass(frozen=True)` em `robo/mneme/instrumentos.py`, carregado de um `instrumentos.json` versionado (dado de referência público, sem segredo):

| Campo | Exemplo `XAUUSD` | Exemplo `EURUSD` | Exemplo `BTCUSDT` |
|---|---|---|---|
| `id` (chave do armazém, não muda) | `XAUUSD` | `EURUSD` | `BTCUSDT` |
| `classe` | `metal` | `forex` | `cripto` |
| `tipo` | `spot_otc` | `spot_otc` | `spot` |
| `base`, `cotacao` | `XAU`, `USD` | `EUR`, `USD` | `BTC`, `USDT` |
| `tick` | 0.001 | 0.00001 | 0.01 |
| `pip` | 0.01 | 0.0001 | — |
| `unidade_volume` | `onça` | `unidade da base` | `BTC` |
| `lote` | `{ "contrato": 100, "minimo": 0.01, "passo": 0.01 }` (exemplo de corretora; vem da corretora escolhida) | `{ "contrato": 100000, ... }` | `{ "minimo": ..., "passo": ... }` da Binance |
| `sessao` | `metal_eua` (domingo 22/23 h a sexta 21/22 h UTC, com pausa diária, ciente do horário de verão) | `forex_24x5` | `24x7` |
| `moedas_calendario` | `["USD"]` | `["EUR", "USD"]` | `[]` |
| `fontes` | `{ "historico": {"provedor": "dukascopy", "lado": "bid+ask"}, "ao_vivo": {...} }` | Idem | `{ "binance": {"simbolo": "BTCUSDT", "lado": "ultimo"} }` |
| `aproximacoes` | `[]` (o PAXG vira instrumento próprio) | `[]` | `["USDT tratado como USD"]` |

`PARES_MONITORADOS`, `ESCALAS`, `MOEDAS`, `REFERENCIA`, `ATIVOS` do Pine e `LOCAL_POR_MERCADO` passam a ler do catálogo, um de cada vez, sem mudar o comportamento.

### 6.2 Vela (`velas.COLUNAS`, ampliado)

Manter todas as colunas atuais. Acrescentar:

| Coluna | Tipo | Regra |
|---|---|---|
| `lado` | `string` | `bid`, `ask`, `medio`, `ultimo` ou `indefinido` |
| `spread_medio` | `float64`, pode faltar | Só quando a fonte tem BID e ASK |

`origem` continua, e passa a ser validada contra `Instrumento.fontes`. Velas sem `lado` (todas as antigas) são lidas como `indefinido`, sem reescrever arquivos.

### 6.3 Cotação, livro e negócio

- `Quote` (BID, ASK, hora): só é preciso quando houver fonte ao vivo com os dois lados. Pode ser a vela com `lado` e `spread_medio`; não criar tabela nova antes disso.
- `OrderBook` e `Trade`: já existem como eventos (`ArmazemEventos`, tipos `livro` e `trades`). Não criar abstração nova; documentar o esquema.

### 6.4 Relatório de qualidade

Um JSON por fonte, instrumento e dia em `dados/mercado/qualidade/`, gerado pela coleta e pelo importador: velas esperadas pela sessão, recebidas, recusadas, lacunas fora de sessão, atraso médio e máximo, origem e lado. Detalhes em `R1_MARKET_DATA_ARCHITECTURE.md`.
