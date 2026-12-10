# R1 — Arquitetura do Market Data Engine

Auditoria de 10/12/2026 (commit `337d4ca`). A seção 1 descreve o que existe; a seção 3, a proposta. Nada foi implementado.

## 1. Arquitetura atual

```mermaid
flowchart LR
  subgraph Fontes
    BWS[Binance WS/REST]
    BV[Binance Vision]
    BF[Binance fluxo + futuros]
    YH[Yahoo]
    PX[Binance PAXGUSDT]
    DK[Dukascopy BID]
    TV[TradingView OANDA M5 → Pages/D1]
    MT[CSV do MT5]
    MAC[Fed, calendário semanal, Nasdaq, BCB]
    RSS[RSS]
  end

  BWS -->|coleta| A1M[(velas_1m/PAR)]
  BV -->|importar| A1M
  YH -->|forex| A1M
  PX -->|forex, chave XAUUSD| A1M
  DK -->|importar manual| A1M
  YH -->|forex H1| A1H[(velas_1h/PAR)]
  TV -->|tradingview| A5[(velas_5m/OANDA_XAUUSD)]
  BF -->|fluxo| EV[(eventos: trades, livro, funding, OI, liquidações)]
  MAC --> EV
  RSS --> EV
  MT --> FIM[laboratório Fimathe]

  A1M --> MOT[motor: decisão, risco, sinal, execução simulada]
  A1M --> TRE[motor/treino]
  A1M --> PRE[previsor]
  A1M --> LAB[laboratório]
  A1M --> E9[E9]
  A1M --> DIG[digitais]
  A1M --> QUA[quadro]
  A1H --> SFX[sombra Forex]
  A5 --> CFI[carteira Fimathe]
  EV --> PRE
  EV --> MOT
```

### O que está bom e deve ficar

| Peça | Por quê |
|---|---|
| `ArmazemVelas` (Parquet por par e dia, escrita atômica, primeira versão fica) | Simples, barato na A1, já é ponto no tempo com `como_de` |
| `ArmazemEventos` (partes curtas, consolidação diária, chaves de deduplicação) | Funciona para trades, livro e eventos |
| `velas.validar` + quarentena | Recusa sem corrigir |
| `dataset.construir` usado no treino e no previsor | Mesmo código de atributos nos dois caminhos |
| Separação em serviços (`coleta`, `fluxo`, `forex`, `tradingview`, `inteligencia`, `motor`) | Uma fonte que cai não derruba as outras |
| Área selada aplicada no armazém de leitura do replay e do treino | Protege a validação |

### Problemas de arquitetura

| # | Problema | Consequência |
|---|---|---|
| A1 | A chave do armazém é o nome do par, sem fonte nem lado | Séries diferentes viram uma só (PAXG como ouro, Yahoo após Dukascopy) |
| A2 | Não há catálogo de instrumentos | Dez listas divergentes; sessão, tick e lote ausentes |
| A3 | Cada coletor implementa recuperação, batimento e validação do seu jeito | Só a Binance recupera lacunas; o Yahoo corrige vela em vez de recusar |
| A4 | Qualidade não é medida nem publicada | Nenhum consumidor consegue recusar dado ruim além da idade |
| A5 | A execução simulada não tem cotação executável | Custos são constantes (`custo_bps`, `TAXA`, `SLIPPAGE`) |
| A6 | O XAU/USD real (TradingView) vive num armazém separado, com outro esquema (`ArmazemOanda5m`, sem volume) | O motor não pode usar a única fonte real de ouro |
| A7 | Dois caminhos de velas da Binance (Parquet e SQLite do robô antigo) | Duplicação de coleta e de validação |

## 2. Requisitos

Os pedidos da R1 e como cada um seria atendido com o mínimo de peças novas:

| Requisito | Atendido por |
|---|---|
| Vários provedores, vários mercados | Catálogo (`Instrumento.fontes`) + uma função de coleta por provedor, como hoje |
| Instrumentos padronizados | `Instrumento` (ver `R1_INSTRUMENT_SPECIFICATION.md`, seção 6) |
| Histórico e ao vivo | Os importadores e coletores atuais, gravando no mesmo armazém **com a fonte declarada** |
| Vários tempos | `ArmazemVelas(intervalo_min=...)` já suporta; agregação por `indicadores` (já existe) |
| Normalização | Uma função por provedor que devolve `velas.tabela(...)` com `origem` e `lado` |
| Validação | `velas.validar` + checagens novas (salto, preço parado, sessão) |
| Persistência | Parquet atual |
| Origem rastreável | `origem` + `lado` na vela; catálogo diz qual fonte vale para cada uso |
| Detecção de falhas | Relatório de qualidade e batimento comum |
| Recuperação de lacunas | `recuperar(desde, ate)` por provedor, chamado em toda reconexão e por um verificador diário |
| Trocar provedor sem reescrever consumidores | Os consumidores continuam chamando `ArmazemVelas.ler(id)`; a troca é no catálogo e no coletor |

## 3. Arquitetura-alvo

```mermaid
flowchart LR
  CAT[(instrumentos.json → Instrumento)]
  subgraph Fontes[Fontes: uma função por provedor]
    F1[binance]
    F2[dukascopy]
    F3[fonte de XAU/Forex ao vivo]
    F4[tradingview]
  end
  CAT --> Fontes
  Fontes -->|velas.tabela + origem + lado| VAL[validar + checagens de sessão, salto, parado]
  VAL -->|boas| ARM[(ArmazemVelas: id do instrumento)]
  VAL -->|ruins| QUA[(quarentena)]
  VAL --> REL[(qualidade/AAAA-MM-DD.json)]
  ARM --> LER[leitura: ler(id, como_de, fonte=..., lado=...)]
  REL --> LER
  LER --> MI[Market Intelligence]
  LER --> PE[Prediction Engine]
  LER --> SE[Strategy Engine]
  LER --> QR[Quantitative Research]
  LER --> DR[Decision & Risk]
  LER --> EX[Execution simulada]
```

### Regras

1. **A chave é o instrumento**, não a fonte. `XAUUSD` só recebe ouro à vista. O PAXG vira `PAXGUSDT`.
2. **Cada instrumento tem uma fonte primária por uso** (histórico, ao vivo, execução) no catálogo. A leitura pode filtrar por `origem`.
3. **Troca de fonte é um evento registrado**: data, fonte antiga, fonte nova, diferença medida no período de sobreposição. O treino recusa misturar fontes sem marcar o corte.
4. **BID e ASK**, quando houver, ficam em séries irmãs (`EURUSD` com `lado = bid` e `lado = ask`) ou em uma vela com `spread_medio`. A escolha fica para a R1.3, depois de ver o que a fonte entrega.
5. **Nenhum consumidor chama um provedor diretamente.** Hoje só o robô antigo faz isso (`VelasBinance`, DexScreener).

### Como alimenta cada camada

| Camada | O que recebe | Garantia |
|---|---|---|
| Market Intelligence (`inteligencia`, `leitor`, quadro) | Eventos com `ocorrido_em` e `recebido_em`; velas para contexto | Ponto no tempo por `recebido_em` |
| Prediction Engine (`previsor`, `laboratorio/dataset`) | `ler(id, como_de)` da fonte primária do instrumento; atributos de volume só quando `Instrumento` declara volume real | Mesma fonte no treino e no uso; atributo ausente em vez de inventado |
| Strategy Engine (técnicas, Fimathe, confluência) | Velas no tempo da estratégia, agregadas pelo mesmo código | Sessão do instrumento conhecida |
| Quantitative Research (laboratório, E9) | Histórico com `origem` e `lado`; relatório de qualidade do período | O registro de experimentos grava fonte, lado e hash |
| Decision & Risk (`motor/decisao`, `motor/risco`) | Idade do dado **e** qualidade do dia (fonte ok, sem lacuna recente) | Risco recusa quando a fonte primária está fora ou degradada |
| Execution (simulada) | BID e ASK quando a modalidade é posição; referência da plataforma quando é expiração fixa | Custo calculado do spread observado; o que faltar fica como hipótese explícita |

A separação continua: a coleta não decide, a decisão não coleta, e a execução só lê cotação.

## 4. O que não fazer

- Não trocar Parquet por banco de dados. O volume (cerca de 152 MB de velas de 1 min, segundo o README) cabe no formato atual.
- Não criar `MarketDataSource` como hierarquia de classes. Uma função `coletar(instrumento, desde, ate) -> DataFrame` por provedor basta, como `FonteBinance.recentes` e `dukascopy.baixar_dia` já fazem.
- Não criar tabelas novas de `Quote` e `OrderBook` antes de existir fonte que as preencha.
- Não reescrever os arquivos Parquet existentes para acrescentar colunas: ler com valor padrão.
