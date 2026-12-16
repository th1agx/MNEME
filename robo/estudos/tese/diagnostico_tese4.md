# Diagnóstico da tese.4: um fator por vez

Pré-registro de 2026-12-17, às 07:20 (Brasília), antes de rodar. Ainda não está em commit.

Não é versão nova, não vai para o gravador e não é integrado. O objetivo é separar o que é limite do modelo do que é forma do pedido, como sugeriu a `analise_erros_tese4.md`.

## Casos

São os dossiês da tese.2 que o gravador oficial gravou depois de 2026-12-16 22:00 UTC: 15 casos, de 23:00 de 16/12 a 09:00 de 17/12. Foram lidos de uma cópia do banco feita às 07:15 (sha256 `d64f3a632635ebbdfc38d618a9daadfb8906fb3ce7c3b8c6aa2a7b281a9688f2`) e congelados em `dados/tese/casos_c.json`. Nenhum foi visto na análise nem no desenho da tese.4.

Com 15 casos, só uma diferença grande vale como indício. O script pode rodar de novo em casos novos para confirmar.

## Variantes

Todas usam o `qwen3:8b`, com temperatura 0, seed 0, o mesmo dossiê da tese.4 e a mesma conferência. Cada variante muda **um** fator em relação à base:

| Variante | O que muda |
|---|---|
| `base` | Nada: a tese.4 como rodou em 16/12 (raciocínio desligado). |
| `raciocinio` | Liga o modo de raciocínio do qwen3 (`think: true`), com até 6.000 tokens de saída. |
| `tese_primeiro` | No JSON, a tese vem antes das listas. Uma linha no prompt manda escrever a tese primeiro. |
| `definicoes` | Um parágrafo no prompt define lateral (range medido), indefinida (sem leitura), neutro e conflito (só alta contra baixa). Diz também que um tempo lateral pesa contra uma tese de tendência, mas não é a favor do lado oposto, e que se cita na tese, não nas listas. |

O modelo maior fica de fora, porque exige baixar outro modelo. Isso depende de autorização à parte.

## Medidas

- **M1:** tempos laterais ou indefinidos postos em alguma lista (fração das evidências e número de respostas).
- **M2:** evidências postas contra as duas hipóteses.
- **M3:** respostas em que uma hipótese é espelho da outra.
- **M4:** respostas aceitas pela conferência da tese.4.
- **M5:** respostas com classificação falsa pela auditoria da tese.4. A auditoria lê "não há conflito" como afirmação de conflito, e isso fica anotado.
- **M6:** números do dossiê e ids de evidência citados por tese.
- **M7:** incoerência interna: o texto nega conflito e a lista tem conflitos, ou o texto afirma conflito e a lista está vazia.
- **M8:** segundos por resposta.

## Leitura, escrita antes

Um fator conta como indício de causa se reduzir M1 à metade ou menos, em relação à base, sem piorar M5 nem M6. Isso é indício, não prova: com 15 casos, a confirmação exige casos novos.

- Se só `raciocinio` ou `tese_primeiro` reduzirem M1, o problema estava na forma de pedir o raciocínio.
- Se só `definicoes` reduzir, faltava dizer o conceito.
- Se nenhuma reduzir, fica mais forte a hipótese de limite do modelo, e o teste com o modelo maior passa a ser o próximo passo.

Entre o minuto 4 e o 20 de cada hora, a rodada pausa por causa do gravador. Uma resposta com raciocínio só começa entre o minuto 20 e o 50.

## Resultado (17/12/2026)

Rodada completa: 15 casos × 4 variantes = 60 respostas, sem falha de execução. Respostas e raciocínios em `dados/tese/diagnostico_tese4.jsonl`.

| Medida | base | raciocinio | tese_primeiro | definicoes |
|---|---|---|---|---|
| M1 tempos neutros postos em listas | 3/21 (2 respostas) | 1/21 (1) | 0/21 (0) | 1/21 (1) |
| M2 contra as duas | 2 | 1 | 1 | 2 |
| M3 espelhadas | 11 | 9 | 14 | 10 |
| M4 aceitas | 7 | 6 | 5 | 2 |
| M5 com falsa | 4 | 1 | 1 | 4 |
| M6 números por tese | 0 | 0,2 | 0,67 | 0,13 |
| M6 ids por tese | 7,13 | 6,4 | 7,67 | 7,8 |
| M7 incoerentes | 1 | 0 | 0 | 0 |
| M8 segundos | 24,6 | 121,9 | 28,0 | 24,7 |

### Leitura pela regra escrita antes

- Pela letra da regra, as três variantes reduzem M1 à metade ou menos sem piorar M5. Em M6, só `raciocinio` perde um pouco de ids (7,13 para 6,4), mas ganha números.
- O resultado não separa as causas. Nestes 15 casos, a base errou pouco em M1: 3 de 21 neutros, contra cerca de 25% na comparação anterior. Uma diferença de 3 para 0 ou 1 cabe no acaso.
- O sinal mais claro está em M5. As respostas com classificação falsa caem de 4 para 1 com `raciocinio` e com `tese_primeiro`, mas continuam em 4 com `definicoes`. Isso aponta, como indício, para a forma de pedir o raciocínio, e não para a falta do conceito.
- Custos e efeitos colaterais:
  - `raciocinio` leva cerca de 5 vezes mais tempo (122 s) e pensa em inglês.
  - `tese_primeiro` aumenta as hipóteses espelhadas (14 de 15).
  - `definicoes` aceita menos respostas (2), por recusas de lado e de distância sem número.
- Em M4, a maior parte das recusas das variantes vem da regra "proximidade ou distância sem número". Isso vem do filtro e não indica erro de leitura do mercado.
- Conclusão: o resultado não confirma a hipótese de limite do modelo. A forma do pedido segue como a candidata principal. Para confirmar, são necessários mais casos com tempos laterais ou indefinidos.

### Adendo (18/12/2026)

Os resultados acima ficam como estão. Duas coisas não tinham sido ditas:

- **As 60 respostas escolheram "aguardar"**, em todas as variantes e em todos os casos, embora houvesse planos disponíveis. O diagnóstico mede a classificação das evidências, e não a capacidade de decidir.
- A recusa por "distância sem número" responde por 20 das 40 recusas no total (18 das 32 fora da base).

`tese_primeiro` não é declarada vencedora: são 15 casos, com 14 hipóteses espelhadas. A continuação está em `agentes_de_referencia.md`.
