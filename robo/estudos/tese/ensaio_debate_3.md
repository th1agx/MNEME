# Terceiro ensaio do debate (19/12/2026): relatório técnico

Doze casos inéditos de 2025, com `qwen3:8b`. Regras e critérios escritos antes, no Adendo 4 de [registro_debate.md](registro_debate.md). **Nada aqui mede lucro.** A rodada completa continua parada.

## Resultado

**O ensaio não passou.** O formato funcionou, mas as explicações sobre os sinais contrários ainda têm fatos errados.

"Antes" é a primeira resposta da IA. "Final" é depois da correção e da conferência do código.

| Critério | Debate | Chamada única |
|---|---|---|
| Entrada com contrária principal omitida (antes até 2, final 0) | Passou: 0 e 0 | Passou: 0 e 0 |
| Sentido declarado trocado (antes até 5%, final 0) | Passou: 0 de 49 e 0 de 55 | Passou: 0 de 46 e 0 de 52 |
| Tempo gráfico trocado, antes (até 5%) | Passou: 1 de 49 (2,0%) | Passou: 2 de 46 (4,3%) |
| Invalidação já acontecida, conferida nas velas brutas (0) | Passou: 0 | Passou: 0 |
| Entrada sem plano compatível (0) | Passou: 0 de 2 | Passou: 0 de 4 |
| Confiança acima do sustentado (antes até 2, final 0) | **Não passou: 3** e 0 | Passou: 2 e 0 |
| Contrária explicada de forma específica e correta, nas entradas (80%) | **Não passou: 0 de 3** | **Não passou: 1 de 8** |
| Entrada recusada pelo código no fim (até 2) | Passou: 0 | Passou: 0 |

As 61 condições de fechamento dos dois braços foram reconferidas direto nas velas de 1 minuto. A única condição de outro tipo, um MACD de M5, não passou por essa segunda conferência.

## Os três ensaios

| | Debate 1 | Debate 2 | Debate 3 | Única 1 | Única 2 | Única 3 |
|---|---:|---:|---:|---:|---:|---:|
| Long, Short, Aguardar | 0, 4, 8 | 6, 4, 2 | 1, 1, 10 | 3, 2, 7 | 4, 2, 6 | 3, 1, 8 |
| Entradas que ignoram ou invertem alguma contrária principal | 2 de 4 | 5 de 10 | **0 de 2** | 4 de 5 | 2 de 6 | **0 de 4** |
| Entradas que não listam toda contrária principal como contrária | não existia | 7 de 10 | **0 de 2** | não existia | 3 de 6 | **0 de 4** |
| Sentido trocado, leitura manual (1 e 2) ou declarado (3) | 9 | 0 | 0 | 6 | 2 | 0 |
| Tempo gráfico trocado, no fim | não medido | 5 de 56 | 1 de 55 | não medido | 1 de 49 | 2 de 52 |
| Entradas com condição de invalidação errada ou já presente | 1 de 4 | 6 de 10 | **0 de 2** | 2 de 5 | 2 de 6 | **0 de 4** |
| Entradas com confiança final acima do sustentado | 2 de 4 | 9 de 10 | **0 de 2** | 2 de 5 | 5 de 6 | **0 de 4** |
| Respostas cortadas | 1 | 0 | 1 | 2 | 0 | 1 |
| Correções | 1 | 1 | 2 | 2 | 2 | 2 |
| Tempo médio por caso | 170 s | 213 s | 223 s | 178 s | 110 s | 150 s |

Nos ensaios 1 e 2, contrárias e confiança foram medidas agora, com a régua do ensaio 3. No ensaio 1, a IA não recebia LTA e LTB, então parte das omissões não era culpa dela.

**Os zeros do ensaio 3 vêm em boa parte do formato**, que impede o erro. Não provam que a IA passou a entender melhor.

## Interpretações incorretas

Contagem manual das 47 contrárias explicadas, em todas as decisões. É exploratória.

| | Debate | Única |
|---|---:|---:|
| Contrárias explicadas | 24 | 23 |
| Com fato errado | 13 | 4 |
| Destas, só a força errada ("fraco" para sinal médio, ou o inverso) | 5 | 0 |

Exemplos:

- **Preço do lado errado do nível.** BTC 20/01, debate: "o preço está acima do nível rompido (105784.0)". O preço era 104.687,9.
- **Mesmo erro.** SOL 20/01, debate: topo de 278,09 com "preço acima do nível". O preço era 253,55.
- **Sinal lido ao contrário.** SOL 06/02, debate, em uma entrada: MACD de H1 "abaixo do sinal". Estava acima.
- **Condição de outro sinal.** ETH 20/01, única, em uma entrada: atribui ao MACD de H4 o nível 3.129,63, que pertence ao falso rompimento.
- **Condição já cumprida.** SOL 12/03, única, em uma entrada: o engolfo "poderia pressionar o preço abaixo de 126.75". O preço já era 125,90.

## Qualidade das teses

- **O lado é coerente.** As 6 entradas seguem o lado com mais evidências, e nenhuma enfrentou contrária forte. Com contrária forte, a IA sempre aguardou.
- **A explicação é genérica.** A resposta mais comum é "é fraco e não invalida", sem dizer por quê.
- **Três esperas têm motivo ruim:**
  - SOL 06/02, única: o quadro mais claro do ensaio. Ela aguardou por uma "contrária forte" que era um sinal do mesmo lado.
  - SOL 20/01, debate: trocou Long por Aguardar por causa de um MACD fraco, com um fato errado na explicação.
  - BTC 12/03, debate: tratou como forte o bastante um MACD que ela mesma chamou de fraco.
- **Omissões em Aguardar.** O código registra, mas não pede correção: 1 caso no debate e 4 na única.

## A confiança é coerente?

**Não.** A IA declarou 65 em 16 das 24 primeiras respostas válidas.

| Qualidade das evidências | Respostas | Confiança média declarada | Máximo |
|---|---:|---:|---:|
| Sem direção | 3 | 57 | 50 |
| Equilibrada | 2 | 65 | 60 |
| Leve | 11 | 66 | 70 |
| Muito clara | 8 | 69 | 85 |

Entre equilibrada e muito clara, o número quase não muda. O corte do código evita exagero, mas não torna a confiança informativa. Nos dois casos com resposta cortada, vale a primeira resposta completa.

## Limites

- Houve só 6 entradas, e os casos são diferentes dos anteriores.
- A leitura manual foi feita por quem escreveu a correção.
- Forças e faixas de qualidade são convenções, não chance de acerto.

## Conferência

- 12 de 12 casos completos. O código era o mesmo do começo ao fim (`impressao.json`).
- Suíte completa: 1.524 testes passaram.
- Gravador oficial, C2, A1 e motor não foram alterados. Nada foi commitado.

## Próximo ajuste sugerido

1. **Fatos pelo código.** Ele preenche lado, força e posição do preço em relação ao nível de cada contrária. A IA não os reescreve.
2. **Motivo de lista fechada.** A IA escolhe por que a contrária pesa menos entre razões que o código confirma, como força menor ou tempo gráfico menor. Sem razão verdadeira, aguarda.
3. **Confiança pelo código.** Vem da qualidade das evidências. A IA só pode reduzi-la, com motivo.
4. **Aguardar também é conferido.** Sinal do mesmo lado ou fraco não justifica uma "contrária forte".
