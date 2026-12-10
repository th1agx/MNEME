# R1 — Avaliação de provedores

Escrita em 10/12/2026. Restrições do projeto: custo zero até o dono pedir outra coisa (Charter, seção 9), servidor Oracle A1 ARM64 Linux, Docker Compose, Python.

**Sobre as fontes desta avaliação:** o uso atual vem do código. Limites, termos e disponibilidade dos provedores vêm do conhecimento geral sobre eles, **não foram conferidos nesta auditoria** e mudam com o tempo. Cada item marcado "verificar" precisa ser confirmado na documentação oficial antes da implementação. Nenhum número de latência ou de qualidade aqui foi medido.

## 1. Critérios

| Critério | Pergunta |
|---|---|
| Instrumento certo | A fonte cota o instrumento que será negociado, com o lado declarado? |
| Histórico | Há histórico suficiente e na mesma forma do ao vivo? |
| Ao vivo | Há dado ao vivo gratuito, com atraso conhecido? |
| Termos | O uso automatizado é permitido? |
| Estabilidade | Há API oficial e versionada? |
| Infra | Roda na A1 (Linux ARM64) sem software adicional? |
| Custo | Zero? |

## 2. Criptomoedas

| Provedor | Uso hoje | Instrumento certo | Histórico | Ao vivo | Termos e estabilidade | Avaliação |
|---|---|---|---|---|---|---|
| **Binance Spot** (REST, WebSocket, Vision) | Fonte principal | Sim, para spot na Binance | Vision: velas, aggTrades e outros desde o início de cada par | WebSocket público | API oficial, pública, com limites por peso de requisição (verificar os números atuais). Acesso pode ser bloqueado por região do IP (verificar a região da A1) | **Manter** como fonte primária de cripto |
| **Binance USDⓈ-M Futures** | Funding, open interest, liquidações | Sim, como atributo | Funding e open interest históricos por REST | WebSocket | Idem | **Manter**. Para operar futuros (Charter: "quando aplicável"), a execução simulada precisará de funding por posição, que hoje não existe |
| Binance `bookTicker` | Não usado | Dá melhor BID e ASK ao vivo | Histórico de `bookTicker` não é oferecido no Vision para spot (verificar) | Sim | Idem | **Adicionar** na R1.5 para spread ao vivo, se o livro `depth20` atual não bastar |
| Outra corretora pública (Coinbase, Kraken, OKX, Bybit) | Não usado | Instrumentos parecidos, preços próprios | Variável | Sim | APIs públicas oficiais | **Opcional**, só como checagem cruzada de preço (detectar fonte congelada). Não é necessária agora |
| DexScreener | Robô de traders | Preço de token em DEX | Não | Instantâneo | API pública sem contrato formal | Manter no robô de traders; fora do Market Data Engine até haver modelo Solana |
| Jupiter | Não usado | Cotação executável em Solana | Não | Sim | API pública | **Só quando** a execução em Solana entrar no roadmap |

## 3. Forex

| Provedor | Uso hoje | Instrumento certo | Histórico | Ao vivo | Termos e estabilidade | Infra | Avaliação |
|---|---|---|---|---|---|---|---|
| **Dukascopy datafeed** (`.bi5`) | Histórico, só BID | Sim: Forex e metais de um banco/ECN | Anos de velas de 1 min e ticks, **com BID e ASK** (`ASK_candles_min_1.bi5` no mesmo caminho; verificar com um download de teste) | Não é ao vivo: os arquivos do dia corrente saem com atraso (verificar quanto) | Gratuito, sem API formal nem garantia; limita o ritmo com 503 (o código já trata). Uso para pesquisa: verificar os termos | Roda na A1 | **Manter e ampliar para ASK**. É a melhor fonte gratuita de histórico com spread |
| **OANDA v20** (REST e streaming) | Não usado | Sim: cotação executável de corretora, BID e ASK, inclusive `XAU_USD` | Velas BID, ASK e médio por API | Streaming de preços | API oficial. Exige conta; a conta demo é gratuita. **Aceitação de residentes no Brasil: verificar** | Roda na A1 | **Candidata principal ao vivo** para Forex e ouro, se a conta demo for possível. Credencial fica no `.env` |
| Yahoo Finance | Ao vivo hoje | Indicativo, lado não declarado | Curto em 1 min | Com atraso não documentado | Não oficial, sem contrato; pode mudar ou bloquear sem aviso. Verificar os termos de uso | Roda na A1 | **Rebaixar** a fonte de contingência e de checagem cruzada. Não usar para treino nem execução simulada de posição |
| TradingView (alerta webhook) | XAU/USD M5 da Fimathe | Cotação do provedor escolhido no gráfico (OANDA hoje) | Não (só o que o alerta envia) | Sim, por alerta | Alertas com webhook dependem do plano da conta (verificar); termos do TradingView para uso automatizado: verificar | Via Pages | **Manter para a Fimathe**. Não serve como fonte geral: não recupera lacunas e depende do navegador ou da conta |
| MT5 (corretora) | CSV manual | Sim, cotação da corretora | Pelo terminal | Pelo terminal | O pacote Python oficial do MetaTrader 5 só roda no Windows | **Não roda na A1** | Manter só a importação de CSV para conferência |
| APIs com camada gratuita (Twelve Data, Alpha Vantage, Finnhub e afins) | Não usado | Variável; geralmente médio | Limitado na camada gratuita | Limitado | Oficiais; limites diários baixos na camada gratuita (verificar) | Roda | **Não recomendo** agora: não trazem nada que Dukascopy + OANDA demo não tragam, e os limites não cobrem 1 min em vários pares |

## 4. Ouro (XAU/USD)

| Opção | O que é | Prós | Contras | Avaliação |
|---|---|---|---|---|
| PAXG (hoje) | Token de ouro | Gratuito, 24 x 7, com volume | **Outro instrumento** | Remover como `XAUUSD`; manter como `PAXGUSDT` |
| Dukascopy `XAUUSD` | Ouro à vista, BID e ASK | Gratuito, histórico longo | Sem ao vivo | **Histórico** |
| OANDA `XAU_USD` | CFD/spot de corretora | BID e ASK ao vivo, histórico por API | Conta demo; disponibilidade no Brasil a verificar | **Ao vivo**, se possível |
| TradingView `OANDA:XAUUSD` | Já existe | Já funciona na Fimathe | M5 só, sem recuperação, sem lado declarado | **Contingência**; poderia alimentar o motor só em M5 |
| Futuros COMEX (GC) | Futuro, não spot | Mercado regulado | Dados ao vivo pagos; outro instrumento (base, vencimento) | Fora, por custo |

**Recomendação:** Dukascopy BID e ASK para o histórico de `XAUUSD`, e OANDA demo para o ao vivo. Se a OANDA não for possível, a alternativa sem custo é deixar o mercado `ouro` do motor em sombra e usar o TradingView M5 só na Fimathe, até o dono decidir (D2 em `R1_DECISIONS.md`).

**Diferença de fornecedor:** Dukascopy e OANDA são fornecedores diferentes. Treinar em Dukascopy e operar em OANDA reintroduz uma troca de fonte (menor que a de hoje, porque os dois cotam o mesmo instrumento). A R1.4 deve medir a diferença no período de sobreposição antes de aceitar.

## 5. Notícias e calendário

| Provedor | Uso hoje | Avaliação |
|---|---|---|
| Fed (página do FOMC) | Datas do FOMC | **Manter**: oficial |
| Calendário semanal em XML (`nfs.faireconomy.media`) | Agenda e impacto | Não oficial, sem histórico; serve para o veto ao vivo. **Manter**, com o risco registrado |
| Nasdaq (calendário econômico) | Resultados e consenso | Não oficial; o "anterior" pode vir revisado. **Manter** para o ao vivo |
| **ALFRED / FRED** (Fed de St. Louis) | Não usado | API oficial gratuita com chave; o ALFRED guarda **as versões publicadas em cada data**, o que resolve o "anterior revisado" para a série dos EUA no histórico. **Recomendado** para pesquisa (R1.6), se o dono aceitar uma chave gratuita |
| Bancos centrais (BCB, BCE, BoJ, BoE) | Só BCB | Oficiais e gratuitos; acrescentar agendas oficiais quando o calendário semanal falhar |
| RSS | Notícias | **Manter**. Já guarda `publicado_em` e `recebido_em` |
| X/Twitter | Desligado | Fora: exige credencial paga para volume útil (verificar) |

## 6. Resumo das recomendações

| Mercado | Histórico | Ao vivo | Execução simulada |
|---|---|---|---|
| Cripto spot | Binance Vision | Binance WebSocket | Spread do livro coletado (`depth20`) e taxa da Binance |
| Cripto futuros (atributo) | Binance REST | Binance WebSocket | Fora do escopo até operar futuros |
| Forex | **Dukascopy BID + ASK** | **OANDA demo** (Yahoo só contingência) | BID e ASK da fonte ao vivo |
| Ouro | **Dukascopy BID + ASK** | **OANDA demo** (ou sombra) | BID e ASK da fonte ao vivo |
| Expiração fixa | A referência do ativo | A referência + conciliação com a plataforma | Payout capturado da plataforma |
| Macro | Nasdaq + ALFRED | Calendário semanal + Fed + Nasdaq | — |

Nenhum serviço pago é necessário. A única nova credencial seria a da conta demo OANDA (e, opcionalmente, a chave do FRED), ambas gratuitas e guardadas no `.env`.
