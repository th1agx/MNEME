# MNEME: registro de decisões da revisão de 10/12/2026

Estas são **propostas** de decisão. As que mudam a régua, os limites de risco ou o Charter dependem do dono (ADR-0011, `Regua.promocao_e_rollback = "dono"`). Elas complementam as ADRs em [`docs/architecture/ADR/`](../architecture/ADR/README.md) e não as substituem. Quando aprovadas, as decisões estruturais devem virar ADRs numeradas.

Formato: **contexto · decisão · alternativas descartadas · justificativa · o que reverteria a decisão.**

---

## Parte 1 · Decisões anteriores que esta revisão considera erradas

| # | Decisão anterior | Por que está errada | Correção proposta |
|---|---|---|---|
| E-1 | Avaliar Forex como expiração fixa com payout de 85% (`sombra_forex.P0`, `aprendizado.PAYOUT`) | Mede o acerto de uma aposta binária, não o P&L de uma posição com spread. Contraria a regra da própria skill de auditoria: "meça na modalidade em que vai operar" | D-04 |
| E-2 | Usar o PAXG/USDT como XAU/USD no motor | Outro instrumento: token cripto, 24/7, liquidez de cripto | D-05 |
| E-3 | Operar no paper qualquer uma das 42 estratégias com `expectativa > 0` pontual | Seleção sem correção: as positivas são, em boa parte, as que tiveram sorte | D-08 |
| E-4 | Treinar os pesos do motor até 31/07/2026, sobrepondo a janela de confirmação (02 a 07/2026) | O motor fica "dentro da amostra" no período usado para confirmar. O próprio `e9/confirmacao.py` registra isso | D-02 |
| E-5 | Testar visualmente no TradingView uma hipótese ainda candidata | Consumiu a área selada da família (o desempenho caiu para 52,75%). O erro já foi reconhecido em `RASTREABILIDADE.md`; aqui se formaliza a regra | D-02 |
| E-6 | Anunciar no README uma stack (Postgres, pgvector, DuckDB, MLflow, LangGraph) não implementada | Cria expectativa falsa e induz IAs e colaboradores a erro | D-12 |
| E-7 | Meta diária de 20% e limites de risco não decididos pelo dono | Os valores não saem de nenhuma medição | D-09 |
| E-8 | E9 generativo de hora em hora sobre a mesma janela, com os melhores resultados devolvidos à LLM | *Data snooping* adaptativo, com o N efetivo subestimado | D-03 |
| E-9 | Tornar `janela_calendario_min` obrigatória no risco sem atualizar os testes e a configuração | Deixou a `main` vermelha e pode ter parado as operações paper | D-01 |

---

## Parte 2 · Decisões

### D-01 · A `main` verde é pré-requisito de qualquer número
- **Contexto:** 28 testes falham. A causa principal é a regressão do Risk Engine.
- **Decisão:** o CI Python bloqueia o merge. Corrigir `Limites` e conferir o `operacao.json` da A1 antes de interpretar qualquer resultado paper posterior a 18/11/2026 (commit `3260b19`, que introduziu o campo).
- **Descartado:** "corrigir depois", porque números paper de um motor que recusa tudo não valem.
- **Reverteria:** nada.

### D-02 · O holdout limpo passa a ser prospectivo
- **Contexto:** o selado de 08/2026 foi exposto para a família reversão/Bollinger/RSI em ETH, e a confirmação de 02 a 07/2026 foi reutilizada por vários programas e pelo treino do motor.
- **Decisão:** declarar a família exposta. Para os candidatos atuais, a prova é **prospectiva**: registro, gravação antes do resultado e apuração. Famílias novas ainda podem usar a confirmação histórica e o selado **uma vez**, com lacre. Pesos de uma estratégia nunca são treinados no período usado para confirmá-la.
- **Descartado:** "criar um novo selado histórico" movendo a data. Os dados recentes já foram vistos por gráficos e pelo motor.
- **Reverteria:** nada. É uma regra de processo.

### D-03 · O E9 generativo tem orçamento e não recebe números
- **Decisão:** um orçamento mensal de tentativas por braço, registrado na régua v2 e incluído no N do DSR. A LLM recebe mecanismos e falhas, não acertos. As promissoras vão para a fila prospectiva.
- **Descartado:** desligar o E9 generativo. Ele é a forma prevista no Charter de a LLM "investigar estratégias e formular hipóteses", e a sandbox está bem feita.
- **Descartado:** deixar sem limite. Isso transforma a busca em mineração de ruído.
- **Reverteria:** um estudo mostrar que as promissoras do gerador passam no prospectivo acima da taxa do acaso.

### D-04 · Cada modalidade medida como opera
- **Decisão:** Forex e XAU são avaliados em R líquido com BID/ASK (`laboratorio/forex.py`). A expiração fixa usa o payout medido; enquanto não houver medição, todo relatório exibe "payout suposto". Cripto em perpétuo e spot usam o custo da tabela vigente mais o slippage pelo livro.
- **Descartado:** manter a métrica binária "porque é comparável". Ela é comparável e irrelevante.

### D-05 · XAU só com cotação de XAU
- **Decisão:** retirar o PAXG da decisão. Usar o OANDA:XAUUSD via webhook já existente para todo o motor, ou outra fonte permitida. O histórico vem da Dukascopy.
- **Descartado:** o PAXG como aproximação "marcada na origem". A marcação não corrige a diferença de instrumento.

### D-06 · Prioridade de mercados e horizontes
- **Decisão:** a ordem é cripto (1h a 1 dia, perpétuo e spot), depois EUR/USD e USD/JPY (1h a 4h), depois XAU e por fim a expiração fixa. Isso só muda a ordem; o escopo do Charter fica inteiro.
- **Justificativa:** onde há dados completos (volume real, fluxo, funding) e custos conhecidos, a prova é mais barata. Os estudos internos mostram que em 5 a 15 min o custo de spot supera o sinal.
- **Descartado:** o foco em 1 a 5 min. Com 1 min de atraso, a vantagem some (BTC cai de 55,93% para 50,73%).
- **Reverteria:** o payout real da expiração fixa medido bem acima de 85%, o que tornaria a reversão de 5 a 15 min viável nessa modalidade.

### D-07 · A volatilidade prevista vira insumo do risco e da decisão
- **Decisão:** levar σ̂ ao dimensionamento e ao filtro de não operar (H-VOL-1 e H-VOL-2). HAR-RV é a referência obrigatória.
- **Justificativa:** é o único alvo com R² alto e estável medido no MNEME.
- **Reverteria:** o R² ao vivo cair perto do da referência.

### D-08 · A decisão usa o limite inferior e só estratégias promovidas operam
- **Decisão:** `operar` exige o limite inferior da expectativa (bootstrap por dias) > 0 e uma estratégia promovida. As demais ficam em sombra. As 42 da confluência são reduzidas a poucas, escolhidas na exploração.
- **Descartado:** a expectativa pontual > 0, por causa da maldição do vencedor.

### D-09 · Risco de carteira, não só de estratégia
- **Decisão:** adicionar tetos por ativo, moeda e cluster correlacionado, e o tamanho por R e σ̂. Os limites por mercado são decididos pelo dono a partir da pior sequência e do pior drawdown medidos em 30 dias ou mais.
- **Mantido:** o token de aprovação, sem martingale, o kill switch e o "na dúvida não abre".

### D-10 · O que fazer com as estratégias existentes

| Estratégia | Decisão | Motivo |
|---|---|---|
| Confluência com pesos (motor) | **Modificar**: reduzir a poucas variantes e medir no prospectivo com o limite inferior | É a única com rastro interno (reversão), mas está diluída em 42 |
| Votação entre técnicas | **Descartada** (mantida assim) | 48% a 49% |
| 9 setups clássicos | **Arquivar** como estratégia; manter como atributos e referência | Nenhum passou em 54 combinações |
| Fimathe XAUUSD | **Isolar**: plugin de estratégia no contrato comum, sem serviço próprio a longo prazo. Medir em BID/ASK com n pré-registrado e decidir pelo número | Só tem testes sintéticos; foi trazida do laboratório local, sem evidência |
| Seguir traders | **Manter e remedir** sem viés de sobrevivência, contra a referência "comprar o mesmo token" | Faz parte do Charter, mas ainda sem medição publicada |
| Sombra Forex (baseline e H1) | **Modificar**: remedir em R com BID/ASK | Métrica binária inválida para Forex (E-1) |
| Scan de engolfo e OTC (extensão) | **Congelar** a evolução; manter como captura manual | O engolfo é aleatório nos dados de referência; OTC é preço sintético |
| SMC, FVG, Fibonacci, Ichimoku como atributos | **Congelar** a expansão; manter para explicar e desenhar | Não acrescentaram AUC |

### D-11 · Agentes sem LangGraph, por enquanto
- **Decisão:** o coordenador em código (quadro), com os papéis da LLM como chamadas em lote com métrica. Nenhum agente aprova estratégias.
- **Descartado:** o LangGraph agora. Não há fluxo com estado e retomada que o exija, e ele custa memória e manutenção na A1.
- **Reverteria:** um fluxo de mais de 3 passos com retomada (por exemplo, a investigação de um evento macro em várias fontes).

### D-12 · Stack: manter o que existe e retirar o anunciado e não usado
- **Manter:** Python, pandas, NumPy, scikit-learn, LightGBM, XGBoost, SciPy, Parquet, SQLite (WAL), fastembed, Ollama, Docker Compose e Cloudflare Pages.
- **Adotar:** statsmodels (HAC, HAR, quebra estrutural). DuckDB só como dependência de pesquisa. Pydantic só nas bordas (webhook e configuração).
- **Experimental:** `GaussianMixture` (sklearn) e hmmlearn para regime, ficando só se vencerem a regra atual.
- **Não adotar agora:** PostgreSQL e pgvector (sem necessidade medida), MLflow (o manifesto próprio basta), VectorBT (licença; duplica o backtest), LEAN (pesado, outra linguagem, duplica o motor), Polars (segunda API), Next.js (não melhora a vantagem), LangGraph (D-11) e Rust (sem gargalo).
- **Documentação:** o README e o TECH_STACK passam a separar "em uso" de "planejado".

### D-13 · Deep learning continua condicionado
- **Decisão:** mantém-se a ADR-0010. Deep learning só entra depois que o tabular vencer a referência fora da amostra e houver um simulador validado.
- **Justificativa:** a logística empata com as árvores; não há sinal não linear para extrair nessa escala.

### D-14 · Sinais e operação autônoma: mesma inteligência, políticas diferentes
- **Decisão:** o mesmo instrumento, a mesma previsão, a mesma intenção, o mesmo risco e o mesmo livro-razão. A política de sinais pode publicar "em validação" (rotulado, sem %, fora do placar oficial). A autônoma exige promoção.
- **Justificativa:** o Charter quer os dois objetivos, e a extensão já separa "aprovada" de "teste em validação".

### D-15 · Um livro-razão, um registro e um catálogo de instrumentos
- **Decisão:** unificar as cinco ou seis carteiras simuladas, os três registros de tentativas e as cinco listas de pares.
- **Justificativa:** comparar estratégias "pelos números" (regra do `AGENTS.md`) exige uma base comum.
- **Descartado:** reescrever do zero. A migração é incremental, módulo a módulo, com os testes existentes.

### D-16 · Expiração fixa: payout e preço da plataforma primeiro
- **Decisão:** nenhuma estratégia de expiração fixa é promovida sem a distribuição de payout medida e a conciliação entre o preço da plataforma e a referência (`digitais/conciliacao.py`). OTC fica fora da promoção enquanto o preço for sintético e sem referência externa.
- **Mantido:** a ADR-0015 e a extensão "só desenha".

---

## Parte 3 · O que esta revisão preserva explicitamente

- O princípio "a LLM interpreta, o ML estima, o quantitativo mede e o código decide, protege e executa" (ADR-0002 e ADR-0003).
- O monólito modular em Python (ADR-0001) e o custo zero com LLM opcional (ADR-0012).
- O laboratório (`validacao.py`, `avaliacao.py`, `backtest.py`) e a régua por hash.
- O Risk Engine com o token de aprovação, a liquidação compartilhada e o diário com sombra.
- Os dados *point-in-time* (ADR-0006) e a probabilidade só com calibração (ADR-0009).
- A promoção humana (ADR-0011).
