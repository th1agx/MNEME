# Pré-registro D1: Bull/Bear/Juiz em day trade na Binance

- **Situação:** rascunho 2, para aprovação do dono. Nada foi implementado.
- **Data:** 18/12/2026. Substitui o rascunho 1, centrado em H4 e em operações de até 12 horas, que não foi aprovado nem rodado.
- **Modo:** sombra. Nenhuma ordem, nem de demonstração.
- **Depois de aprovado:** o texto é congelado. Mudança vira adendo datado, escrito antes de ver resultado.

## 1. Pergunta

Um defensor da alta, um defensor da baixa e um juiz encontram e escolhem operações intraday completas melhor do que uma única chamada e do que uma regra fixa, com a mesma informação e o mesmo teto de inferência?

| | Hipótese | O que a derruba |
|---|---|---|
| H1, leitura | O juiz acerta mais a direção da próxima hora | Ganho abaixo do mínimo útil contra uma das referências |
| H2, entrada | As operações aceitas pelo juiz dão lucro líquido e superam as das referências | Lucro por operação abaixo do mínimo útil |

São hipóteses de previsão, não de causa. As duas são principais e têm vereditos separados.

| Explicação rival | Como o desenho a trata |
|---|---|
| O ganho vem de pensar mais, não de dividir papéis | A chamada única também raciocina, com o mesmo teto de tokens |
| O braço só aposta no lado para onde o mercado andou | Placebo que embaralha as datas e mantém a proporção de lados |
| O lucro vem do formato dos planos | Sorteio entre os mesmos planos, com a mesma frequência |
| Acaso | Amostra e critério definidos antes; uma rodada |
| O modelo decorou os preços | Casos só depois do lançamento do modelo; metades comparadas |
| O juiz segue quem fala primeiro | Ordem dos defensores alternada por sorteio fixo |
| Custo ou atraso | Custo conservador, custo em dobro e atraso de 10 minutos |

## 2. O que já se sabe

**Sobre as esperas.** Das 114 teses gravadas, 113 esperaram. Em 96 a LLM havia indicado alta ou baixa, e em 85 havia plano no mesmo lado. A perda aparece na passagem da análise para a operação. Isso não prova que esperar foi erro, nem que a direção estava certa.

**Sobre M5 e M15.** O P5 testou seis regras fixas nesses tempos, e nenhuma mostrou vantagem: perderam de 14 a 19 bps por operação. O ponto de partida, portanto, é desfavorável. O debate precisa achar algo que aquelas regras não acharam.

**Sobre o custo.** Medido nos casos deste estudo, sem calcular resultado de operação:

| | BTC | ETH | SOL |
|---|---|---|---|
| Amplitude média (ATR) de M5 | 13 bps | 24 bps | 29 bps |
| Amplitude média (ATR) de M15 | 26 bps | 45 bps | 51 bps |
| Custo com stop de 1,5 ATR de M5 | 0,71 R | 0,38 R | 0,37 R |
| Custo com stop de 2 ATR de M15 | 0,27 R | 0,15 R | 0,16 R |

R é o valor arriscado até o stop. Um stop curto de M5 entregaria até 71% do risco só em custo. **Por isso, M5 e M15 encontram e cronometram a entrada, mas o stop tem um tamanho mínimo viável.**

## 3. As três etapas

A separação pedida é viável e vira a estrutura do estudo:

| Etapa | Tempos | Pergunta | Saída |
|---|---|---|---|
| 1. Contexto | H4 e H1 | Em que ambiente o mercado está? | Alta, baixa ou sem direção |
| 2. Oportunidade | M15 e M5 | Há algo acontecendo agora que justifique entrar? | Direção da próxima hora e gatilho observado |
| 3. Decisão | Tudo | Vale operar? | Long, Short ou Aguardar, com plano e horizonte |

- **O contexto informa, mas não manda.** Uma operação contra H4 é permitida, desde que a análise diga por quê.
- **As três etapas ficam no mesmo fluxo.** Um debate para cada uma exigiria cerca de nove chamadas por caso, e a entrada chegaria tarde.

## 4. Mercado e dados

**Futuros perpétuos USDⓈ-M, e só eles.** Permitem Long e Short, a taxa de tabela é menor que a de spot, e o histórico de velas, funding e open interest é oficial e já está baixado. Short em spot exigiria empréstimo, sem histórico de custo aqui. O gravador atual lê velas de spot, então seus números não se misturam com estes.

### O histórico permite testar M5 e M15?

**Sim, para a leitura e para o caminho do preço. Não, para a execução fina.**

| Dado | Histórico | Decisão |
|---|---|---|
| Velas de 1 min | Nenhum minuto faltando, nos três ativos. Delas saem M5, M15, H1 e H4 | **Entra** |
| Agressão compradora e vendedora | Em cada vela de 1 min | **Entra,** em 5, 15 e 60 min |
| Open interest | A cada 5 min | **Entra,** com 5 min de atraso |
| Funding | Oficial, com hora da cobrança | **Entra,** a última taxa já cobrada |
| Spread e livro no topo | Sem histórico local do perpétuo | **Fora.** Custo vira hipótese |
| Notícias | Coleta desde nov/2026 | **Fora** |
| Calendário econômico | Eventos antigos sem hora de recebimento | **Fora** |
| Modelo de velas | Treinado até 05/11/2026 | **Fora.** Conhece o futuro dos casos |

**Limitações exatas do histórico:**

1. O spread e o slippage reais de cada entrada não são conhecidos. Em momentos rápidos, podem ser maiores que a hipótese.
2. Dentro de um minuto, não se sabe se o preço tocou primeiro o stop ou o alvo. Vale o stop.
3. Não há fila de execução. Todas as ordens são tratadas como a mercado.
4. Não se mede como a LLM se comporta em tempo real com três ativos ao mesmo tempo.
5. Livro, notícias e calendário, que pesam no day trade, ficam sem teste.

Esses pontos só podem ser medidos daqui para a frente. A seção 12 propõe como.

**Contra olhar o futuro:** cada dossiê guarda o horário do dado mais recente de cada fonte. Antes da rodada, um teste altera todos os dados posteriores ao instante e exige um dossiê idêntico.

## 5. Casos

- **Ativos:** BTCUSDT, ETHUSDT e SOLUSDT, no mesmo instante.
- **Período:** 01/05/2025 a 31/01/2026, depois do lançamento do qwen3 (abril de 2025). A data de corte do treino do modelo não foi conferida em fonte oficial.
- **Instantes:** um a cada 12 h 15 min, sempre num fechamento de M15. São **540 instantes e 1.620 casos**.
- **Motivo do intervalo:** percorre todos os quartos de hora do dia, e cada operação termina antes do próximo instante.
- **Nenhum caso é escolhido** por volatilidade, por resultado ou por parecer bom.

**Blocos protegidos:** fevereiro a julho de 2026 (confirmação) e de agosto de 2026 em diante (selado) não são lidos.

**Exposição prévia:** P1, P2, P4 e P5 já leram este período para outras hipóteses. Para este registro calculei só disponibilidade, volatilidade, custo, correlação, e frequência de planos e de sinais da regra. Nenhum acerto nem lucro foi calculado. Um resultado positivo, portanto, ainda precisa de dados novos.

## 6. O que os braços recebem

O mesmo dossiê, organizado em dois blocos:

- **Contexto (H4 e H1):** tendência, estrutura, volatilidade, posição em relação aos níveis, funding e variação do open interest em 1 h.
- **Agora (M15 e M5):** leitura de cada tempo; as últimas 8 velas de M15 e 12 de M5, com tamanho e volume relativos; agressão em 5, 15 e 60 min; variação do open interest em 15 min; rompimentos, varreduras, FVG e order blocks recentes.
- **Níveis** de M5, M15 e H1, com distância em ATR.
- **Fatos** calculados pelo código: estado dos tempos, tempos opostos e direção das evidências. Sai a lista de "condições de espera verdadeiras" da tese.4, que empurra para a espera.

### Cardápio de planos

O código monta até seis planos por lado, a partir dos níveis:

- **Entrada:** a mercado, no recuo ou no rompimento de um nível de M5, M15 ou H1, a até 1,5 ATR de H1 do preço.
- **Stop:** atrás de um nível, com folga de 0,1 ATR de M15. A distância é de pelo menos 3 vezes o custo da operação e de no máximo 2 ATR de H1.
- **Alvo:** o primeiro nível que paga 1,5 vez o risco depois do custo, a até 3 ATR de H1.

A LLM escolhe o plano e o horizonte, mas não inventa preço. Numa amostra de 135 instantes por ativo, houve ao menos um plano em 62% dos casos no BTC, 91% no ETH e 92% na SOL. Sem plano, o caso continua valendo para a leitura de direção.

**Limite desta escolha:** o resultado não pode ser melhor do que o cardápio. O relatório mostra em quantos casos havia algum plano lucrativo, para separar "a LLM não achou" de "não havia o que achar".

## 7. Braços

| Braço | Como decide |
|---|---|
| **A. Debate** | Bull propõe a melhor Long; Bear propõe a melhor Short; nenhum vê o outro. O juiz, com raciocínio ligado, aceita uma das propostas ou aguarda |
| **B. Chamada única** | Uma chamada com raciocínio ligado avalia os dois lados e dá as mesmas respostas do juiz |
| **C. Regra intraday** | Regra fixa, abaixo |

**Bull e Bear:** até cinco argumentos com ids de evidência, separados em contexto e agora, e um plano do seu lado com horizonte. Podem não ter argumentos nem plano. É proibido apresentar evidência contrária como favorável.

**Juiz e chamada única respondem, nesta ordem, com a mesma instrução:**

1. **Contexto:** alta, baixa ou sem direção, para as próximas 4 horas.
2. **Direção da próxima hora:** alta, baixa ou sem direção, com confiança de 50 a 95. É tratada como não calibrada.
3. **Gatilho:** o que se vê em M15 ou M5, com ids, ou "nenhum".
4. **Decisão:** Long, Short ou Aguardar.
5. **Se operar:** plano e horizonte de saída de 1, 2, 4 ou 8 horas.
6. **Se aguardar:** sem direção; confiança baixa; sem gatilho; contexto contra; obstáculo antes do alvo; stop ou alvo ruim; sem plano; outro.
7. **Do que a decisão depende** e **o que a faria mudar.**

**Regra sobre esperar, igual nos dois:** "Direção e oportunidade são perguntas diferentes. Conflito entre evidências não responde nenhuma das duas sozinho: pese os lados. Você pode ver alta ou baixa e não ver entrada. Aguardar é a resposta certa quando nenhum plano é adequado. Não escolha um plano só para operar."

**Regra intraday (C):**

- **Lado:** tendência de H1, se H4 não for oposta. Sem tendência em H1, vale a de H4. Sem nenhuma, aguarda.
- **Gatilho:** M15 não é oposto, e a última vela de M5 fechou a favor.
- **Plano:** o primeiro do lado, na ordem recuo, mercado, rompimento, com 4 horas de horizonte.
- **Direção declarada:** o próprio lado, mesmo sem gatilho.

Referências só descritivas: a regra H4 do rascunho anterior com os mesmos planos, sorteio entre os planos, sempre alta, sempre baixa e nunca operar.

### Orçamento e conferência

| | Debate | Chamada única |
|---|---|---|
| Modelo, temperatura e semente | qwen3:8b, 0 e 0 | Iguais |
| Contexto | 12.288 tokens | Igual |
| Teto de saída | 500 + 500 + 4.000 | 5.000 |
| Correção | No máximo uma, de 600 tokens | Igual |

- Tokens e tempo reais são relatados. O debate lê o dossiê três vezes, e esse custo também aparece.
- Se a chamada única usar menos de 70% dos tokens do debate, o ganho não é atribuído só à divisão de papéis.
- Erro que impede a leitura vira "sem direção". Erro só no plano vira "aguardar", e a direção continua valendo. Problema de redação é apenas aviso.
- Caso com falha continua na conta.

## 8. Execução simulada

Igual para todos os braços:

- **Atraso:** 5 minutos entre o fechamento da vela e a ordem. O debate leva cerca de 3 minutos por ativo, pelo que já foi medido. Se mais de 10% dos casos passarem de 5 minutos, o resultado principal passa a ser o de 10 minutos, para todos.
- **Gatilho:** espera de até 1 hora; entra na abertura do minuto seguinte ao toque.
- **Saída:** stop, alvo ou horizonte, com máximo de 8 horas. Stop e alvo no mesmo minuto contam como stop. Salto além do stop sai na abertura.
- **Taxa:** 5 bps por lado, sempre taker.
- **Slippage por lado, com spread:** 2 bps em BTC e ETH, 3 bps em SOL. Stop paga mais 5 bps.
- **Custo de ida e volta:** 14 bps em BTC e ETH, 16 bps em SOL.
- **Funding:** o real, quando a posição atravessa a cobrança.

O slippage é o dobro do usado nos estudos anteriores em BTC e ETH, e uma vez e meia em SOL. Mesmo assim, é hipótese.

## 9. Medidas

- **Principal, leitura:** acerto líquido da direção em 1 hora, por caso. Vale +1 se acertou, −1 se errou e 0 se disse "sem direção".
- **Principal, entrada:** R líquido por caso. Aguardar, ou gatilho que não veio, vale 0. O R por operação é mostrado junto.

| Dimensão | Medidas de apoio |
|---|---|
| Contexto | Acerto em 4 horas |
| Confiança | Acerto por faixa, Brier |
| Entrada | Acerto, ganho e perda médios, saída por stop, alvo ou tempo, por horizonte e tipo |
| Risco | Queda máxima em R, pior 5% das operações, sequência de perdas, exposição por lado |
| Frequência | Operações por semana, ativo e lado. **Informa, mas nunca conta como mérito** |
| Raciocínio | Espelhamento, afirmações falsas, se o juiz segue a ordem de fala |
| Sensibilidade | Custo em dobro e atraso de 10 minutos |

### Onde a análise se perde

As propostas de Bull e Bear são simuladas em todos os casos, mesmo quando o juiz recusa. Na chamada única, quando ela espera mas indicou direção, o código simula o plano que a regra C usaria naquele lado.

| Conclusão | Condição |
|---|---|
| Faltou **oportunidade** | Os planos do cardápio raramente dão lucro, para qualquer braço |
| Problema na **direção** | O acerto não supera o placebo |
| Problema na **confiança** | A direção supera o placebo, mas confiança de 70 ou mais não acerta mais que a menor |
| Problema na **proposta** | A direção supera o placebo, mas os planos dos defensores não superam o sorteio |
| Problema no **juiz** | As propostas recusadas renderam mais que as aceitas, com intervalo |
| **Esperar era certo** | As propostas recusadas tiveram limite superior abaixo de +0,10 R por operação |
| **Não dá para dizer** | Os demais casos |

Esse diagnóstico é exploratório e não aprova nada.

## 10. Dependência e amostra

**1.620 casos não são 1.620 provas.** Os movimentos de 1 hora dos três ativos têm correlação de 0,80 a 0,85. Juntos, no mesmo instante, valem pouco mais que uma observação.

- **Unidade de análise:** a semana inteira, com os três ativos. São 40 semanas.
- **Intervalo:** reamostragem de semanas, 10.000 sorteios, diferença pareada por caso. Conferência com blocos de duas semanas.
- **Placebo:** 2.000 embaralhamentos de datas, com os três ativos juntos.
- **Dois testes principais:** cada um usa nível unilateral de 2,5%, para somar no máximo 5%.

Chance de detectar uma vantagem real (simulação):

| Acerto real em 1 h | Chance | | Lucro real por operação | Chance, operando 25% dos casos |
|---|---|---|---|---|
| 50% | menos de 1% | | 0 R | 2% |
| 55% | 49% | | +0,10 R | 26% |
| 57% | 85% | | +0,20 R | 77% |
| 60% | 99% | | +0,25 R | 93% |

A conta supõe 75% de cobertura na direção e perda média de 0,20 R por operação nas referências. **Um lucro pequeno, de 0,10 R por operação, provavelmente terminaria como inconclusivo.**

**Por ativo:** BTC, ETH e SOL recebem as mesmas medidas e critérios, com intervalo, e depois o conjunto. Cada um sozinho tem poucos dados, então não há aprovação por ativo.

## 11. Critérios

Intervalos unilaterais de 97,5%. Referências: chamada única e regra intraday.

### Leitura

- **Aprovada,** se tudo valer:
  1. o limite inferior do ganho é maior que zero contra as duas referências;
  2. o ganho medido é de pelo menos 0,08 por caso, cerca de 55% de acerto falando em 75% dos casos;
  3. o acerto supera 97,5% dos placebos;
  4. o ganho é positivo nas duas metades do período e em pelo menos 2 dos 3 ativos.
- **Reprovada,** se o limite superior do ganho ficar abaixo de 0,08 contra pelo menos uma referência.
- **Inconclusiva,** nos demais casos.

### Entrada

- **Aprovada,** se tudo valer:
  1. o limite inferior do R líquido por caso é maior que zero;
  2. o limite inferior da diferença é maior que zero contra as duas referências;
  3. o R por operação medido é de pelo menos +0,10;
  4. o resultado segue positivo com custo em dobro e com atraso de 10 minutos;
  5. é positivo nas duas metades e em pelo menos 2 dos 3 ativos;
  6. a queda máxima não passa de 15 R;
  7. há pelo menos 100 operações, em pelo menos 25 semanas.
- **Reprovada,** se houver pelo menos 100 operações e o limite superior do R por operação ficar abaixo de +0,10.
- **Inconclusiva,** nos demais casos. Poucas operações não reprovam, porque aguardar é válido. O relatório mostra se esperar foi certo.

### O que cada resultado autoriza

| Leitura | Entrada | Próximo passo |
|---|---|---|
| Aprovada | Aprovada | Propor a fase em tempo real da seção 12 |
| Outra | Aprovada | Também propor a fase em tempo real, com a ressalva de que o ganho não veio da direção |
| Aprovada | Outra | O MNEME lê melhor, mas não converte. O diagnóstico orienta o próximo estudo |
| Inconclusiva | Inconclusiva | Nenhuma mudança. Nada é repetido nos mesmos casos |
| Reprovada | Sem aprovação | A divisão em papéis é abandonada com este modelo, sem ajuste de texto para passar |
| Inconclusiva | Reprovada | Este formato de entrada é abandonado |

- Se a chamada única vencer a regra e o debate não vencer a chamada única, o valor está em raciocinar, não em dividir.
- **Nada entra no motor.** Isso depende sempre do dono.
- **Anulação técnica:** mais de 5% de casos sem resposta em algum braço, ou falha no teste contra dados futuros.

## 12. Fase em tempo real, para o que o histórico não mede

É uma proposta. Ela exige registro próprio e nova aprovação, e nada dela começa com a aprovação do D1.

**D2a, medir o custo real (14 dias, sem LLM).** Grava o melhor preço de compra e venda do perpétuo, por dados públicos e sem chave. Calcula o custo de entrar e de sair por stop em momentos calmos e rápidos. Se o custo medido superar a hipótese, o resultado do D1 é recalculado com ele, sem rodar a LLM de novo.

**D2b, decidir ao vivo em sombra (pelo menos 60 dias e 200 operações).** Só se o D1 justificar.

- Decide às :15 e :45 de cada hora, longe do horário do gravador, com o atraso real de cada ativo na fila.
- Usa o spread do momento, e acrescenta livro, notícias e calendário com a hora de chegada.
- Registra a decisão antes do resultado, e nada é reescrito.
- Compara os mesmos braços, com análise por dia e critérios próprios.

Tudo ficaria em processo, pasta e banco próprios.

## 13. Uma única rodada

1. Implementar em pasta própria, `robo/estudos/tese/debate/`, com testes e cliente de LLM próprio.
2. Ensaio técnico com 12 casos de abril de 2025, fora do período. Serve só para formato, tokens e tempo. O resultado de mercado deles não é calculado. São permitidas até duas correções de formato.
3. Congelar código, textos, modelo e casos, com a impressão digital de cada um.
4. Rodar os braços A e B de cada caso em seguida, em ordem alternada.
5. Calcular resultados **só depois da última resposta**. Não há espiada no meio.
6. Uma interrupção retoma de onde parou, sem refazer respostas.

**Não serão alterados:** gravador oficial, C2, A1, motor, risco, configuração, tese.3 e tese.4.

**Convivência com o gravador:** os dois usam o mesmo Ollama neste Mac. O estudo pausa do minuto 0 ao 20 de cada hora e sempre que o gravador estiver rodando.

**Duração:** cerca de 130 horas de inferência, ou 8 a 9 dias corridos com as pausas. O Mac precisa ficar na tomada e sem dormir. O ensaio técnico confirma o tempo antes da rodada.

## 14. O que o D1 não responde

- Se o lucro sobrevive à execução real.
- Se livro, notícias e calendário melhoram a decisão.
- Se um modelo maior julgaria melhor.
- Se o resultado vale para spot, outros ativos ou operações de poucos minutos.
