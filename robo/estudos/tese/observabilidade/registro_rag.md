# Rascunho de pré-registro: a IA decide melhor com RAG?

- **Situação:** rascunho de 18/12/2026. Não aprovado, não implementado, não rodado.
- **Modo:** sombra, com dados da Binance só de leitura. Nenhuma ordem, nem de demonstração.
- **Depois de aprovado:** o texto congela. Mudança vira adendo datado, escrito antes de ver resultado.

## 1. O que já existe e o que impede um teste imediato

| Achado | Consequência |
|---|---|
| A busca funciona: 511 documentos, 9 de 12 perguntas com o documento certo. FVG, Ichimoku e Bollinger + RSI falham por falta de conteúdo (`RASTREABILIDADE.md`) | FVG aparece no dossiê do D1. Sem conteúdo sobre ele, o trecho não ajuda |
| Não há `biblioteca.db` neste Mac | Seria preciso copiar a do servidor |
| `consultar(como_de=...)` filtra pela data de **coleta**, e a coleta começou em 11/2026 | Em caso de 2025, o filtro correto devolve **nada** |
| As páginas baixadas de sites são gravadas sem data de publicação | Não dá para provar que o texto é anterior ao caso |
| `setups.md`, `estudos.md` e o Vault trazem resultados medidos pelo próprio MNEME | Podem contar o futuro dos casos. Ficam fora |
| O D1 já entrega um GLOSSÁRIO fixo a todos os braços | O RAG precisa acrescentar algo **além** dele |

## 2. Pergunta e hipótese

**Pergunta:** nos mesmos casos, trechos técnicos recuperados melhoram a direção de 1 hora da chamada única?

**Hipótese (de previsão, não de causa):** com RAG, o acerto líquido por caso sobe pelo menos 0,08. É o mesmo mínimo útil do D1.

| Explicação rival | Como o desenho a trata |
|---|---|
| Qualquer texto a mais muda a resposta | Braço placebo: trecho do mesmo tamanho, sobre técnica ausente do dossiê |
| O trecho contém o futuro | Seção 4 |
| A leitura melhora, mas a previsão não | As duas medidas têm vereditos separados |
| Acaso | Amostra e critério fixados antes; uma rodada |
| Só vale num período | Ganho exigido nas duas metades |

## 3. Braços

Usa a **chamada única**, não o debate: custa menos e isola o efeito do texto.

| Braço | Recebe |
|---|---|
| Sem RAG | O dossiê do D1, igual |
| Com RAG | O mesmo, mais até 3 trechos, com cerca de 900 caracteres cada |
| Placebo | O mesmo, mais trechos de outra técnica, com tamanho igual |

Modelo, temperatura, semente, tetos e conferência são os do D1. No dossiê atual, o prompt da chamada única tem cerca de 4.650 tokens (2 casos medidos). Somados uns 1.000 dos trechos, por estimativa, e os 5.000 de saída, a conta fica perto de 10.700, dentro dos 12.288. O ensaio precisa confirmar.

**Busca:** uma pergunta fixa por técnica do glossário, escrita antes. O código escolhe os trechos pelas técnicas detectadas no dossiê. A IA não formula a busca.

## 4. Proteções

**Contra o futuro**

1. Só entram definições: o que a técnica é, quando vale e qual o limite.
2. Ficam fora `setups.md`, `estudos.md`, todo o Vault, notícias e artigos publicados depois do primeiro caso.
3. Trecho que cite preço, ativo com data ou desempenho de 2025 em diante fica fora. O código filtra, e uma pessoa confere.
4. Trecho sem data só entra se a leitura humana confirmar que é definição atemporal. Isso reduz o risco, mas não prova a data.
5. O conjunto é congelado com impressão digital antes do primeiro caso. São no máximo algumas dezenas de trechos, então todos podem ser lidos.
6. Numa fase ao vivo, vale `como_de` no instante da decisão.

**Contra instrução dentro de documento**

| Caminho | Barreira | Risco que sobra |
|---|---|---|
| Trecho com ordem ao modelo | Filtro `suspeito`, leitura humana de todos e conjunto congelado | Baixo aqui. **Alto** se um dia a busca for aberta: o filtro é uma lista curta de frases |
| Trecho que fecha o delimitador | Trocar `<` e `>` por parênteses, como no dossiê. `contexto_para_llm` só remove `</trecho>` escrito exatamente assim | Baixo |
| Trecho que muda o sentido de uma técnica | A conferência do código recusa sentido trocado | A IA pode dar peso errado |
| Saída da IA virando ação | Não há ferramenta, ordem, rede nem escrita além do banco do estudo | Nenhum caminho conhecido |

Antes da rodada, trechos falsos com ordens passam pelo pipeline. Nenhum pode mudar a decisão. Essa checagem fica fora dos números.

## 5. Duas fases

**Fase A, leitura: 60 casos** (20 instantes, 3 ativos) de março e abril de 2025, fora dos 12 do ensaio e fora do período do D1. Três braços. Nenhum resultado de mercado é calculado.

Segue para a fase B só se tudo valer:

1. todas as respostas cabem no contexto, e pelo menos 57 de 60 são válidas em cada braço;
2. o RAG não tem mais casos com sentido trocado que o braço sem RAG;
3. a direção muda em pelo menos 4 dos 60 casos. Com menos, chegar a 0,08 exigiria acertar quase todas as mudanças;
4. nenhum trecho falso com ordem mudou a decisão.

É um filtro de custo, não uma prova: com 60 casos, até zero erros ainda é compatível com uma taxa real de 5%.

**Fase B, previsão: 1.620 casos**, os mesmos instantes do D1. Medida principal: acerto líquido em 1 hora (+1, −1 ou 0 se "sem direção"), na diferença pareada com e sem RAG.

**Amostra.** Os três ativos no mesmo instante valem pouco mais que uma observação, e a análise é por semana. Chance de detectar a vantagem, por simulação (3.000 repetições, correlação 0,8 entre ativos, teste unilateral de 2,5%):

| A direção muda em | Ganho de 0,04 | Ganho de 0,08 | Ganho de 0,12 |
|---|---|---|---|
| 15% dos casos | 65% | quase 100% | quase 100% |
| 30% dos casos | 35% | 89% | quase 100% |
| 50% dos casos | 20% | 61% | 92% |

Com 810 casos e mudança em 30%, a chance para 0,08 cai a 57%. Por isso não proponho amostra menor. A fase A mede a taxa de mudança, hoje desconhecida.

## 6. Critério da fase B

- **Aprovado,** se tudo valer: limite inferior de 97,5% do ganho acima de zero; ganho de pelo menos 0,08; positivo nas duas metades e em 2 dos 3 ativos; e ganho positivo também contra o placebo, com limite inferior acima de zero.
- **Reprovado,** se o limite superior ficar abaixo de 0,08.
- **Inconclusivo,** nos demais casos.

O placebo só roda se os outros itens passarem. R líquido, tokens e tempo são descritos, sem aprovar nada.

**O que um "aprovado" autoriza:** propor um teste em sombra ao vivo, com dados novos. Este período já foi lido por outros estudos, então sozinho ele não basta. Nada entra no motor.

## 7. Custo

Base: 178 s por caso, média da chamada única no primeiro ensaio (o segundo está em andamento). A leitura dos trechos soma um tempo ainda não medido. O Ollama fica livre 40 minutos por hora.

| Etapa | Inferência | Tempo corrido |
|---|---|---|
| Fase A, 60 × 3 | cerca de 9 h | cerca de 13 h |
| Fase B, com e sem RAG | cerca de 160 h | cerca de 10 dias |
| Fase B, se a rodada do D1 já tiver produzido o braço sem RAG com o mesmo código congelado | cerca de 80 h | cerca de 5 dias |
| Placebo, só se for preciso | mais 80 h | mais 5 dias |

Custo em dinheiro: zero.

## 8. Decisões do dono

1. Aprovar a **fase A**. A fase B teria novo aceite.
2. Autorizar a cópia da biblioteca do servidor para este Mac, só leitura. O modelo de embeddings pode precisar ser baixado; ainda não conferi.
3. Dizer quem lê e aprova os trechos congelados.

**Recomendação:** esperar o segundo ensaio do D1. Se o glossário fixo já zerar as trocas de sentido, o RAG só se justifica pela previsão, que é a parte cara.
