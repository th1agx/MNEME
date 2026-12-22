# Nota: fine-tuning do modelo local

18/12/2026. Só análise. Nada foi instalado, baixado ou treinado.

**Conclusão: não agora.** O erro conhecido é de leitura, mudar o texto do pedido custa menos, e não há exemplos corrigidos.

## O que ele melhoraria

| Melhoraria | Não garante |
|---|---|
| Sentido das técnicas, neutralidade, formato do JSON, respostas mais curtas | Prever o preço. Treinar com o resultado das operações ensinaria ruído e o passado |

## O que existe

| Material | Quantidade | Serve para treinar? |
|---|---|---|
| Respostas da tese guardadas | 258, sobre cerca de 70 situações repetidas | Não como estão: são saídas, não correções |
| Respostas da IA no primeiro ensaio do D1 | 24 | Servem para achar erros |
| Trocas de sentido achadas nele | 15 em 37 menções, em 7 respostas | Falta a versão certa de cada texto |
| Pares erro e correção gravados | 3, todos por corte no teto | Não ensinam leitura |
| **Exemplos revisados e corrigidos por uma pessoa** | **0 encontrados** | |

O código já sabe o sentido certo de cada evidência. Dá para gerar sozinho a parte declarada da resposta. O texto livre e o peso dado a cada sinal ainda precisam de revisão humana.

## O que seria preciso

- **Treino:** de 300 a 500 respostas corrigidas, com dossiês variados. É estimativa minha, não medida.
- **Conteúdo:** os dois lados, casos neutros, sinais em conflito e casos em que aguardar é certo, em proporção parecida com a real.
- **Prova:** pelo menos 110 casos separados por braço, nunca usados no treino, para detectar uma queda de 15% para 5% de respostas com erro (80% de chance, unilateral de 5%).
- **Separação:** nenhum caso do período do D1 nem dos blocos protegidos, e nenhum resultado de mercado no texto.

## Cabe neste Mac?

**Talvez, e apertado. Não foi medido.** É um M5 com 16 GB.

- O caminho seria um ajuste leve (LoRA) sobre o modelo em 4 bits.
- Cada exemplo tem perto de 6.000 tokens (4.600 lidos e 1.400 escritos). Isso pesa na memória, e talvez exija um dossiê menor ou um modelo menor.
- Não pode rodar junto com o Ollama, então pararia o gravador e o estudo.
- Custo em dinheiro: zero. Mas exige instalar ferramenta e baixar pesos, o que precisa de permissão.
- O resultado é outro modelo: o D1 e as medidas antigas não valem para ele.

## O que faria valer a pena

Todas as condições:

1. o dossiê corrigido ainda deixa sentido trocado em mais de 5% das menções com lado, em casos novos;
2. mudar texto, esquema e conferência já foi tentado, e o erro continua;
3. há 300 exemplos revisados e um conjunto de prova separado;
4. leitura errada comprovadamente piora a decisão;
5. um teste curto mostra que o treino cabe na memória.

**O que fazer desde já, sem custo:** o relatório de observabilidade conta os erros. Quando uma pessoa corrigir um texto, guardar o par erro e correção. O conjunto nasce do uso.
