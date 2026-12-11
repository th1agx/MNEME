# MNEME: prova de vantagem, com Forex na Quotex como primeira frente

Versão 2, de 11/12/2026, com a seção 1A acrescentada no mesmo dia, depois do histórico enviado pelo dono. Substitui a versão 1 (mesmo arquivo, não publicada), que começava por cripto. O dono não aprovou a PE4 da v1: a primeira campanha passa a ser **Forex em expiração fixa na Quotex**, partindo dos testes que o Isaac já faz com dinheiro real.

Proposta para aprovação. Não implementa nada. Revisa as prioridades de `MNEME_ROADMAP.md` e de `r1/R1_IMPLEMENTATION_ROADMAP.md`.

---

## 1. Diagnóstico geral (mantido da v1)

- Depois de meses de trabalho, o MNEME tem **zero vantagens comprovadas**.
- O único resultado preditivo forte é a **previsão de volatilidade** (R² de 0,38 a 0,72), e ela não entra em nenhuma decisão.
- A pesquisa de direção ficou concentrada em horizontes curtos e indicadores técnicos, **e só em cripto**.
- Há mais código coordenando, explicando e exibindo sinais (o quadro com vários agentes, o E9 com LLM, o RAG e o Vault) do que procurando sinais.

O que muda na v2 é **onde** a pesquisa começa, não o rigor.

---

## 1A. Histórico de Forex disponível, em três categorias

Fonte: o arquivo `historico_operacoes_mneme.csv`, enviado pelo dono em 11/12/2026, conferido com o repositório. O arquivo tem 212 linhas de operação de duas origens. **Nenhuma linha é operação real nem é do Isaac.**

| Categoria | Linhas no arquivo | Situação |
|---|---|---|
| **A. Backtest do MNEME** | 209 | Forex com stop e saída por preço, EUR/USD M5. Não é expiração fixa |
| **B. Paper operacional do MNEME** | 3 | Expiração fixa simulada de 5 min, carteira `sombra_atual` |
| **C. Operações reais do Isaac na Quotex** | 0 | Nada no arquivo nem no repositório (seção 2) |

### 1A.1 Backtest de EUR/USD M5 (categoria A)

**De onde veio.** A coluna "Fonte" aponta para `data/research/eurusd-2026-11-06/chosen_holdout_trades.csv`.
- A pasta `data/` está no `.gitignore`: o arquivo nunca entrou no repositório.
- O que gerou as operações bate com `robo/mneme/laboratorio/forex.py`:
  - `simular` compra no ASK e vende no BID e gera os motivos de saída `stop`, `gap_stop` e `inversao`, os mesmos do arquivo;
  - `medir` usa os mesmos padrões do arquivo: custo extra de 0,5 pip e 1.000 unidades.
- O módulo entrou no Git em 19/11/2026 (commit `2b979ea`, "Sync local research and extension updates", de outro colaborador). A pesquisa é de 06/11. **Não dá para confirmar que a versão que gerou o arquivo é a que está no Git.**
- **O script que escolheu a estratégia ("chosen") não está no repositório.** Também não estão registrados quantas variantes foram comparadas nem com que critério.
- O histórico usado tinha ASK. O catálogo do MNEME só tem o BID da Dukascopy (o ASK é a R1.4). Logo, **a fonte do ASK também não está registrada.**

**Números, recalculados a partir do arquivo:**

| Medida | Valor |
|---|---|
| Período | 15/10/2026 21:40 a 05/11/2026 17:05 (BRT); 19 dias com operação, cerca de 3 semanas |
| Operações | 209 (103 compras, 106 vendas), cerca de 11 por dia, sem sobreposição |
| Ganhos e perdas | 59 e 150 (acerto de 28,2 %) |
| Resultado | −243,4 pips; −US$ 24,34 com 1.000 unidades |
| Por operação | média de −1,17 pip; mediana de −3,07 pips |
| Ganho médio e perda média | +7,33 e −4,51 pips. Equilíbrio para essa relação: 38 % de acerto |
| Intervalo de 95 % da média, por blocos de dias | **−1,87 a −0,36 pip**: negativo inteiro |
| Sem o custo extra de 0,5 pip | média de −0,67 pip: continua negativa |
| Por mês | Outubro: 157 operações, −251,5 pips, 24,8 % de acerto. Novembro (5 dias): 52 operações, +8,0 pips, 38,5 % |
| Saídas | 183 por stop, 17 por inversão de sinal, 9 por gap contra o stop |
| Horário | Distribuído pelas 24 horas, inclusive a sessão asiática; não há filtro de sessão |

**Respostas às perguntas do dono:**

1. **Origem:** pesquisa local de 06/11/2026, com `laboratorio/forex.py` ou uma versão anterior dele. O script de seleção e os dados não estão no Git.
2. **É o holdout das auditorias? Não.**
   - As auditorias falam da área selada do laboratório (`SELADO_DESDE` = 01/08/2026, exposta para a família reversão em ETH) e do holdout prospectivo (D-02).
   - Este é um holdout **próprio daquela pesquisa**: cerca de 3 semanas, de 15/10 a 05/11.
   - Ele **cai dentro** do período 01/08 a 09/12/2026, que a estratégia de pesquisa chama de "selado antigo".
   - Consequência: para a família "fluxo, pullback e trailing" em EUR/USD, **esse trecho já foi usado**. Não serve mais de confirmação para ela.
3. **Relação com as 54 combinações que perderam:**
   - As 54 combinações eram outro mercado e outra modalidade: cripto spot (BTC, ETH, SOL) na Binance, de 5 a 60 min.
   - A comparação direta não vale (Charter, seção 3).
   - O resultado é **coerente** com o padrão registrado em `setups.md`: "continuação perde sempre", e rompimento e reteste pesam contra. "Fluxo + pullback" é uma estratégia de continuação de tendência.
   - Isso é **mais uma família de continuação reprovada**, agora em Forex. Não é evidência nova a favor.
4. **Limitações para chamar o conjunto de "fora da amostra":**
   - **Seleção entre variantes sem registro:** o nome "chosen" indica escolha entre opções. Sem o número de tentativas não há como calcular DSR nem PBO. Isso só pioraria um resultado que já é negativo.
   - **Holdout curto:** 3 semanas e um único regime; outubro e novembro já divergem muito.
   - **Código e dados fora do Git:** o resultado não é reproduzível hoje.
   - **Custo:** spread observado mais 0,5 pip hipotético; sem swap nem comissão de corretora.
   - **Vazamento:** não encontrei indício. `forex.py` aplica o trailing só na vela seguinte e treina só com operações já encerradas (`disponiveis_para_treino`). Mas **não dá para verificar** sem o script de seleção.
   - **Mesmo com todas essas ressalvas, o resultado é negativo** com intervalo inteiro abaixo de zero. A conclusão (reprovada) não depende delas.
5. **Uso para a Quotex:** limitado. É Forex com stop e alvo, não expiração fixa. Não mede o acerto de direção em 5 min nem o payout. Serve só para registrar que a família "fluxo, pullback e trailing" está reprovada em EUR/USD M5 e exposta no período de outubro e novembro.

### 1A.2 Paper operacional (categoria B)

| Entrada (BRT) | Par | Direção | Resultado |
|---|---|---|---|
| 07/12/2026 11:06 | USD/JPY | Venda | Ganho (+0,85) |
| 07/12/2026 11:41 | USD/JPY | Compra | Ganho (+0,85) |
| 07/12/2026 12:32 | GBP/USD | Venda | Ganho (+0,85) |

**De onde veio:**
- A coluna "Fonte" diz `prints-simulacao-forex/dados.json`, ou seja, foi **montado a partir de prints** da seção Forex do card da extensão. Não é a exportação da carteira.
- O formato do arquivo difere do cabeçalho de `CarteirasSombraForex.exportar_csv` (`motor/sombra_forex.py`). As colunas de regime, exposição e filtro estão vazias ou ausentes.

**É acompanhamento contínuo ou amostra pontual?**
- **O código é contínuo:**
  - `motor/ciclo.py` liga a `CarteirasSombraForex` a cada ciclo do motor quando a configuração tem `sombra_forex`;
  - cada sinal Forex de vela de 5 min com expiração de 5 min (EUR/USD, GBP/USD, USD/JPY) vira registro em `sinais_forex_sombra`, em três carteiras: `sombra_atual`, `sombra_filtro` e `sombra_regime_consenso`.
- **Mas o código é recente:**
  - a sombra entrou em 07/12/2026 (commit `cffcce4`), **o mesmo dia** dos 3 registros;
  - a terceira carteira entrou em 08/12 (`297e25b`).
- **Os 3 registros são uma amostra pontual do primeiro dia**, tirada de prints. Não sei quantos sinais a sombra registrou desde então: a tabela completa está na A1, que não acessei.

**Limites dessas 3 operações, mesmo antes de olhar a tabela completa:**
- 3 de 3 não é evidência. O intervalo de 95 % para o acerto vai de cerca de 29 % a 100 %.
- O payout de 85 % é suposto, não medido na Quotex.
- O preço era o do Yahoo, sem lado declarado e com atraso desconhecido (R1.2 e R1.3).
- A liquidação foi pela vela de 1 min da referência, não pela cotação da Quotex.
- O "Fechamento BRT" registrado ficou de 5,2 a 6,3 min depois da entrada, em operações de 5 min. Isso **deve** ser o horário da apuração, e não o da expiração, mas não conferi.

### 1A.3 O que isso muda na proposta

- Nenhuma das três categorias tem evidência a favor.
  - A categoria A reprova uma família de continuação em Forex.
  - A categoria B é cedo demais.
  - A categoria C não existe ainda.
- A sombra Forex já gera, desde 07/12, exatamente o tipo de dado de que o portão P3 precisa (sinal registrado antes do resultado, em expiração fixa). **Exportar a tabela completa** é o passo mais barato para saber quanto paper já existe (I8, seção 7).
- A família "fluxo, pullback e trailing" entra no registro como **reprovada**, com N desconhecido, e fica fora da campanha Q4 em EUR/USD.

---

## 2. Auditoria do histórico de testes do Isaac

### 2.1 O que está registrado

Procurei em todo o repositório e no histórico do Git: código, documentos, `robo/conhecimento/`, `robo/estudos/`, arquivos CSV e mensagens de commit.

| Onde | O que existe |
|---|---|
| `colaborar/chaves/isaac.enc` (commit `fd2d3f7`, 27/10/2026) | Uma chave de acesso cifrada. Não contém dado de operação |
| Qualquer outro lugar do repositório | **Nada.** Nenhuma operação, estratégia, indicador, horário, par, expiração, taxa de acerto ou resultado financeiro do Isaac |
| `robo/mneme/digitais/captura.py` | O formato de planilha para importar operações feitas à mão já existe, mas **nenhuma planilha foi importada** no repositório |
| A1 (`dados/digitais/`) | **Não verificado.** Não acessei a A1. Se houver planilhas importadas lá, elas não estão no Git |

**Conclusão: não há nada para auditar ainda.** Todo número sobre os testes do Isaac precisa vir dele. Não vou estimar nenhum.

### 2.2 Também não há estudo de Forex em expiração fixa

Os estudos de expiração fixa em `robo/conhecimento/setups.md` são **todos de cripto**: BTC, ETH e SOL com preço da Binance e payout suposto de 85 %.

- Não existe nenhum estudo de EUR/USD, EUR/GBP, USD/JPY, AUD/JPY ou GBP/USD em expiração fixa.
- Os resultados de cripto **não valem para Forex** (regra 3 do Charter). Eles servem só como hipóteses:
  - expiração de 1 min não sobreviveu a 1 min de atraso;
  - a família reversão (Bollinger, RSI) foi a única acima do ponto de equilíbrio;
  - o payout decide tudo: com 80 %, nenhuma combinação passou.

### 2.3 O que precisamos coletar do Isaac

**A. O histórico completo de operações, não só as boas.** Uma linha por operação, no formato de `captura.py`:
- plataforma;
- ativo, **marcando OTC ou mercado regular**;
- direção (CALL/PUT);
- valor;
- hora de abertura **com segundos**;
- expiração;
- preço de entrada e preço de saída **como a plataforma mostrou**;
- payout mostrado na hora de entrar;
- resultado e lucro.

A melhor fonte é o histórico de operações da própria conta Quotex, exportado ou copiado, e não a memória ou um caderno.

**B. Campos que o formato atual não tem e precisam ser acrescentados:**

| Campo | Por que importa |
|---|---|
| Conta real ou demo | Separar a evidência e conferir se o payout difere entre as contas |
| Nome da estratégia ou setup | Atribuir o resultado ao que foi testado |
| Indicadores e parâmetros (ex.: RSI 14 com 30/70; Bollinger 20 e 2) | Sem isso a regra não pode ser reconstruída |
| Tempo gráfico olhado | Uma regra em M1 não é a mesma regra em M5 |
| Momento do clique (fechamento da vela, segundos depois, no meio dela) | Define o preço de entrada e o atraso |
| Martingale ("gale"): sim ou não, e em que nível | Gale muda totalmente a leitura do acerto e do risco. Precisa ficar separado |
| Operações vistas e **não feitas** | Sem elas, o histórico só mostra os sinais escolhidos, e não dá para saber se a regra funciona ou se a escolha manual é que funcionou |

**C. As regras de cada estratégia, por escrito, antes de qualquer reconstrução.** Exemplo: "CALL quando a vela de M1 fecha abaixo da banda inferior de Bollinger (20, 2) e o RSI(14) está abaixo de 30, entrando nos primeiros 5 s da vela seguinte, expiração de 5 min". Se a regra tem um "a gente olha e sente", isso também é informação: essa parte não é reproduzível.

**D. O que só a plataforma mostra:**
- payout por par e por horário (muda ao longo do dia);
- o que acontece no empate (devolve o valor?);
- expirações disponíveis e se são "tempo" (duração) ou "horário" (hora fixa);
- prints com o preço no instante da entrada e da expiração, para comparar com a referência.

**E. A lista de pares a confirmar.** "USD/GBP" não é um par cotado assim no mercado; presumo que seja **GBP/USD**. AUD/JPY **não está no catálogo** de instrumentos do MNEME hoje.

### 2.4 Como os resultados do Isaac entram

| Nível de evidência | O que é | O que permite |
|---|---|---|
| Operação real de terceiro, não reconstruída | O histórico como veio | **Gerar hipóteses** e medir payout, empate e latência. Não aprova nada |
| Reconstruída | A regra escrita, aplicada aos dados históricos (Dukascopy), reproduz as operações dele | Confirmar que a regra é a que ele diz e que a referência acompanha a Quotex |
| Generalizada | A mesma regra, em 24 meses e em outros pares e horários, passa nos portões P1 e P2 | Candidata a paper |

Exemplo de escala, **sem ser um dado do Isaac**: 300 operações com 58 % de acerto têm intervalo de 95 % de cerca de 52 % a 63 %. Isso **não distingue** o resultado do ponto de equilíbrio de 54 % (payout de 85 %). É por isso que o histórico real, sozinho, não valida nada.

---

## 3. Particularidades da Quotex (expiração fixa não é Forex convencional)

| Tema | Como funciona ou o que não sabemos | Consequência para a pesquisa |
|---|---|---|
| **Custo** | O custo é o payout, não o spread. Ponto de equilíbrio = 1 / (1 + payout): 54,05 % com 85 %, 55,56 % com 80 %, 57,14 % com 75 % | O ASK da Dukascopy (R1.4) **não é necessário** para expiração fixa. O payout medido é |
| **Payout** | Varia por par, horário e talvez por conta. Hoje o MNEME supõe 85 % | Tabela medida por par e hora, a partir do histórico do Isaac, substitui a suposição. O portão usa o payout **pessimista** (quartil inferior da hora) |
| **Preço de entrada** | É a cotação da plataforma no segundo do clique, não a abertura da vela | Simular a entrada com atraso realista: o card da extensão abre uma janela de 15 s. Medir o atraso real com os segundos do histórico |
| **Preço de expiração** | Cotação da plataforma no segundo da expiração | Com velas de 1 min, o preço dentro do minuto é interpolado (aproximação declarada em `conciliacao.py`). Para expiração de 1 a 2 min, usar **ticks** da Dukascopy |
| **Empate** | Regra não confirmada | Medir no histórico; até lá, tratar o empate como perda no portão (pessimista) |
| **Cotação da Quotex × mercado** | A Quotex usa a própria cotação. No mercado regular ela deve seguir o interbancário, com diferença desconhecida | **Conciliação** (`conciliacao.py`) mede a diferença com os preços do Isaac. Se a diferença inverter o resultado com frequência numa expiração, backtest com Dukascopy **não vale** para essa expiração |
| **OTC** | Fora do horário do mercado (fins de semana, madrugada), o preço é **gerado pela própria plataforma**, que é a contraparte | Não há dado histórico externo: OTC **não dá para fazer backtest** com Dukascopy. Só dá para estudar com preços capturados na plataforma, e a corretora pode mudar o gerador. OTC fica numa campanha separada e descritiva |
| **Latência humana** | Sinal, aviso, decisão e clique levam segundos | Todo resultado é medido com o atraso real. Sinal que só funciona com entrada instantânea é reprovado |
| **Automação** | `plataformas.py` e a extensão registram que as regras da Quotex proíbem automação. Eu **não conferi** os termos atuais | Operar sozinho na Quotex **depende de conferir os termos** (Charter, seção 2; ADR-0015). Até lá, o produto na Quotex é sinal, e a pessoa clica |

---

## 4. Portões de validação (mantidos, ajustados à expiração fixa)

Uma hipótese só avança passando cada portão, **nesta ordem**. Reprovou: arquiva com o resultado registrado, e a tentativa conta no N da família.

| Portão | Onde | Critério para expiração fixa |
|---|---|---|
| **P0. Registro** | Antes de ver os dados de confirmação | Mecanismo (por que o padrão existiria em Forex nesse horário), par, horário, expiração, regra de entrada, payout usado, efeito mínimo e amostra necessária, escritos e com data. Uma hipótese que precise de mais de 6 meses de paper para chegar ao P3 é descartada aqui |
| **P1. Desenvolvimento** | Dukascopy até 31/01/2026, walk-forward com purga e embargo | (a) vence todas as referências da seção 5; (b) limite inferior de 95 % do acerto (bootstrap por blocos de dias) **acima do equilíbrio do payout pessimista**; (c) acima do equilíbrio com payout 5 pontos menor; (d) com o atraso real de entrada; (e) positiva em pelo menos 3 de 4 trimestres e em mais de um par ou horário; (f) parâmetros vizinhos também acima (platô, não pico); (g) placebo e rótulo embaralhado ficam no acaso |
| **P2. Confirmação** | Uma execução, de 01/02 a 31/07/2026 (Forex em expiração fixa nunca foi testado: o bloco está limpo) | Holm na família do mês, DSR acima de 0,95 com N = todas as tentativas da família, PBO abaixo de 0,2 se houve seleção |
| **P3. Prospectivo (paper)** | Sinais registrados antes do resultado | Amostra mínima atingida; limite inferior acima do equilíbrio do payout medido; pelo menos metade do que o P1 previu. Apuração com a cotação da Quotex quando houver, e com a Dukascopy calibrada pela conciliação quando não houver |
| **P4. Real** | Decisão do dono | Valor por operação, perda máxima e prazo definidos antes. Sem gale |

**Amostra necessária no P3** (α = 5 % unilateral, poder de 80 %, payout de 85 %, equilíbrio de 54,05 %), calculada com `e9.regua.n_necessario`:

| Acerto verdadeiro | Operações |
|---|---|
| 60 % | 429 |
| 58 % | 980 |
| 56 % | 4.044 |

Com 10 sinais por dia, 980 operações levam cerca de 100 dias de paper. **Um acerto verdadeiro de 56 % ou menos não se prova em tempo útil**, a não ser que o payout seja maior.

---

## 5. Referências obrigatórias para expiração fixa

| Referência | Para quê |
|---|---|
| Ponto de equilíbrio do payout medido | É a linha que importa: acerto acima de 50 % não basta |
| Direção aleatória, mesmos horários e mesma frequência | Mede o que é sorte |
| Taxa de base do par e horário (fração de velas que sobem) | Separa vantagem de um viés do horário |
| Regra de uma linha da mesma família (ex.: só RSI abaixo de 30, CALL) | O modelo precisa acrescentar algo à regra simples |
| Logística com as mesmas entradas | Modelo mais complexo só entra se vencer a logística fora da amostra |
| A estratégia do Isaac, como ele a descreveu | Um modelo do MNEME precisa vencer o que já é usado |

---

## 6. Campanhas de pesquisa, Forex na Quotex primeiro

Pares iniciais: EUR/USD, EUR/GBP, USD/JPY, AUD/JPY e GBP/USD (a confirmar). Mercado regular primeiro; OTC à parte. Expirações a comparar: 1, 2, 3, 5, 10 e 15 min; 1 e 2 min só com ticks e atraso real.

| # | Campanha | O que responde | Abordagens | Depende de | Prazo |
|---|---|---|---|---|---|
| **Q0** | **Reconstruir o histórico do Isaac** | Quanto ele acertou de fato, por par, hora, expiração, estratégia e conta; qual payout recebeu; como o empate foi tratado; qual o atraso real; quanto o gale pesou | Descritiva, com intervalos. Nenhuma aprovação | Os dados da seção 2.3 | 1 semana depois de recebidos |
| **Q1** | **Fidelidade da referência** | A Dukascopy reproduz o resultado das operações da Quotex no mercado regular? Em que expirações? | Conciliação: para cada operação do Isaac, o resultado pela Dukascopy no mesmo segundo é igual ao da plataforma? | Q0 com preços e segundos | 1 semana |
| **Q2** | **Mapa de base** | Em que pares, horários e expirações o preço é mais previsível? | Taxas de base por par × hora (Tóquio, Londres, Nova York, sobreposições) × expiração; persistência e reversão de 1 a 15 min; volatilidade por hora; dias de notícia contra dias calmos; regimes (tendência, lateral, volatilidade alta) | Dukascopy dos 5 pares | 2 semanas, em paralelo com Q0 |
| **Q3** | **Estratégias do Isaac generalizadas** | As regras dele funcionam em 24 meses, em outros pares e horários? | Cada regra escrita vira uma hipótese registrada (P0) e passa no P1 e, se passar, no P2 | Q0 e regras escritas (2.3 C); Q1 favorável | 2 semanas |
| **Q4** | **Técnicas, combinações e modelos** | Algum conjunto de indicadores ou modelo vence a regra simples? | Regras de uma linha (reversão, Bollinger, RSI, rompimento); combinações; logística; LightGBM; atributos entre pares (EUR/USD × GBP/USD × EUR/GBP; USD/JPY × AUD/JPY); volatilidade prevista como filtro. Deep Learning só se a logística e o LightGBM mostrarem sinal | Q2; placar E1 | 3 semanas |
| **Q5** | **Quando não operar** | Filtros de volatilidade, notícia e horário melhoram o acerto das regras que passaram? | Previsão de volatilidade (já medida em cripto, a medir em Forex), veto de calendário (já existe), regime | Q2 a Q4 | 1 semana |
| **Q6** | **OTC (descritiva)** | Há algo mensurável no preço OTC da Quotex? | Só com preços capturados na plataforma. Resultado não é transferível para o mercado regular, nem o contrário | Captura de preço OTC | Só depois do Q0 a Q5 |

**O que muda de lugar:**
- Cripto (C1 a C4 da v1) sai da frente.
- O motor continua coletando e operando cripto em paper, sem funções novas.
- A previsão de volatilidade entra como filtro dentro do Q4 e do Q5, em Forex.

---

## 7. Infraestrutura mínima para começar

| Item | Por quê | Situação | Tamanho |
|---|---|---|---|
| **I1. Dados do Isaac** (seção 2.3) | Sem eles, Q0, Q1 e Q3 não existem | Falta tudo; depende do dono e do Isaac | Coleta |
| **I2. Formato de captura com os campos novos** (2.3 B) | Conta, estratégia, gale e operações não feitas | `captura.py` cobre a base; faltam os campos | Pequeno |
| **I3. AUD/JPY no catálogo e na Dukascopy; confirmar 24 meses dos 5 pares na A1** | Sem histórico do par, nada de Q2 a Q4 nele | AUD/JPY ausente; os outros 4 estão no catálogo. **Não verificado** se os arquivos estão completos na A1: depende de rodar o medidor R1.0 | Pequeno |
| **I4. Ticks da Dukascopy para expiração de 1 a 2 min** | A vela de 1 min não dá o preço do segundo da entrada | Não coletado | Pequeno a médio; só se Q1 mostrar que 1 a 2 min vale a pena |
| **I5. Placar único para expiração fixa** (E1 da v1, adaptado) | Portões P1 e P2 num relatório só, com o N de tentativas por família e as referências da seção 5 | As peças existem em `validacao.py`, `robustez.py`, `digitais/liquidacao.py` e `digitais/placar.py` | Pequeno a médio, cerca de 1 semana |
| **I6. Tabela de payout medida** | Substitui o 85 % suposto | `captura.payout_observado` já faz, a partir do I1 | Nenhum código novo |
| **I8. Exportar a tabela completa da sombra Forex** | Saber quantos sinais de expiração fixa já foram registrados desde 07/12 e com que acerto (seção 1A.2) | O método existe (`CarteirasSombraForex.exportar_csv`), e `relatorio_csv` lê o resultado, mas não há comando pronto para exportar | Muito pequeno: um comando só de leitura; o dono roda na A1 |
| **I7. Sinal prospectivo de Forex** | O P3 precisa de sinal gerado ao vivo | Hoje vem do Yahoo, que não informa o lado e tem atraso desconhecido. O relatório de qualidade da R1.3 mede esse atraso | Medir primeiro; trocar a fonte (R1.5) só se o atraso inviabilizar a expiração escolhida |

**Não é necessário para começar:**
- **R1.4 (ASK da Dukascopy):** em expiração fixa, o custo é o payout. Volta a importar se Forex com stop e alvo entrar na pesquisa.
- **R1.5 (fonte ao vivo):** só se o I7 mostrar que o Yahoo não serve.
- **R1.6 a R1.8, R2, R5 a R8:** adiados até haver um candidato que precise deles.

---

## 8. Roadmap revisado

| Ordem | Entrega | Critério de aceite | Depende de |
|---|---|---|---|
| 1 | **I1** Coleta dos dados do Isaac | Histórico completo exportado da conta, regras escritas, operações não feitas registradas a partir de agora | Dono e Isaac |
| 1 | **I3** AUD/JPY e conferência do histórico na A1 | Medidor R1.0 mostra 24 meses sem buraco relevante para os 5 pares | Dono roda o medidor |
| 1 | **I8** Exportar a sombra Forex | Tabela das três carteiras desde 07/12, com acerto, intervalo e payout suposto declarado | Dono roda na A1 |
| 1 | **I5** Placar único de expiração fixa | Um comando devolve o portão atingido, com os critérios da seção 4 e as referências da seção 5 | — |
| 1 | **Q2** Mapa de base | Relatório por par, hora e expiração, com intervalos; vira lista de hipóteses para o P0 | I3, I5 |
| 2 | **I2 + Q0** Importar e reconstruir o histórico do Isaac | Relatório descritivo, tabela de payout, regra do empate e atraso medidos | I1 |
| 2 | **Q1** Fidelidade da referência | Fração de operações em que Dukascopy e Quotex concordam, por expiração. Define as expirações em que backtest vale | Q0 |
| 3 | **Q3** Estratégias do Isaac generalizadas | Cada regra com o portão atingido | Q0, Q1, I5 |
| 3 | **Q4** Técnicas, combinações e modelos | Idem, com N de tentativas declarado | Q2, I5 |
| 4 | **Q5** Filtros | Idem | Q3 ou Q4 com candidato |
| 4 | **P3** Paper prospectivo dos candidatos | Sinais no card da extensão, apurados com a cotação da Quotex ou com a Dukascopy calibrada | I7 medido |
| depois | **Q6** OTC | Relatório descritivo | Captura de preço OTC |

**Caminho mais curto até uma evidência:** I1 + I5 + Q2 em paralelo; depois Q0 → Q1 → Q3 e Q4; depois paper. Com os dados do Isaac em até 2 semanas, o primeiro candidato pode entrar em paper em **5 a 7 semanas**. Isso depende de algum passar no P2; não passar também é uma resposta.

**Congelar**, mantendo tudo funcionando mas sem funções novas: o quadro com vários agentes, o E9 com LLM, o RAG e o Vault como fonte de decisão, o Pine, as novas carteiras sombra e as campanhas de cripto.

---

## 9. Medir progresso por vantagem

Placar semanal:
- hipóteses registradas, testadas e reprovadas, e quantas em cada portão;
- tentativas por família (o N do DSR);
- melhor limite inferior do acerto contra o equilíbrio, por par e expiração;
- candidatos em paper e operações que faltam para a amostra do P3;
- fração do histórico do Isaac já reconstruída.

**Meta do primeiro trimestre:** pelo menos 10 hipóteses de Forex na Quotex testadas até o P1 ou o P2, e uma decisão clara. A decisão pode ser um candidato em paper ou a conclusão registrada de que, com o payout medido, não há vantagem acessível nesses pares e expirações.

---

## 10. Riscos

| Risco | Mitigação |
|---|---|
| O histórico do Isaac é pequeno, incompleto ou só tem as operações lembradas | Q0 mede e declara. As operações não feitas passam a ser registradas daqui em diante |
| A cotação da Quotex diverge da Dukascopy | Q1 detecta antes de gastar tempo em backtest. Nas expirações em que divergir, só vale a captura na plataforma |
| O payout real torna o equilíbrio inalcançável (ex.: 75 % → 57,14 %) | Medir cedo é o próprio objetivo do Q0 |
| Gale esconde perdas | Separar sempre; o portão mede a operação sem gale |
| Operar sozinho na Quotex pode violar os termos | Sinal com clique humano até o dono conferir os termos (ADR-0015) |
| Dinheiro real antes da prova | Os testes do Isaac são decisão dele e do dono. O MNEME não recomenda valor nem trata esses resultados como prova |

---

## 11. Decisões do dono

| # | Pergunta | Recomendação |
|---|---|---|
| PE1 | Aprovar os portões P0 a P4 ajustados à expiração fixa (seção 4)? | Sim |
| PE2 | Aprovar o congelamento da seção 8? | Sim |
| PE3 | Limite de 6 meses de paper por hipótese? | Sim |
| PE4 (nova) | Ordem das campanhas: Q2 e coleta do Isaac primeiro, depois Q0, Q1, Q3 e Q4, e OTC por último? | Sim |
| PE5 | E9 com LLM parado até ter orçamento de tentativas? | Sim |
| PE6 | Pedir ao Isaac o histórico completo da conta, as regras escritas e o registro das operações não feitas? | Sim: sem isso, Q0, Q1 e Q3 não começam |
| PE8 | Registrar a família "fluxo, pullback e trailing" em EUR/USD M5 como reprovada, e o período de 15/10 a 05/11/2026 como exposto para ela? | Sim |
| PE9 | Pedir a quem fez a pesquisa de 06/11 o script de seleção, o número de variantes testadas e a origem do ASK, para registrar o N da família? | Sim, se ainda existirem |
| PE7 | Expiração de 1 a 2 min só com ticks e atraso real; até lá, foco em 3 a 15 min? | Sim |
