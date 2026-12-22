# Segundo ensaio do D1: significado das técnicas

18/12/2026. Os mesmos 12 casos do primeiro ensaio, com as regras do Adendo 3. O código não mudou durante o ensaio (impressão conferida no fim). Nenhum resultado de mercado foi calculado.

## Resultado

**O critério registrado não foi cumprido pela contagem automática.** Ela marcou 5 trocas em 40 menções (12,5%), e o limite era 5%. Na leitura manual, 2 são reais (5%), no limite. A inversão caiu muito, mas a leitura não está aprovada: apareceram outros erros.

| | Ensaio 1, debate | Ensaio 2, debate | Ensaio 1, única | Ensaio 2, única |
|---|---:|---:|---:|---:|
| Trocas marcadas no texto livre | 9 de 25 | 3 de 35 | 6 de 12 | 2 de 5 |
| Reais, na leitura manual | 9 | 0 | 6 | 2 |
| Sentido declarado trocado, antes da correção | não existia | 0 de 66 | não existia | 1 de 65 |
| Respostas cortadas | 1 | 0 | 2 | 0 |
| Correções | 1 | 1 | 2 | 2 |
| Long, Short, Aguardar | 0, 4, 8 | 6, 4, 2 | 3, 2, 7 | 4, 2, 6 |
| Tempo médio por caso | 170 s | 213 s | 178 s | 110 s |

As 5 marcações do ensaio 2:

- **2 falsas** (SOL 03/04, Bear): "falta de confirmação de alta" estava certo.
- **1 erro de nome** (ETH 17/04, Juiz): escreveu "rompimento de resistência" para um falso rompimento. O lado, baixa, estava certo.
- **2 reais** (SOL 03/04, única): ao corrigir o plano, a IA mudou de Short para Long e manteve o gatilho de baixa. O código recusou, e o caso ficou em Aguardar.

A outra troca, declarada, foi uma LTA de alta lida como baixa (BTC 17/04, única). A correção resolveu.

Nenhuma decisão final de entrada se apoiou em sentido trocado.

## Erros que a conferência atual não pega

Contados depois de ver as respostas. São exploratórios e não fazem parte do critério.

| Erro | Debate | Única |
|---|---:|---:|
| **Condição já presente.** Diz "mudaria se" acontecesse algo que já estava no dossiê (leitura manual) | 6 de 10 entradas | 2 de 6 |
| **Só um lado.** Entra sem listar nenhum sinal contrário, embora houvesse | 5 de 10 entradas | 0 de 6 |
| **Tempo trocado.** Atribui ao M15 um sinal do M5 (medido por código) | 5 de 56 leituras | 1 de 49 |

- **SOL 25/04, debate:** Long com confiança 85, sem listar os 6 sinais de baixa. Disse que mudaria se o MACD de M15 ficasse abaixo do sinal, e ele já estava.
- **ETH 25/04, debate:** Short sem listar os 5 sinais de alta. Disse que mudaria se a alta de H4 voltasse, e H4 já estava em alta.
- **ETH 03/04, debate:** disse que H1 apontava para alta. A estrutura e o MACD de H1 eram de baixa.

**Plano do lado errado.** Os dois casos são o SOL de 03/04. Não havia nenhum plano Short viável, e o formato ainda deixava a IA responder Short. É falha do nosso formato, além da IA.

## LTA, LTB e Fibonacci

- **LTA e LTB:** a IA passou a usá-las, com o lado certo, salvo a LTA citada acima.
- **Fibonacci:** quase não foi citado. O Bear o usou uma vez como reforço, junto de uma LTB provisória (SOL 25/04). Nenhum Juiz se apoiou nele. Nenhuma evidência sem direção recebeu lado declarado.

## Mais entradas

As entradas do debate passaram de 4 para 10 em 12 casos, com confiança declarada de 75 ou 85. Nada aqui mostra se são boas: a confiança não está calibrada, e metade delas não lista o outro lado. A hipótese é que sinais com lado explícito facilitam montar um caso. Isso não foi testado.

## Limites

- São 12 casos, os mesmos que motivaram a correção.
- A leitura manual foi feita por quem escreveu a correção, sem segundo avaliador.
- Ler certo não é prever certo.

## Correções propostas, antes da rodada

1. O formato só aceita Long ou Short quando existe plano daquele lado.
2. Para entrar, a IA precisa citar o sinal contrário mais forte, quando houver, e dizer por que ele pesa menos.
3. "Mudaria se" vira escolha de evidência e condição, e o código confere se ela já aconteceu.
4. Cada leitura traz o tempo gráfico preenchido pelo código, não pela IA.
5. Novo ensaio com 12 casos **inéditos**, fora do período da rodada, com estas medidas no critério.

A rodada de 1.620 casos levaria cerca de 145 horas de inferência no ritmo deste ensaio. Continua parada.
