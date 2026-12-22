# Pesquisa externa: o que funciona de verdade em trading (22/12/2026)

Pergunta do dono: existe evidência real de robôs e técnicas que dão lucro? Se existe, por que nada funciona no MNEME?

Este documento não aprova nada e não muda o motor. Nenhum dado de confirmação (02 a 07/2026) nem a área selada foi aberto.

**Como ler as fontes**

- **[lido]**: abri a página ou o resumo oficial do artigo.
- **[busca]**: só vi o resumo na busca. Conferir antes de usar em decisão.
- Estudos de empresas que vendem ferramenta estão marcados como "fornecedor".

## 1. Resposta curta

1. Funciona para alguns. Quem ganha de forma comprovada segue tendência por dias ou semanas em vários mercados, ou é formador de mercado com infraestrutura rápida.
2. Não encontrei nenhum caso verificável, com dinheiro real e por mais de um ano, de robô de varejo que lucre prevendo a direção em M1, M5 ou M15 com indicadores.
3. O MNEME já tem um resultado do tipo que funciona: a tendência em 4 h (P4). Ele foi arquivado como "inconclusivo" porque a régua pedia mais do que esse tipo de estratégia costuma entregar.
4. O sinal de 54% a 56% em M5 existe, mas vale centavos. Na Binance, o custo é várias vezes maior que ele.

## 2. Por que 54% a 56% não vira lucro

### Na expiração fixa

| Acerto | Resultado por 100 apostados, payout de 85% | Payout de 80% |
|---|---|---|
| 54% | −0,1 | −2,8 |
| 55% | +1,75 | −1,0 |
| 56% | +3,6 | +0,8 |

### Na Binance

Medi hoje quanto rende, antes dos custos, a reversão depois de 3 velas iguais em M5 (sinal S3 do P7). A medição é descritiva, feita com dados até 31/01/2026, já usados no P7. O script ficou fora do repositório.

| Moeda, 2025 a 01/2026, saída em 5 min | Acerto | Ganho bruto médio | Só os 10% mais fortes | Fortes, com ordem limite executada |
|---|---|---|---|---|
| BTC | 52,7% | 0,39 bp | 1,35 bp | 0,07 bp |
| ETH | 53,9% | 0,42 bp | 1,55 bp | 0,05 bp |
| SOL | 52,1% | 0,53 bp | 1,34 bp | −0,02 bp |

(1 bp = 0,01%.) Entrar e sair a mercado em futuros custa 10 bps só de taxa.

**Nem taxa zero resolve.** A Binance cobra 0% de taxa maker nos perpétuos em USDC, sem data de fim ([FeeRevo](https://feerevo.com/en/articles/binance-futures-trading-fee-usdm-usdc/) [lido]; a página oficial não abriu para mim). Mas a ordem limite é executada principalmente quando o preço vai contra ela:

- No ETH de 2025, os sinais fortes que **não** foram executados renderiam 27,9 bps. Os executados renderam 0,05 bp.
- Um experimento com ordens reais no perpétuo de BTC da Binance descreve o mesmo efeito: quanto maior a chance de execução, pior o retorno depois dela ([arXiv 2502.18625](https://arxiv.org/abs/2502.18625) [lido, resumo]).
- Um pesquisador independente testou ordens limite em reversão e perdeu de 8 a 14 vezes mais que a mercado ([estudo 5](https://github.com/ianFullStack/backtest-research/blob/master/studies/05-limit-orders-adverse-selection.md) [lido]).

Limites da minha medição: a execução foi estimada com velas de 1 minuto, sem a fila do livro, e mede uma regra simples, não o modelo do motor.

**Consequência para a C2 (ETH 1m/5m):** mesmo que ela confirme 56%, é provável que o sinal só tenha valor em expiração fixa. É uma inferência a partir da regra simples.

## 3. Quem ganha, com evidência

### Dinheiro real

- **Rob Carver**, trader individual, futuros, sistema aberto em Python. Em 11 anos: média de 12,9% ao ano, volatilidade de 16,8%, Sharpe de 0,76. O pior ano fiscal foi −16,3% ([relato de 2025](https://qoppac.blogspot.com/2025/04/annual-performance-update-returneth.html) [lido]; autodeclarado, com detalhe por mercado). Em 2026, cerca de +13,6% até novembro ([resumo de entrevista](https://finance.biggo.com/news/a78cd8f5aa5c6c1b) [lido, fonte secundária]). Ele recalibrou o sistema cerca de duas vezes em 12 anos.
- **Hyperliquid**, em que toda operação é pública. Em 365 dias e 824.945 carteiras ([Event Horizon Labs](https://www.ehl.markets/posts/hyperliquid.html) [lido, fornecedor]):
  - 23,4% das carteiras tiveram lucro. A perda total (US$ 786 milhões) é quase igual às taxas pagas, descontado o ganho bruto.
  - Dos 8 estilos, só 2 ganham no conjunto: alta frequência e formadores de mercado. Só 10% de quem opera sempre a mercado teve lucro.
  - Entre os 50 maiores ganhadores do grupo de alta frequência, 32 são direcionais: seguram posição por dias ou semanas e não têm vantagem no momento da entrada.
  - Habilidade existe, mas só no topo: os 100 melhores do primeiro semestre continuaram 70% lucrativos no segundo.
- **Humanos na Hyperliquid:** 31,4% de 1.076 tiveram lucro, e a mediana foi −33,6% ([Botsfolio](https://botsfolio.com/blog/how-many-crypto-traders-are-profitable) [lido, fornecedor]).
- **Copiar os melhores não pagou:** copiar o top 100 do mês anterior perdeu 13,6% em 14 meses, já com taxas ([QuantumFlow](https://quantumflow.tech/learn/hyperliquid-whale-tracking/) [lido, fornecedor]). Isso pesa contra a estratégia de seguir traders, que ainda precisa ser medida com os nossos dados.
- **Day trade no Brasil:** entre quem começou de 2013 a 2015 e persistiu 300 dias ou mais, 97% perderam e 0,4% ganhou mais que um caixa de banco ([Chague, De-Losso e Giovannetti](https://ideas.repec.org/p/spa/wpaper/2019wpecon47.html) [lido, resumo]).

### Pesquisa com backtest

- **Tendência em 67 mercados desde 1880:** Sharpe de cerca de 0,76 líquido no conjunto e cerca de 0,4 na média por mercado ([AQR](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing), [Alpha Architect](https://alphaarchitect.com/time-series-momentum-aka-trend-following-the-historical-evidence/) [busca]). A diferença vem de juntar mercados diferentes.
- **Tendência em cripto:** Sharpe acima de 1,5 líquido nas 20 moedas mais líquidas ([Zarattini, Pagani e Barbon](https://concretumgroup.com/catching-crypto-trends-a-tactical-approach-for-bitcoin-and-altcoins/) [lido, resumo]). **O nosso P6 testou uma versão disso e deu 0,25.** Os períodos são diferentes, e o nosso começa em 08/2021.
- **Tendência intradiária em BTC:** Sharpe de cerca de 1,6, mas **antes das taxas** ([Concretum](https://concretumgroup.com/seasonality-in-bitcoin-intraday-trend-trading/) [lido]).
- **ML em velas de 1 h de BTC, 2018 a 2026:** operar todo sinal levou de +73,5% a −64% ao ano quando entrou o custo. Operar só quando a previsão supera o dobro do custo voltou ao positivo, mas sem superar comprar e segurar com significância ([arXiv 2606.00060](https://arxiv.org/abs/2606.00060) [lido]).

## 4. As técnicas famosas

| Técnica | O que os testes independentes mostram |
|---|---|
| Rompimento da abertura de 5 min, o estudo de day trade mais citado | O padrão é real, o lucro não. Em cinco índices, 2015 a 2026, o resultado líquido é indistinguível de zero ([Krueger](https://www.mql5.com/en/blogs/post/776235) [lido]). Em ações, a vantagem bruta caiu a zero depois de 2023 ([OMV0601](https://github.com/OMV0601/ORB) [lido]) |
| SMC/ICT (order block, FVG, varredura) | Não achei estudo revisado por pares. Num teste, a mudança de caráter se confirmou em 50% das vezes, como uma moeda ([AI Nora](https://ainoratrading.com/learn/ict/) [lido, fornecedor]) |
| Grid | 93,3% de acerto e −95,5% de resultado em 24 meses ([Oyakhire](https://github.com/francisx1999/crypto-trading-bot-postmortem) [lido]) |
| Kronos (deep learning para velas) | Os testes independentes não mostram vantagem de direção útil em Forex nem em ações [busca] |
| Mercados de 5 min da Polymarket | Um autor operou por três meses com ordens de 22 ms: as taxas comeram o ganho bruto na primeira semana ([Yak0vkaSup](https://github.com/Yak0vkaSup/polymarket-microstructure) [lido]). Bloqueada no Brasil [busca] |

Por que a internet parece dizer o contrário: quem perdeu quase não publica, muitos resultados ignoram custo, e o backtest prevê mal o futuro. Em 888 estratégias da Quantopian, o Sharpe do backtest explicou menos de 2,5% do resultado seguinte ([Quantpedia](https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/) [busca]).

## 5. O papel da LLM

- **LLM decidindo operações vai mal.** No Alpha Arena, com US$ 10 mil reais para cada modelo em cripto, 2 de 6 ganharam (+22% e +5%) e 4 perderam de 42% a 59%, em 17 dias ([TradeRank](https://www.traderank.ai/alpha-arena-leaderboard) [lido]). Em duas décadas de ações, as vantagens publicadas encolhem muito ([FINSABER](https://arxiv.org/abs/2505.07078) [lido, resumo]). Trocar por um modelo mais forte não resolve isso sozinho.
- **LLM como pesquisadora tem um resultado animador.** Ela propõe hipóteses, e um motor fixo testa com regras travadas. Treinado em 2020 a 2022, o conjunto teve Sharpe de 1,55 a partir de 2024 ([arXiv 2604.26747](https://arxiv.org/abs/2604.26747) [lido]). Os autores avisam que o ganho está concentrado em moedas pequenas.
- É o papel que o Charter já descreve na seção 4. Ele roda fora do tempo real, então a lentidão não atrapalha e a VPS não precisa carregar o modelo.
- A outra sessão tinha razão: pelo Charter, o contexto da LLM só vai para o diário e não entra nas decisões.

## 6. O que o MNEME já tem e foi subestimado

Resultado do P4 em 4 h, com BTC, ETH e SOL, de 08/2021 a 01/2026, líquido de custos:

| Família | Sharpe | Ao ano | Maior queda | Períodos positivos | Operações por dia | Sharpe em 2025 |
|---|---|---|---|---|---|---|
| Momentum | 1,03 | 10,0% | 8,8% | 5 de 5 | 2,8 | 0,54 |
| Rompimento | 0,89 | 9,3% | 10,6% | 5 de 5 | 1,0 | 0,35 |
| Pullback | 0,85 | 8,5% | 11,5% | 5 de 5 | 1,6 | 0,03 |
| Rompimento confirmado | 1,06 | 8,8% | 8,0% | 5 de 5 | 0,6 | 0,20 |

As quatro continuaram positivas com o custo em dobro e ficaram acima de pelo menos 98% dos sorteios.

**A régua não tinha como aprovar.** Tempo para um resultado passar no teste estatístico simples (t = 1,96):

| Sharpe verdadeiro | Anos necessários | Com a correção do P4 (8 testes) |
|---|---|---|
| 0,76 (Carver) | 6,7 | 12,9 |
| 1,0 | 3,8 | 7,5 |
| 1,5 | 1,7 | 3,3 |

O P4 tinha 3,4 anos de desenvolvimento. O próprio registro avisava disso.

**O que pesa contra, sem esconder:**

- 2025 foi fraco nas quatro.
- As quatro usam as mesmas três moedas, que andam juntas. Não são quatro provas.
- Quase todo o ganho veio das compras (0,39 contra 0,06 no momentum). Parte pode ser só a alta do mercado, embora o beta medido seja baixo (0,016).
- O P6, parecido e diário, não passou.

O outro ativo do MNEME é a previsão de volatilidade (R² de 0,46 a 0,72). Ela serve para dimensionar posição. A evidência externa é de menos perdas extremas; o ganho de Sharpe só aparece em ações e crédito ([Harvey e outros](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf) [busca]).

## 7. Dois avisos sobre onde operar

- **Quotex:** a CVM determinou em 12/2025 a suspensão imediata da oferta da Maxbit LLC, dona da marca, a residentes no Brasil ([CVM, Ato 24.483](https://www.gov.br/cvm/pt-br/assuntos/noticias/2025/cvm-alerta-para-atuacao-irregular-de-maxbit-llc) [lido]). Um levantamento de 11/2026 lista o ato como em vigor.
- **Futuros na Binance:** a empresa declara que não oferece derivativos a residentes no Brasil. O acesso só existe por uma conta internacional separada, aberta por iniciativa própria, sem regulação da CVM nem do Banco Central ([Binance](https://www.binance.info/pt-BR/support/faq/detail/d79576b30c8240118a043129e0c21398) [lido]). O spot continua na conta brasileira.

## 8. Proposta, na ordem

1. **Parar de procurar direção em M1 a M15 só com velas.** M5 e M15 podem servir para melhorar o preço de entrada de uma decisão de 4 h.
2. **Colocar a tendência de 4 h em sombra, com regras congeladas.** Duas versões: compra e venda em futuros, e só compra em spot, que ainda não foi medida.
3. **Trocar a pergunta da régua.** Em vez de "está provado?", que leva anos, usar critérios de parada escritos antes: queda máxima, desvio em relação ao backtest e custo real medido. A decisão de mudar é do dono, e dinheiro real continua exigindo autorização.
4. **Usar a previsão de volatilidade no tamanho da posição**, comparada com o tamanho fixo.
5. **Acrescentar mercados que não andam com cripto** (ouro, índices, câmbio). É a principal diferença entre o MNEME e quem ganha com tendência.
6. **Mudar o papel da LLM** para pesquisadora de hipóteses, com o laboratório como juiz.

**Expectativa realista:** Sharpe entre 0,5 e 1, algo como 5% a 15% ao ano com risco moderado, e anos negativos no caminho. É uma estimativa minha a partir do P4 e do Carver, não uma promessa.

## 9. O que não consegui verificar

- Nenhum histórico auditado de robô pequeno de cripto com mais de um ano. Procurei em GitHub, blogs e fóruns; achei backtests, simulados e relatos curtos.
- A busca não alcança grupos fechados, vídeos nem fundos privados. Pode haver casos bons que não aparecem.
- Vários números vêm de fornecedores ou de autores sem revisão.
