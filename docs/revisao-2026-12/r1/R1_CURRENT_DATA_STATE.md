# R1 — Estado real dos dados do MNEME

Auditoria de 10/12/2026, feita só no código do repositório (commit `337d4ca`). Nada foi verificado na A1: os dados em `robo/dados/` não estão no Git. Onde a resposta depende do servidor, a pendência está marcada como **[A1]**, com o comando de leitura correspondente na seção 6.

Legenda de situação:

| Marca | Significado |
|---|---|
| **Comprovado** | Implementado, coberto por testes e ligado a um serviço do `robo/compose.yaml` |
| **Não validado** | Implementado e testado, mas sem evidência de que roda ou de que os dados no servidor estão corretos |
| **Parcial** | Parte do caminho existe; falta coleta, consumidor ou validação |
| **Simulado** | Valor suposto, não medido |
| **Só documentado** | Aparece em documentação, não no código |
| **Não implementado** | Não existe |

## 1. Provedores e coletores

| # | Provedor | Módulo | Mercado | Instrumentos | Tempo | Tipo de dado | Frequência | Formato e local | Consumidores | Situação |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Binance Spot (REST e WebSocket públicos) | `dados/binance.py` (`FonteBinance`, `vela_do_stream`), `dados/coleta.py` (`Coletor`) | Cripto | `MNEME_PARES_VELAS`, padrão `BTCUSDT,ETHUSDT,SOLUSDT` | 1 min | OHLCV, volume em cotação, volume comprador, negócios | WebSocket a cada vela fechada; REST recupera lacunas em toda reconexão | Parquet `dados/mercado/velas_1m/<PAR>/<dia>.parquet`, `origem` = `ws` ou `rest` | Motor, previsor, carteira de técnicas, laboratório, quadro, E9, referência das digitais | **Comprovado** (serviço `coleta`). Estado ao vivo **[A1]** |
| 2 | Binance Vision (arquivos mensais) | `dados/binance.py` (`arquivo_mes`), `dados/__main__.py importar` | Cripto | Os mesmos | 1 min | OHLCV histórico | Manual | Mesmo Parquet, `origem` = `arquivo`, `recebido_em` vazio | Laboratório, treino do motor | **Comprovado** como importador manual. Período importado **[A1]** |
| 3 | Binance Spot e USDⓈ-M Futures (fluxo) | `dados/binance_fluxo.py`, `dados/coleta_fluxo.py` | Cripto | Os mesmos | Evento | `aggTrade`, livro `depth20@1000ms`, liquidações (`forceOrder`), funding, open interest | Contínuo; derivativos por REST | Parquet de eventos (`dados/eventos.py`, `ArmazemEventos`); retenção: livro 30 dias, trades 365 dias | Funding vai para o dataset de ML e o previsor (`laboratorio/dataset.py`); livro mede spread e slippage em `laboratorio/horizontes.py`. **Trades e liquidações não chegam a nenhum modelo** | **Comprovado** (serviço `fluxo`); uso parcial |
| 4 | Binance Spot `PAXGUSDT` | `dados/forex_ao_vivo.py` (`_ouro`) | "Ouro" | Gravado com a chave **`XAUUSD`** | 1 min | OHLCV do token PAXG | Ciclo a cada minuto, só no horário de `ouro_aberto` | Mesmo Parquet de `XAUUSD`, `origem` = `binance:PAXGUSDT` | Motor (mercado `ouro`), E9, referência das digitais | **Comprovado** como coleta; **aproximação**, não é XAU/USD |
| 5 | Yahoo Finance (gráfico público, não oficial) | `dados/forex_ao_vivo.py` (`velas_yahoo`, `_moeda`, `_h1`) | Forex | `EURUSD`, `EURGBP`, `USDJPY`, `EURJPY`, `GBPUSD`, `USDCAD` (1 min); `EURUSD`, `GBPUSD`, `USDJPY` (1 h) | 1 min e 1 h | OHLC sem volume (volume gravado como 0) | Janela de 30 min relida a cada minuto; H1 a cada hora | `velas_1m/<PAR>` e `velas_1h/<PAR>`, `origem` = `yahoo` ou `yahoo:1h` | Motor (Forex), carteiras sombra Forex (`motor/sombra_forex.py`), E9, quadro | **Não validado**: sem contrato de serviço, preço sem lado (BID, ASK ou médio não declarado pela fonte) |
| 6 | Dukascopy (datafeed público `.bi5`) | `dados/dukascopy.py` | Forex e ouro | Padrão `EURUSD,GBPUSD,USDJPY,XAUUSD`; escalas também para AUDUSD, NZDUSD, USDCAD, USDCHF, EURGBP, EURJPY, GBPJPY | 1 min | **Só BID** (`BID_candles_min_1.bi5`), volume de ticks | Manual | **Mesmo Parquet** dos itens 4 e 5, `origem` = `dukascopy` | Treino do motor (`motor/treino.py`), laboratório, referência das digitais | **Comprovado** como importador manual. Pares e período importados **[A1]** |
| 7 | TradingView `OANDA:XAUUSD` (alerta webhook) | `functions/api/market/tradingview.ts` (Pages + D1), `dados/tradingview_xauusd.py` | Ouro | `OANDA:XAUUSD` | 5 min | OHLC sem volume | Alerta a cada vela; o robô busca no Pages | Parquet `velas_5m/OANDA_XAUUSD/<dia>.parquet` (`ArmazemOanda5m`), separado do resto | **Só** a carteira Fimathe (`carteira_fimathe.py`) | **Parcial**: serviço no perfil `tradingview` (não sobe por padrão). O Pages só aceita velas dos últimos 15 min: lacuna não se recupera |
| 8 | MT5 (CSV exportado) | `fimathe.py` (`ler_csv`) | Ouro | XAUUSD | O da regra | OHLC | Manual | Arquivo enviado pela pessoa | Laboratório Fimathe (`laboratorio/fimathe.py`) | **Parcial**: só importação de arquivo; não há API |
| 9 | OANDA (API v20) | — | — | — | — | — | — | — | — | **Não implementado**. "OANDA" aparece só como símbolo do TradingView |
| 10 | Binance REST (robô antigo) | `mercados/adaptadores/binance.py` (`VelasBinance`) | Cripto | `cfg.pares_velas` | 1 min | OHLCV | Ciclo do robô de traders | **SQLite** `dados/mneme.db` | `ao_vivo.gravar_sinais` (setups antigos) | **Duplicado** do item 1, ativo se o serviço `traders` estiver de pé **[A1]** |
| 11 | DexScreener | `mercados/adaptadores/solana.py` (`MercadoSolana`) | Cripto Solana | Tokens dos traders seguidos | Instantâneo | Preço, liquidez | Ciclo do robô de traders | SQLite | Seguir traders (`ciclo.py`) | **Não validado**: o Charter diz que o robô de traders não roda no servidor, mas o serviço `traders` não tem perfil no compose **[A1]** |
| 12 | Jupiter | — | Solana | — | — | — | — | — | — | **Só documentado** (docstrings e Vault); nenhuma chamada à API |
| 13 | Fed (página do FOMC) e calendário semanal em XML | `dados/calendario.py` | Macro | Eventos com moeda e impacto | Evento | `ocorrido_em`, `recebido_em`, previsão, anterior | De hora em hora (previsor) | `ArmazemEventos` tipo `calendario` | Veto de calendário do Forex (`motor/ciclo.py`), atributos `e_` do dataset | **Comprovado** |
| 14 | Nasdaq (calendário econômico) | `dados/resultados_macro.py` | Macro EUA | Resultados, consenso, anterior | Evento | Idem, com surpresa calculada | Contínuo | `resultados_macro` | Dataset (`com_macro`), previsor | **Comprovado**. A fonte usa UTC-5 fixo, tratado em `DESLOCAMENTO_DA_FONTE` |
| 15 | Banco Central do Brasil | `dados/banco_central.py` | Macro BR | PTAX, Copom | Diário | Valor e título | Diário | Relatório da manhã | `manha.py` | **Comprovado**, só contexto |
| 16 | RSS de notícias | `noticias.py`, `noticias_corvo.py` | Externo | — | Evento | Título, resumo, `publicado_em`, `recebido_em` | Contínuo | `ArmazemEventos` tipo `noticias` | Leitor LLM (`motor/leitor.py`), atributos de notícia do previsor | **Comprovado**; o contexto só vai para o diário |
| 17 | X/Twitter | `social.py` | Externo | — | — | — | — | — | — | **Desligado** (sem credencial) |
| 18 | Quotex e IQ Option (captura pela extensão) | `extensao/`, `digitais/captura.py`, `digitais/conciliacao.py` | Expiração fixa | Ativos da plataforma, inclusive OTC | Instantâneo | Preço mostrado pela plataforma | Quando a extensão está aberta | SQLite das digitais | Conciliação com a referência | **Parcial**: depende do navegador do dono |

## 2. O mesmo nome, fontes diferentes

O armazém de velas (`ArmazemVelas`, `dados/armazem.py`) é indexado só pelo nome do par. O nome não diz a fonte, o lado da cotação nem o instrumento. Três chaves misturam séries diferentes:

| Chave | Histórico (até a importação) | Ao vivo (depois) | Mesma coisa? |
|---|---|---|---|
| `XAUUSD` | Dukascopy, ouro à vista, **BID** | Binance `PAXGUSDT`, token, último negócio | **Não**. Instrumentos diferentes, horários diferentes, prêmio ou desconto do token, liquidez de token |
| `EURUSD`, `GBPUSD`, `USDJPY` (e os outros, se importados) | Dukascopy, **BID** | Yahoo, lado não declarado | Mesmo par, **cotações diferentes**. A diferença de BID para médio é metade do spread, que é da ordem do sinal procurado em 1 a 15 min |
| `BTCUSDT`, `ETHUSDT`, `SOLUSDT` | Binance Vision | Binance WebSocket e REST | **Sim**: mesma fonte e mesmo instrumento |

`gravar` mantém a primeira versão de cada minuto (`drop_duplicates(keep="first")`). Se o histórico e o ao vivo se sobrepõem, a fonte que chegou antes vence, sem aviso. A coluna `origem` fica gravada em cada vela, mas **nenhum consumidor a lê**: motor, treino, previsor e E9 tratam a série como uma só.

## 3. Consumidores

| Consumidor | O que lê | Fonte efetiva | Observação |
|---|---|---|---|
| `motor/ciclo.py` (decisão ao vivo) | `ArmazemVelas.ler(ativo, como_de=agora)` | Binance (cripto); Yahoo (Forex); PAXG (ouro) | Liquida expiração fixa e posição com stop nessas mesmas velas |
| `motor/treino.py` (pesos do motor) | `armazem.ler(ativo)` até `SELADO_DESDE` | Binance Vision (cripto); **Dukascopy BID** (Forex e ouro, se importados) | Treino e uso ao vivo têm fontes diferentes em Forex e ouro |
| `motor/sombra_forex.py` | `velas_1h` e `velas_1m` | Yahoo | Mede com `liquidar_fixa` e payout (`P0 = 1/1.85`) |
| `previsor.py` | Velas, funding, calendário, resultados, notícias, com `como_de` | Binance e eventos | Só cripto (`MNEME_PARES_VELAS`) |
| `carteira_tecnicas.py` | Velas 1 min | Binance | Payout suposto de 0,85 |
| `laboratorio/*` | Armazém inteiro | Todas | Áreas selada e de busca separadas por `SELADO_DESDE` |
| `laboratorio/forex.py` (BID e ASK) | DataFrames passados por quem chama | **Nenhuma**: nenhum código fora de `tests/test_forex.py` o chama | Módulo órfão |
| `e9/variantes.py` | Diário do motor e velas | Mistura da seção 2 | Inclui `GBPUSD`, `USDCAD`, `XAUUSD`, com payout 0,85 |
| `digitais/*` | Referência do armazém (`plataformas.REFERENCIA`) | Mistura da seção 2 | O comentário diz "Dukascopy para moedas e ouro"; ao vivo é Yahoo e PAXG |
| `carteira_fimathe.py` | `velas_5m/OANDA_XAUUSD` | TradingView | Única parte do sistema com XAU/USD real ao vivo |
| `quadro/esquema.py` | `LOCAL_POR_MERCADO` | Rótulo `dukascopy` para Forex e ouro | O rótulo não corresponde à fonte ao vivo |

## 4. Coletas sem consumidor ou duplicadas

| Situação | Onde | Efeito |
|---|---|---|
| Trades e liquidações coletados e não usados | `coleta_fluxo.py` → nenhum modelo | Disco e CPU sem retorno; o Charter já marca Order Flow como "não implementado" |
| Duas coletas de velas da Binance | `dados/binance.py` (Parquet) e `mercados/adaptadores/binance.py` (SQLite) | Duas cópias, duas validações; o robô antigo não usa o armazém validado |
| H1 do Yahoo só para três pares | `forex_ao_vivo._h1` | `EURGBP` e `EURJPY`, operados pelo motor, ficam sem H1 nativo |
| `GBPUSD` e `USDCAD` coletados ao vivo | `forex_ao_vivo.MOEDAS` | Não estão no `operacao.exemplo.json` nem em `forex.PARES_MONITORADOS`; servem só ao E9 e às digitais |
| Módulo BID/ASK sem dados | `laboratorio/forex.py` | A única simulação Forex com spread real não tem fonte de ASK |

## 5. Respostas curtas

1. **De onde vêm os dados?** Cripto: Binance. Forex ao vivo: Yahoo. Forex histórico: Dukascopy BID. Ouro ao vivo no motor: PAXG da Binance; na Fimathe: TradingView OANDA. Macro: Fed, calendário semanal, Nasdaq e Banco Central. Notícias: RSS.
2. **Real, histórico, simulado ou aproximado?** Real: cripto (Binance), Fimathe (OANDA via TradingView), macro. Aproximado: ouro do motor (PAXG), Forex ao vivo (Yahoo, lado indefinido). Histórico real, mas só BID: Dukascopy. Simulados: payout 0,85 em toda expiração fixa, `custo_bps` do motor, `TAXA` e `SLIPPAGE` do robô antigo.

## 6. Verificação pendente na A1

Todos os comandos só leem. Rodar a partir de `~/mneme/robo` (ajustar o caminho se for outro).

| # | O que verificar | Comando |
|---|---|---|
| 1 | Serviços de pé (inclusive `traders`, `tradingview`, `fimathe`) | `docker compose ps` |
| 2 | Pares e períodos no armazém | `docker compose exec -T coleta .venv/bin/python -m mneme.dados resumo` (cripto) e o mesmo com `--pares EURUSD,EURGBP,USDJPY,EURJPY,GBPUSD,USDCAD,XAUUSD` |
| 3 | Mistura de origens por par | `docker compose exec -T motor .venv/bin/python -c "import pandas as pd,glob;[print(p.split('/')[-1], pd.concat(pd.read_parquet(f,columns=['origem']) for f in glob.glob(p+'/*.parquet'))['origem'].value_counts().to_dict()) for p in glob.glob('/dados/mercado/velas_1m/*')]"` |
| 4 | Quarentena (velas recusadas) | `ls -la dados/mercado/quarentena/ && wc -l dados/mercado/quarentena/*.jsonl` |
| 5 | Lacunas por par | `resumo` do item 2 traz `lacunas`; para Forex, separar fim de semana das lacunas reais |
| 6 | Batimentos das coletas | `cat dados/mercado/coleta.batimento dados/mercado/forex.batimento` |
| 7 | Velas do TradingView recebidas | `ls dados/mercado/velas_5m/OANDA_XAUUSD/ \| tail` |
| 8 | Configuração real do motor | `cat dados/operacao.json` (mercados, ativos e modalidades em uso) |
