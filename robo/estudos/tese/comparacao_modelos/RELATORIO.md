# Qwen3 8B x Gemini Helium nos 12 casos do ensaio 3 (20/12/2026)

Regras e critério em [PROTOCOLO.md](PROTOCOLO.md), escritos antes. **Nada aqui mede lucro.**

## Resultado

**O Gemini foi claramente melhor, pelo critério escrito antes.** A medida principal caiu de 49% para 1%, com o intervalo inteiro a favor dele, e nenhuma falha crítica piorou.

| | Qwen3 8B | Gemini Helium | Diferença (95%, 12 casos) |
|---|---:|---:|---|
| Contrárias explicadas com fato errado | 23 de 47 | 1 de 78 | -48 pontos [-64, -32] |
| O mesmo, sem contar as discutíveis | 17 de 47 | 0 de 78 | -36 pontos [-47, -24] |
| Contrárias com explicação específica e correta | 9 de 47 | 76 de 78 | +78 pontos [+64, +91] |
| Teses com erro | 16 de 24 | 1 de 24 | -62 pontos [-88, -38] |
| Motivo de espera falso | 8 de 18 | 1 de 16 | |
| Casos com contrária principal omitida | 5 de 24 | 0 de 24 | |
| Tempo gráfico trocado | 3 de 107 | 0 de 174 | |
| Sentido declarado trocado | 0 | 0 | |
| Invalidação já acontecida | 0 | 0 | |
| Confiança acima do sustentado, antes do corte | 5 de 24 | 1 de 24 | |
| Correções pedidas | 4 | 0 | |
| Respostas cortadas | 2 | 0 | |

As notas estão em `leitura.json`, gravadas antes de abrir a chave; as contas, em `analisar.py`.

## Decisões

| Long, Short, Aguardar | Debate | Chamada única |
|---|---|---|
| Qwen | 1, 1, 10 | 3, 1, 8 |
| Gemini | 1, 4, 7 | 2, 1, 9 |

- O Gemini entrou em 8 de 24 respostas; o Qwen, em 6. Se as entradas eram boas, este teste não mede.
- Debate e chamada única do Gemini discordaram em 4 de 12 casos, sempre entre entrar e aguardar, nunca entre Long e Short.
- A qualidade das explicações do Gemini foi igual nos dois braços: 38 de 39 em cada.

## Confiança

| Qualidade das evidências | Qwen, média | Gemini, média |
|---|---:|---:|
| Sem direção | 57 | 50 |
| Leve | 66 | 64 |
| Muito clara | 69 | 72 |

A confiança do Gemini acompanha mais a evidência. Ela não foi testada como chance de acerto.

## Operação

| Média por resposta | Qwen, debate | Qwen, única | Gemini, debate | Gemini, única |
|---|---:|---:|---:|---:|
| Tempo, sem esperas | 310 s | 203 s | 78 s | 29 s |
| Tokens gerados | 2.547 | 1.938 | 10.612 | 8.034 |
| Custo no plano pago | 0 | 0 | US$ 0,11 | US$ 0,07 |

- O nível gratuito dá 20 chamadas por dia. A rodada levou dois dias e teve 17 recusas por cota, todas repetidas com sucesso, além da parada no caso 8.
- Com uma decisão a cada 15 minutos em três ativos (288 por dia), o plano pago custaria cerca de US$ 31 por dia no debate e US$ 20 na chamada única.

## O que isso responde

- **O modelo é parte importante do problema.** Com o mesmo dossiê e as mesmas instruções, outro modelo quase não errou.
- **O dossiê não confunde qualquer modelo.** Essa explicação rival perde força.
- **Combinar não tem apoio nestes dados:** o Qwen não foi melhor em nenhuma parte da qualidade.

## Limites

- **Parte da vantagem pode vir do espaço para raciocinar.** O Gemini gerou cerca de 4 vezes mais tokens, e metade das chamadas dele passou do limite dado ao Qwen. O teste não separa capacidade de orçamento.
- **A leitura às cegas foi fraca na prática.** As fichas não tinham nome, mas o estilo dos dois é muito diferente, o leitor (Claude) já conhecia respostas do Qwen do ensaio 3, e foi um leitor só. A diferença resiste à retirada dos casos discutíveis.
- São 12 casos, de 4 momentos e 3 ativos que andam juntos: a amostra efetiva é menor.
- O Gemini ignora a temperatura e rodou uma vez só: a variação dele não foi medida.
- Os casos são de 2025, e o modelo pode ter visto o período no treino.

## Conferência

- 12 de 12 casos nos dois modelos. O Qwen repetiu o ensaio 3 com 24 de 24 respostas iguais.
- Dois números do Gemini fora do dossiê: uma subtração correta e um arredondamento. Uma menção marcada como trocada era alarme falso.
- `medir.py` passou a usar só uma das duas cópias do Qwen nas fichas, porque duplicatas revelariam o modelo.
- Suíte completa: 1.532 testes passaram. `debate_v3`, gravador, C2, A1 e motor não mudaram. Nada foi commitado.

## Adendo de 20/12/2026: Gemma 4 31B e Qwen3.5 9B

**Gemma 4 31B (API gratuita): inconclusivo.** Em cerca de 2h30, entregou 3 das 24 respostas. Todas as paradas foram 503, por lotação do Google. Com o esquema JSON, ele também não raciocinou nas provas. Pela disponibilidade observada, não serve para uso contínuo.

**Qwen3.5 9B (local, Ollama, 7,6 GB): melhor que o Qwen3 8B nas contrárias, mas a regra não sugere a troca.**

| Medida | Qwen3 8B | Qwen3.5 9B | Gemini Helium |
|---|---|---|---|
| Contrárias com fato errado | 23 de 47 | 16 de 66 | 1 de 78 |
| Sem contar discutíveis | 17 de 47 | 13 de 66 | 0 de 78 |
| Específicas e corretas | 9 de 47 | 44 de 66 | 76 de 78 |
| Teses com erro | 16 de 24 | 16 de 24 | 1 de 24 |
| Motivo de espera falso | 8 de 18 | 4 de 13 | 1 de 16 |
| Sentido técnico trocado (código) | 0 | 2 | 0 |
| Respostas cortadas no teto | 2 | 24 | 0 |
| Segundos por resposta (média) | 256 | 388 | 53 |

Diferenças pareadas por caso, Qwen3.5 menos Qwen3 8B, com 97,5% por reamostragem (duas comparações):

- contrárias com fato errado: −25 pontos [−47, −2];
- sem contar discutíveis: −16 [−34, +4], inconclusivo;
- específicas e corretas: +48 [+28, +66];
- teses com erro: 0 [−25, +25], inconclusivo.

Contra o Gemini (95%): +23 pontos de contrárias erradas [+13, +32] e +62 de teses com erro [+46, +79].

**Aplicação da régua:** o intervalo principal fica inteiro a favor do Qwen3.5, e as específicas e corretas sobem. Mas uma falha crítica piorou: dois sentidos técnicos trocados no mesmo caso (E16 e E17, de alta, lidos como baixa). A conferência por código recusou essa resposta. Pela regra escrita antes, a troca **não** é sugerida. As teses não melhoraram.

**Ressalvas:**
- Em todas as 24 respostas, a etapa com raciocínio bateu no teto do ensaio 3 (4.000 e 5.000 tokens). O JSON final veio da correção, que roda sem raciocínio. O teste não mede o Qwen3.5 raciocinando por inteiro.
- O teto também era desigual na comparação anterior: o Gemini teve 32.768 tokens, e o Qwen3 8B, os mesmos 4.000 e 5.000. Parte da vantagem do Gemini pode vir daí.
- Leitura de um só leitor, sem cegamento para o Qwen3.5 (Adendo 2). As notas foram gravadas antes das contas, em `leitura_qwen3.5-9b.json`.
- 12 casos de 4 momentos. Nada aqui mede lucro.
