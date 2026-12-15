# Adendo ao registro T1 (tese em sombra)

## 2026-12-14, antes de qualquer tese do serviço ao vivo

- **Regra de alvo corrigida.** Com o alvo no primeiro nível à frente, o teste de fumaça (velas de BTC de jan/2026, sem LLM) não gerava nenhum plano. O alvo passa a ser o primeiro nível que paga risco-retorno líquido de 1,5, até 6 ATR de 1 h. Os níveis no caminho são informados à LLM como obstáculos.
- O ATR de 1 h passa a constar no que a LLM lê.
- Teste de fumaça não conta para a avaliação.

## 2026-12-14 19:26 UTC, antes da primeira tese que conta

- **Hora do registro corrigida.** O campo `registrado_em` (22:00 UTC) está errado. A marca válida é o commit do registro, `fb0b918`, às 19:14 UTC. Contam só teses com momento a partir de 2026-12-14 20:00 UTC.
- **Gravador oficial:** um só, num Mac, com o código travado em `fb0b918`, modelo `qwen3:8b`, uma execução por hora (minuto 2), com os dados de mercado copiados do servidor em modo de leitura. Os testes anteriores foram gravados em pastas temporárias e não contam.
- **Lacunas esperadas:** horas com o Mac desligado, dormindo ou sem rede não têm tese e não são preenchidas depois.
- **Previsão do modelo de velas:** nos 7 dias anteriores, cerca de 1 em cada 5 previsões de fim de hora chegou depois do corte de 15 s. Nessas horas ela fica fora do dossiê.

## 2026-12-15, antes da primeira tese.2

Código da tese.2: commit `95c5501`. A tese.1 (27 teses até as 20:00 UTC de 15/12, mais as de 23:00) fica como registro e **não se mistura** com a tese.2.

**O que a tese.1 mostrou (por isso a mudança):**

- Só 9 horas de 25 tiveram tese. O Mac dormia na bateria e duas cópias da A1 caíram.
- Das 27 teses até as 20:00, 18 foram criadas mais de 15 minutos depois da hora cheia (até 4 h), porque o Mac dormiu no meio da rodada.
- A previsão do modelo de velas de ETH e SOL só chega ao disco da A1 de 1 a 3 minutos depois da hora (BTC, cerca de 1:46; ETH, cerca de 3:04), embora o carimbo diga que chegou em segundos. Rodando no minuto 2, a cópia não a tinha.
- Uma tese (ETH, 20:00 UTC de 15/12) escolheu compra com o H4 e o H1 **indefinidos** no dossiê, respondeu "H4 em alta" e pôs a invalidação 39 pontos abaixo da entrada, além do stop. A conferência só olhava ids e números e deixou passar. A causa está na conferência, não no dossiê.

**O que muda na tese.2:**

1. **Horário.** O gravador roda no **minuto 6**, não no 2.
2. **Limite de 15 minutos.** Tese criada mais de 15 minutos depois da hora cheia é **atrasada**: fica registrada e apurada, mas **fora da avaliação principal** (`resumo`: `teses` e `comparacoes`), com resultado à parte em `comparacoes_atrasadas`. Vale também para a tese.1, que no `resumo` tem 12 teses no prazo e 18 atrasadas.
3. **Horários reais.** Cada tese guarda `copiado_em` (fim da cópia dos dados), `dossie_em` e `criada_em`, medidos pelo relógio de quem grava, e em `fontes` o início da cópia, a hora de modificação de cada arquivo de dados (quando chegou ao disco de origem) e, nas previsões, o carimbo declarado, a hora real e a diferença. Se uma fonte chega ao disco depois do dossiê, vai para `alertas`. **A regra do corte continua pelo carimbo declarado** (hora cheia + 15 s), para a medição não mudar de sentido. Os horários reais servem para auditar.
4. **Conferência mais estrita** (recusa vira "aguardar"): a resposta traz o estado de cada tempo (`leitura`: h4, h1, m15, m5, com "indefinida" permitida) e ele tem de ser igual ao do dossiê. O cenário de H4 tem de ser igual à leitura de H4. O texto não pode dar a um tempo um estado diferente do dossiê, nem dizer que um estado vale "em todos/diferentes/vários horizontes" quando as leituras diferem, nem usar "próximo", "perto", "longe" ou "proximidade" sem número. A invalidação tem de estar do lado da perda **entre a entrada e o stop** do plano.
5. **Dossiê.** Cada nível mostra a distância do preço em ATR de 1 h, com sinal, para a justificativa poder ser conferida em número. O prompt mudou de acordo.

**O que não mudou:** planos (níveis, stop, alvo, risco-retorno mínimo), custos, simulação, comparações (regra de H4 e sorteio), modelo (`qwen3:8b`), motor, C2 e A1. Nenhuma regra de trading.

**Verificação antes de ligar:** 1314 testes passam. Nas 12 situações fixas, com o qwen3:8b, 11 foram aceitas e 1 recusada de forma correta (o texto dizia H1 "indefinida" e a leitura era "lateral"); o cenário de H4 bateu com o dossiê em 12 de 12; todas as aceitas aguardaram; 49,8 s por resposta em média, contra 22,8 s antes. A tese da ETH de 15/12, repetida na conferência nova, é recusada pelos três motivos.

**Pendente:** as teses da tese.2 só passam a contar a partir do momento em que o gravador usar o código `95c5501`; a hora exata fica no `gravador.log` e na coluna `criada_em`.
