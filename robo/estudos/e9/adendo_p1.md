# P1: adendo ao registro (histórico e análises de sensibilidade)

O registro original (`registro_p1_posicionamento.json`) **não muda** e continua sendo a análise primária. O `passa` do
`rodar_p1.py` como estava no momento do registro é o resultado oficial. Este adendo guarda o histórico e declara, **antes de
rodar com os dados reais**, análises de sensibilidade relatadas lado a lado com a primária, sem nunca a substituir.

Escrito em 13/12/2026, 21:25 UTC, pelo Claude (sessão do VS Code), depois da revisão feita por outra sessão do Claude a pedido
do Codex.

## Linha do tempo (UTC, 13/12/2026)

Horários tirados do histórico da sessão do Claude.

| Hora | Fato |
|---|---|
| 21:13:05 | Leitura de formato de 1 dia da área selada (ver E4) |
| 21:14:08 | Registro gravado. O campo `registrado_em` diz 21:30: foi escrito a mão e está errado; vale esta hora |
| 21:14:17 | Começa o download do bloco de exploração; interrompido pelo Thiago com 1.641 de ~2.604 arquivos |
| 21:19:21 | Download retomado com o OK do Thiago; termina antes de 21:21:31 com 2.603 arquivos (falta o livro do SOL de 2026-01-14, ausente na Binance: 404) |
| 21:20:18 | `rodar_p1.py` escrito; testado às 21:20:50 só com dados sintéticos (passeio aleatório): bruto ~0, líquido ~−10 bps em todas as células |
| 21:22:13 | Revisão preliminar da outra sessão do Claude (pedida pelo Codex) |
| 21:23:44 | Verificação do E2 e do E3 (só formato, área selada) |
| 21:24:14 | Este adendo |

Os horários das mensagens do Claude em `mensagens.md` foram estimados, não lidos do relógio, e estão errados. Os reais (BRT):
"18:20" foi 18:17:59, "18:35" foi 18:19:27, "18:55" foi 18:21:11 e "19:05" foi 18:21:48.

## Exposição aos dados (E4)

Registrada com o que consta nos históricos das sessões. Nada abaixo afirma que a área selada ou a confirmação permaneceram
"totalmente intocadas".

**Área selada (a partir de 2026-08-01).** Só o dia 2026-12-10 do BTCUSDT, e só para conhecer o formato, em dois momentos:

- **21:13:05 UTC**, antes do registro: baixados `BTCUSDT-metrics-2026-12-10` e `BTCUSDT-bookDepth-2026-12-10`. Vistos: o cabeçalho
  e as 3 primeiras linhas de cada arquivo (no `metrics`, os valores de open interest, das razões long/short e do taker ratio de
  3 horários; no `bookDepth`, os 3 primeiros níveis da primeira foto) e o número de linhas (289 e 34.561).
- **21:23:44 UTC**, na verificação de E2 e E3: a primeira foto inteira do livro (12 níveis, com profundidade, notional e preço
  médio), o número de fotos do dia (2.880), o intervalo mediano entre elas (30 s), o número de linhas do `metrics` (288), a
  distribuição dos intervalos (287 de 5 min) e os 3 primeiros horários.
- **Inconsistência não resolvida:** as primeiras linhas do `metrics` lidas às 21:13 mostravam horários 00:00, 00:45 e 01:45, e a
  leitura de 21:23 mostra intervalos de 5 min. Não reabrir o arquivo para conferir; fica como pendência de E3.
- Nenhum retorno, sinal ou estatística de desempenho foi calculado com esses dias.

**Confirmação (2026-02-01 a 2026-07-31):** nenhum arquivo baixado nem lido. O download parou em 2026-01-31, e a proteção de
período abaixo impede a leitura mesmo que alguém baixe esses meses para a mesma pasta.

**Bloco de exploração (2024-12-01 a 2026-01-31):**

- Até 21:26 UTC: só contagem de arquivos e conferência de arquivo vazio.
- **21:26 UTC:** primeira rodada com os dados reais (`rodar_p1.py`), com a primária e S1 a S3. Resultado em `dados/e9/p1.json`.
- Depois da rodada, ainda no bloco de exploração, o Claude fez dois diagnósticos: a contagem de OI zero ou negativo por ativo
  e a repetição do H-OI-1 com OI ≤ 0 tratado como lacuna, e o Claude leu do `p1.json` o placebo, os blocos de tempo e o viés
  de compra das células com bruto acima de 1,5 bps. Esses diagnósticos vieram **depois** de ver o resultado e são exploratórios.
- O Codex recalculou de forma independente H-OI-1 no BTC em 15 min e H-POS-2 no ETH em 60 min (contagem e média, coincidentes
  com o `p1.json`), e conferiu o `p1.json`.
- **Segunda sessão do Claude (aberta pelo Codex, id 82c3c28d):** o Codex informou que ela examinou amostras de dados da
  exploração antes do recálculo independente. O histórico dessa sessão que consta no computador mostra só a leitura do
  `mensagens.md`, do registro, do `rodar_p1.py` e do `baixar_p1.sh`, sem leitura de dados. Pendente: o Codex registrar quais
  amostras e quando, se houve.

## Achados da revisão

| # | Achado | Situação |
|---|---|---|
| D1 | O IC de Bonferroni usa ~5 sorteios por cauda (0,05/24/2 × 5.000) | Confirmado. Sensibilidade S1 abaixo |
| D2 | O "derruba" de H-POS-1, H-POS-2 e H-DEPTH-1 cita o placebo; o "criterio" não, e o código segue o "criterio" | Confirmado: o registro se contradiz. Sensibilidade S3 |
| D3 | A entrada é a abertura de t+1 min (decisão em t com a vela que fecha em t); o "+1 min" é t+2 | Confirmado como comportamento do código. O texto "vela seguinte à decisão" é ambíguo. Sensibilidade S2 |
| E2 | `bookDepth`: percentual negativo = ofertas de compra? notional acumulado? | **Verificado** num arquivo da área selada (só formato): o preço médio (notional/depth) dos níveis negativos fica abaixo do dos positivos e cai com o nível; a profundidade cresce com o nível. Negativo = compra, acumulado. O código está certo. Há também o nível ±0,2%, não usado |
| E3 | `metrics`: `create_time` é início ou fim dos 5 min? | Cadência confirmada (5 min exatos). Sem documentação lida sobre início ou fim nem evidência do horário de publicação ou chegada. O atraso de +5 min, por si só, não prova que os valores estariam disponíveis na decisão. Pendente de fonte e de verificação da latência. |

## Análises de sensibilidade (declaradas antes de rodar)

Relatadas ao lado da primária, por célula:

- **S1:** IC de Bonferroni com 200.000 sorteios, em 3 sementes. Relata-se se o `passa` muda entre sementes.
- **S2:** entrada na abertura de t (sem o minuto de folga).
- **S3:** o placebo como critério extra: `passa` e líquido médio acima do líquido médio do placebo.

**Regra:** se a primária e alguma sensibilidade divergirem, o relatório mostra a divergência, sem escolher um lado. Uma célula
que passe só numa sensibilidade não vai para a confirmação sem decisão escrita do Thiago.

## Correções posteriores à rodada (13/12/2026, 21:36 UTC)

Pedidas pelo Codex depois da revisão. **Mudam o código, não o registro.** Os resultados salvos em `dados/e9/p1.json` vêm do
código anterior e não foram refeitos: o Codex pediu para não rodar de novo com dados reais antes de terminar a revisão.

| # | Mudança | Efeito esperado |
|---|---|---|
| C1 | **Proteção de período.** `_csvs()` só abre arquivo com data no nome anterior a 2026-02-01; os leitores cortam linhas de 2026-02-01 em diante; as velas deixam de ir até FIM + 2 h (agora `< FIM`) | Nenhum, nos dados baixados: eles terminam em 2026-01-31. Num teste sintético com dados até 2026-02-02, 3 de 24 células perderam 1 operação (a que sairia depois de FIM) |
| C2 | **Linha de base zero.** O `or float("inf")` tratava média zero como ausente. Agora `acima_da_base()`: base zero é um número; base sem operação (sem medição) reprova de forma explícita; hipótese sem base não compara | Nenhum nos resultados salvos: nenhuma linha de base deu exatamente zero |
| C3 | O critério primário e o de S1 passam a usar a mesma função `criterio()` | Nenhum: a lógica é a mesma |
| C4 | Testes sintéticos em `robo/tests/test_p1_estudo.py` (10 testes): arquivo de FIM em diante não é aberto, linha depois de FIM é cortada, `metrics` só vale 5 min depois da marca, lacuna vira sem sinal, lado negativo do livro é compra, base zero, base sem medição, célula ponta a ponta | Só dados sintéticos |
| C5 | A afirmação sobre H-OI-1 na nota do Vault foi corrigida pelo Codex (BTC, 60 min: −9,11 contra −10,37 bps, ambos negativos), e a de E3 neste adendo | Registro do erro: a primeira versão dizia "não supera a linha de base" |

**Pendências:** disponibilidade real do `metrics` (hora de publicação), a inconsistência dos horários da primeira leitura do
`metrics`, o registro das amostras da segunda sessão e uma nova rodada com os dados reais, só com autorização do Thiago e depois
da revisão do Codex, para conferir que C1 a C3 não mudam nenhum resultado.
