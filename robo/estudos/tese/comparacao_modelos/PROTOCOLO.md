# Comparação de modelos nos 12 casos do ensaio 3

Escrito em 19/12/2026, antes de qualquer resposta de outro modelo. Os resultados do Qwen no ensaio 3 já eram conhecidos. **Nada aqui mede lucro.**

## Pergunta

Os erros do ensaio 3 vêm em parte da capacidade do `qwen3:8b`? Se sim, outro modelo, com as mesmas instruções, erra menos fatos e explica melhor os sinais contrários.

Explicações rivais: o dossiê ou as instruções confundem qualquer modelo; o acaso, porque são 12 casos; o limite de tamanho da resposta, que cortou 2 respostas do Qwen.

## O que fica igual

- Os 12 dossiês são copiados do registro do ensaio 3, e a cópia é conferida por hash.
- Instruções, Bull/Bear/Juiz, chamada única, uma correção por braço, conferência e esquema do JSON vêm de `debate_v3`, importados sem mudança.
- Nenhuma instrução é adaptada a um modelo.

## O que não dá para igualar

| Diferença | Qwen local | Gemini pela API |
|---|---|---|
| Temperatura e semente | 0 e 0 | Enviadas, mas o Helium ignora a temperatura: pode variar entre execuções |
| Raciocínio | ligado no Juiz e na única, desligado nos defensores e na correção | padrão do modelo onde o Qwen raciocina, nível mínimo onde não raciocina |
| Limite de saída | o do ensaio 3 | 32.768 tokens: o raciocínio conta no limite, e o corte mediria orçamento, não capacidade |
| Tamanho máximo dos textos | imposto | não imposto pela API: o excesso é contado |

O consumo de tokens é sempre relatado, e também quantas respostas passariam do limite do Qwen.

## Medidas

1. **Automáticas, com `debate_v3/medir.py`:** sentido trocado, tempo gráfico trocado, contrárias omitidas, invalidação já acontecida, confiança acima do sustentado, entradas recusadas, erros e correções. Também: preço citado que não existe no dossiê.
2. **Leitura às cegas** das contrárias explicadas, em todas as decisões. As fichas de todos os modelos, inclusive o Qwen, são embaralhadas e sem nome de modelo. Cada uma recebe: fato errado (sim ou não), só a força errada (sim ou não), específica e correta (sim ou não). Fato errado é afirmação que o dossiê contradiz.
3. **Teses, também às cegas:** lado compatível com as evidências, motivo da espera verdadeiro, plano compatível.
4. **Confiança:** média declarada por faixa de qualidade das evidências. Informativa é a que sobe com a qualidade.
5. **Operação:** tempo, tokens, memória, erros, esperas por limite de acesso.

## Como decidir

Medida principal: fração das contrárias explicadas com fato errado, nos dois braços juntos. Comparação com o Qwen pareada por caso, com intervalo de 95% por reamostragem dos 12 casos.

- **Trocar** é sugerido se o intervalo da diferença ficar inteiro a favor do outro modelo, a fração de explicações específicas e corretas também for maior e nenhuma falha crítica piorar (sentido trocado, invalidação acontecida, entrada sem plano).
- **Manter** é sugerido se a diferença for pequena ou a favor do Qwen.
- **Combinar** só é sugerido se modelos diferentes forem melhores em partes diferentes do trabalho.
- Intervalo que cruza o zero é **inconclusivo**, e isso é dito.

Com mais de um modelo novo, o intervalo é corrigido pelo número de comparações (Bonferroni).

## Repetição do Qwen

O Qwen roda de novo os 12 casos por este programa. Isso confere se o programa reproduz o ensaio 3 e mede memória. Se houver diferença, ela é o ruído mínimo da comparação.

## Limites conhecidos

- São 12 casos, de 4 momentos e 3 ativos que andam juntos: a amostra efetiva é menor que 12.
- Os casos são de 2025: um modelo recente pode ter visto esse período no treino. Isso afeta menos a leitura do dossiê que a direção.
- A leitura às cegas é feita por uma IA (Claude), que pode reconhecer o estilo de um modelo.
- No acesso gratuito, o Google pode usar o conteúdo enviado para melhorar produtos. Só vão dados públicos de mercado e as instruções do debate.
- Resposta de modelo é dado: não vira ordem, comando nem configuração.

## Adendo 1: Gemma 4 31B (20/12/2026, antes de qualquer resposta dele)

O dono pediu um caminho gratuito para uso contínuo. O `gemma-4-31b-it` usa a mesma API e a mesma chave.

- Mesmos 12 casos, instruções, esquema, régua e critério de decisão. Nada é adaptado a ele.
- As fichas dele são lidas com as mesmas notas, gravadas antes das contas. Os resultados do Qwen e do Gemini já são conhecidos, e só as fichas do Gemma são novas: **esta leitura não é cega**.
- São duas comparações com o Qwen: o intervalo passa a ser de 97,5% (Bonferroni).
- Também se compara com o Gemini Helium, como referência de qualidade.
- Para uso contínuo contam ainda: recusas por cota, tempo por resposta e respostas sem JSON válido.
- **Raciocínio:** numa pergunta simples de prova, o Gemma não raciocinou no padrão. No Juiz e na chamada única, onde o Qwen e o Gemini raciocinam, ele usa o nível `high`. Nos defensores e na correção, `minimal`, como o Gemini.
- **Limitação achada nas provas, antes dos casos:** com o esquema JSON exigido pela API, o Gemma não raciocina, nem no nível `high`; sem o esquema, raciocina. A rodada mantém o esquema, igual para todos. O resultado vale para "Gemma sem raciocínio, neste formato", e não para o máximo do modelo.
- Com lotação (503), o programa é reiniciado depois de 5 minutos, até 8 vezes, e continua do mesmo ponto. As recusas são contadas.

## Adendo 2: Qwen3.5 9B local (20/12/2026, antes de qualquer resposta dele)

O Gemma gratuito ficou quase sempre recusado por lotação (503). O dono autorizou baixar e testar o `qwen3.5:9b` (Ollama, 6,6 GB, licença Apache).

- Mesmos 12 casos, instruções, esquema, régua, opções do Ollama e critério de decisão. Nada é adaptado a ele.
- A leitura das fichas dele também não é cega, pelo mesmo motivo do Adendo 1.
- Com o Gemma, são duas comparações com o Qwen3 8B: o intervalo continua em 97,5%, mesmo que o Gemma não termine.
- Para uso contínuo contam ainda: tempo por resposta, memória, uso de troca e respostas cortadas ou sem JSON válido.
- **Prova antes dos casos:** com o esquema JSON, ele raciocina quando pedido (1.283 tokens, conta certa) e não raciocina quando não pedido. O Ollama baixou para este Mac a variante `d63f830f28d5`, de 7,6 GB, executada com MLX.

## Ocorrências durante as rodadas (20/12/2026, 14h35)

- **Gemma 4 31B, inconclusivo:** esgotou os 8 inícios previstos com 3 de 24 respostas prontas (caso 1 completo e a chamada única do caso 2). Todas as paradas foram 503. Não há amostra para julgar a qualidade.
- **Qwen3.5 9B, limite de saída:** nas 7 primeiras respostas, a etapa com raciocínio bateu no teto do ensaio 3 (4.000 tokens no Juiz, 5.000 na chamada única) e foi cortada. O JSON final veio da correção, que roda sem raciocínio. A rodada segue sem mudança. O Gemini teve teto de 32.768 tokens, e essa diferença precisa constar na comparação.

## Adendo 3: Qwen3.5 9B com teto maior (21/12/2026, antes de rodar)

O dono pediu um teste curto para separar o modelo do limite de saída.

- Só as chamadas com raciocínio (Juiz e chamada única) têm o teto de **32.768 tokens**, o mesmo do Gemini. O contexto do Ollama vai a 40.960 para caber o dossiê. Defensores e correção ficam iguais. Instruções, esquema e código do ensaio 3 não mudam.
- **Casos, escolhidos antes de ver qualquer resposta nova:** os dois primeiros da ordem da rodada, BTC e ETH de 20/01/2025 06:45. A escolha não depende dos erros da rodada anterior.
- **Perguntas:** a resposta ainda é cortada? Quanto tempo leva? A leitura melhora nos mesmos casos? São 2 casos: serve para decidir se vale uma rodada completa, e não para trocar o modelo.
- **Ocorrência (21/12, 20h46):** o primeiro Juiz passou dos 900 s de espera do cliente local, que desistiu antes da resposta. Isso já mostra mais de 15 minutos por chamada. Só a espera do cliente sobe para 3.600 s, e o teste é retomado do mesmo ponto.
