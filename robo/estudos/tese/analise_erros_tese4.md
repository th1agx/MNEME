# Por que a tese.4 erra: análise com as respostas já coletadas

17/12/2026. Usa só `dados/tese/comparacao_tese4.jsonl`: 81 respostas da tese.4 e 81 da tese.3, nos conjuntos A (12 situações) e B (69 dossiês do gravador). Nenhum modelo foi rodado de novo, nenhum prompt foi mudado, nada foi integrado. Os scripts de contagem ficaram fora do Git.

"Direção certa" abaixo quer dizer "igual à regra do código da tese.4". A seção 2 mostra que essa regra também erra.

## 1. Onde a LLM acerta direção e neutralidade

Cada evidência de cada resposta foi conferida: em que lista a LLM a pôs, contra a direção que o código deu.

| Evidência | Casos | Lado certo | Lado trocado ou nos dois | Neutra posta num lado | Omitida |
|---|---|---|---|---|---|
| Tempo com `tendencia=alta` | 12 | 12 | 0 | | 0 |
| Tempo com `tendencia=baixa` | 122 | 120 | 2 | | 0 |
| Modelo de velas, probabilidade acima de 0,5 | 82 | 82 | 0 | | 0 |
| Modelo de velas, probabilidade abaixo de 0,5 | 34 | 30 | 4 | | 0 |
| Fluxo com agressão positiva | 39 | 36 | 0 | | 3 |
| Fluxo com agressão negativa | 30 | 24 | 6 | | 0 |
| Técnicas mistas | 77 | 65 | 0 | | 12 |
| Calendário (sem direção) | 81 | | | 3 | 78 |
| Notícias (sem direção) | 81 | | | 2 | 79 |
| Tempo lateral | 44 | | | 10 (23%) | 34 |
| Tempo indefinido | 146 | | | 38 (26%) | 108 |

- **Quando a direção está escrita como palavra** ("tendencia=baixa", "fvg=alta"), o acerto fica perto de 100%.
- **Quando a direção vem de um número** (probabilidade abaixo de 0,5, agressão negativa), o erro sobe para 12% a 20%. A seção 2 mostra que a maior parte desses "erros" é leitura razoável.
- **Neutralidade de fonte externa** (calendário vazio, zero notícias): a LLM acerta 97%.
- **Neutralidade de tempo gráfico** (lateral ou indefinido): a LLM erra 1 em cada 4. É aqui que está o problema.

## 2. Por que tempos neutros viram direcionais

**a) Em quase metade dos casos, a "neutra" foi posta contra as duas hipóteses.** Das 48 vezes em que um tempo lateral ou indefinido entrou numa lista, 22 foram "contra a alta e contra a baixa". É a única forma que o esquema dava de dizer "este tempo está em range e pesa contra qualquer tese direcional". Em trading, essa leitura é correta: lateralidade enfraquece uma tese de tendência. O nosso esquema só tinha alta e baixa, sem lugar para "range" nem para "neutra, mas relevante".

**b) A mesma ideia explica o erro da tese.3.** Lá, a LLM dizia "conflito entre os tempos" quando um tempo era lateral ou indefinido e outro era de baixa (9 de 12 no conjunto A). Para o código, conflito é só alta contra baixa. Para o modelo, conflito é "não estão alinhados". Duas versões, a mesma diferença de conceito. Os dois "erros" são uma definição nossa que não foi dita ao modelo, não uma inversão de direção.

**c) Quando faltam evidências direcionais, a LLM preenche as listas.** Esta é a proporção de respostas que puseram algum tempo neutro num lado, pelo número de evidências com direção no dossiê:

| Evidências com direção | 2 ou menos | 3 | 4 | 5 | 6 ou mais |
|---|---|---|---|---|---|
| Neutra posta num lado | 5 de 7 | 3 de 6 | 5 de 16 | 6 de 22 | 2 de 30 |

O pedido tem quatro listas para preencher (a favor e contra de alta e de baixa). Com pouco material, o modelo enche as listas com o que há.

**d) Nas 26 vezes em que a neutra foi para um lado só, os subcampos quase não explicam a escolha.** A estrutura do tempo concordou com o lado escolhido em 7 e discordou em 5; não havia estrutura em 14. O sinal do MACD concordou em 15 e discordou em 11. É quase acaso. Esta parte é erro do modelo, sem leitura que a sustente.

**e) As "trocas de lado" mostram que a regra do código é mais pobre que a leitura da LLM.** Exemplos:

- **Fluxo:** em 5 dos 6 casos, a agressão era negativa, mas o desequilíbrio do livro era positivo, e a LLM pôs o fluxo dos dois lados. O fluxo era de fato misto. A regra do código olhava só a agressão.
- **Tempo gráfico:** dois tempos com `tendencia=baixa` tinham MACD positivo e RSI 54, e a LLM os tratou como mistos.
- **Modelo de velas:** probabilidades de 0,499 e 0,488 foram tratadas como empate.

Nesses casos o código é que simplificou demais.

**f) As hipóteses não são construídas, são espelhadas.** Em 56 de 81 respostas, a hipótese de baixa é a cópia invertida da de alta. O pedido gerou listas, não duas teses independentes.

## 3. O formato do dossiê atrapalha?

Atrapalha em pontos específicos. O tamanho não é o problema: o pedido tem cerca de 6.000 caracteres, longe do limite de contexto de 8.192 tokens, então nada foi cortado.

- **Um tempo "lateral" chega cheio de números com direção.** Exemplo: "H1: tendencia=lateral, estrutura=topos e fundos mais baixos, macd_hist=-82, rsi_14=35". O rótulo diz neutro e o resto da linha diz baixa. O dossiê não explica o que pesa mais nem o que "lateral" e "indefinida" querem dizer: o primeiro é range medido; o segundo, falta de leitura.
- **Os números vêm crus**, sem escala: adx, rsi, macd_hist com 6 casas, desequilíbrio do livro. O modelo tem de saber sozinho que macd_hist=-82 em BTC é pequeno e que 0,488 é quase empate.
- **O bloco de fatos ficou no fim**, longe das evidências, como uma lista de ids ("E3: sem direção"). Isso convida a raciocinar por id.
- **Os planos e os 17 níveis vêm antes do pedido de análise.** Isso pode puxar a atenção para a decisão antes da leitura. Os dados não permitem medir esse efeito.

## 4. Capacidade do modelo ou forma do pedido?

Pelos dados, **a maior parte vem da forma do pedido e da nossa taxonomia**. Uma parte menor é limite do modelo. Sem experimento controlado não dá para separar com certeza.

**Sinais de que é a forma do pedido:**

- **O raciocínio está desligado.** O cliente manda `think: False` (`mneme/analista.py`, linha 75). O qwen3 tem um modo de raciocínio, e nós o desligamos.
- **A ordem é a inversa da de um analista.** O esquema força o JSON a começar pelas listas de evidências e a terminar na tese. O modelo classifica antes de raciocinar, e o texto vira justificativa do que já foi preenchido, que é o que você quer evitar.
- **Os erros seguem o formato.** O padrão "contra as duas hipóteses" (22 casos), o enchimento das listas quando falta material (seção 2c) e o espelhamento (56 de 81) aparecem por causa de como o pedido foi montado.
- **A noção de conflito não foi dita.** O erro repetido nas duas versões é de definição: dizer ao modelo o que é conflito e o que é neutro não foi tentado sem, ao mesmo tempo, mudar outras coisas.

**Sinais de limite do modelo (8B, sem raciocínio):**

- As 26 neutras postas num lado só, sem subcampo que as sustente (seção 2d).
- Descrições inventadas, como "volume relativo alto" com 0,53.
- A frase "falta de conflito direto" ao lado de conflitos que o próprio modelo listou.

Isso é incoerência interna, típica de modelo pequeno respondendo de uma vez.

**Como separar de verdade:** um diagnóstico, não uma versão nova. Mudar um fator por vez, em casos novos do gravador:

- raciocínio ligado ou desligado;
- tese antes ou depois das listas;
- com ou sem a definição de neutro e de conflito;
- o mesmo pedido num modelo maior.

Se o erro cair com raciocínio ligado e a tese primeiro, o problema era o pedido. Se não cair em nenhuma variação e só cair no modelo maior, é capacidade.

## 5. Por que sumiram preços e níveis

| Por tese | tese.3 | tese.4 |
|---|---|---|
| Ids de evidência (E1, E2...) | 0 | 6,9 |
| Ids de nível (N1, N2...) | 0,9 | 1,3 |
| Números do dossiê | 1,4 | 0,2 |
| Tamanho do texto (caracteres) | 150 | 424 |

A tese.4 escreve quase três vezes mais, mas em ids. As causas estão no pedido:

- **O pedido só fala em ids.** O esquema, as listas, os conflitos, o bloco de fatos e o próprio prompt ("o que favorece cada lado, o conflito que pesa") falam em E1, E3. O texto seguiu o mesmo vocabulário.
- **A instrução que pedia número foi tirada.** A tese.3 dizia "quando aguardar, diga qual condição se cumpre, com os números". Na tese.4 isso saiu, porque a condição passou a vir pronta do código.
- **Com a condição pronta, sobrou menos para o modelo explicar com o gráfico.** Ele passou a explicar a lista de ids, não o preço.

A perda de concretude é efeito do desenho do pedido, não de incapacidade de ler preços: na tese.3, o mesmo modelo citava números.

## Conclusão

A tese.4 acertou ao tirar do modelo a função de carimbar estados. Mas fez o modelo trabalhar em ids e listas, com o raciocínio desligado e a classificação antes da tese. Duas coisas que contamos como erro são, em parte, a nossa taxonomia mais pobre que a leitura do modelo: "lateral pesa contra tendência" e "fluxo com agressão e livro opostos é misto".

O que é limite do modelo aparece como incoerência interna e invenção de adjetivos, não como incapacidade de ler direção.

Isso aponta para um caminho que desenvolve a inteligência em vez de crescer o filtro:

- deixar o modelo raciocinar antes de classificar;
- dar a ele as definições (neutro, range, conflito) em vez de tirar dele a decisão;
- medir esses fatores um a um antes de desenhar a próxima versão.
