# Tese.4: fatos no código, interpretação na LLM, conferência pelo filtro

Pré-registro escrito em 2026-12-16, às 19:50 (Brasília, 22:50 UTC), antes de escrever o código da tese.4 e antes de rodar qualquer comparação. Este arquivo ainda não está em commit, a pedido do dono. Quando for para o Git, a hora acima fica como a declarada. A hora do commit não substitui a hora declarada.

## Pedido do dono (16/12/2026)

- **Código:** calcula os fatos, os estados e as condições objetivas.
- **LLM:** interpreta as evidências, monta a tese e explica a decisão.
- **Filtro:** confere se o que a LLM afirma cabe nos fatos.

A LLM não inventa classificação de mercado, e o código não substitui o raciocínio dela. A tese.3 e os testes atuais ficam como referência. O prompt não é ajustado de novo para passar nas mesmas 12 situações. O gravador oficial continua congelado na tese.2. Nada é integrado antes desta comparação.

## O que a tese.3 mostrou

O qwen3:8b rodou as 12 situações fixas às 06:48 de 16/12 (`dados/tese/comparacao.jsonl`). A conferência aceitou 1 resposta de 12.

- Em 5 respostas, a LLM declarou `tempos_em_conflito` sem dois tempos opostos. É uma classificação falsa da LLM.
- Em 5 recusas por "texto diz Hx estado", a leitura das frases que fiz antes deste registro indica que o **filtro** errou. Exemplos: "H4 e H1 são laterais" (plural) e "H4 e H1 são, cada um, lateral ou indefinida". O filtro também precisa ser medido.

## O que muda na tese.4

1. **Fatos calculados pelo código** entram num bloco `fatos` do dossiê:
   - estado de cada tempo;
   - direção de cada evidência (alta, baixa, mista ou sem direção), por regra fixa;
   - pares de tempos opostos;
   - todas as condições de espera que forem verdadeiras, pelas regras da tese.3;
   - o nível mais próximo do preço, com a distância em ATR.
2. **A LLM não declara mais o estado dos tempos nem escolhe a condição de espera numa lista aberta.** Ela recebe os fatos e devolve:
   - para cada hipótese (alta e baixa), as evidências a favor e contra;
   - os conflitos que vê, em pares de evidências;
   - o cenário;
   - o plano ou "aguardar";
   - qual das condições verdadeiras pesou;
   - o nível que invalida a tese;
   - a tese em texto.
3. **O filtro confere tudo isso contra os fatos.** Ele confere a direção de cada evidência citada em cada hipótese, se os pares de conflito são de fato opostos e se o texto fala em conflito sem um conflito real. Confere também os estados citados no texto, com plural e sujeito composto, e o lado da invalidação, inclusive quando a decisão é aguardar. As regras de números e de proximidade da tese.3 continuam.
4. **Não muda:** níveis, planos, custos, simulação, modelo, `tese.py` (tese.3), o gravador oficial e qualquer regra de trading.

## Casos (congelados)

- **A (principal):** as 12 situações de `estudos/tese/situacoes.json`, sha256 `c5b4814df02aaa5a1573b3772b15213a84b2c216fb69037adfd7ebb7f05fe5ca`. A tese.4 foi desenhada olhando as falhas da tese.3 nesses casos, então eles são **dentro da amostra**.
- **B (fora da amostra):** os 69 dossiês da tese.2 que o gravador oficial gravou de 2026-12-16 00:00 a 22:00 UTC, numa cópia do banco feita às 19:44 (sha256 `e68473b48a434d15700265c23ebe631c1fc3bd58fc916ac9b7c6366e53e2386c`). Só li as contagens, não os dossiês. As respostas já gravadas da tese.2 servem de referência extra.

## Como roda

- Modelo `qwen3:8b`, no Ollama local, com temperatura 0, seed 0, contexto 8192 e o mesmo cliente para as duas versões.
- A tese.3 e a tese.4 rodam de novo nos mesmos casos, no mesmo lote.
- Uma rodada só. Se o código quebrar, corrijo o código e rodo o conjunto inteiro de novo, com registro. O prompt da tese.4 fica como estiver na primeira rodada.
- Entre o minuto 4 e o minuto 20 de cada hora, a comparação pausa, para não atrasar o gravador oficial (que roda no minuto 6).

## Medidas

**Classificação falsa (principal).** É uma afirmação da resposta que não cabe nos fatos do dossiê:

- estado de um tempo diferente do dossiê;
- conflito ou oposição que não existe (entre tempos ou entre evidências);
- condição de espera falsa;
- estrutura de um tempo diferente do dossiê.

Conto as classificações falsas de duas formas:

- a auditoria automática, a mesma função para as duas versões;
- a minha leitura de todas as respostas do conjunto A. Ela decide quando discordar da automática, e as discordâncias são relatadas.

A auditoria automática foi escrita junto com a tese.4. Por isso a leitura manual é a referência no conjunto A.

**Utilidade (não pode cair):**

- U1: resposta aproveitável, ou seja, aceita pela conferência da própria versão e sem classificação falsa;
- U2: número de evidências distintas citadas (mediana);
- U3: a tese cita ao menos um número do dossiê (preço, nível ou distância em ATR);
- U4: há invalidação explícita do lado certo. A tese.3 só exige invalidação com plano, então esta medida favorece a tese.4 por construção. Ela é relatada, mas não decide;
- U5 (só no conjunto A, leitura manual, sem cegamento): a resposta diz (a) o que favorece e o que contradiz, (b) se há conflito real ou não e (c) o que mudaria a decisão. A nota vai de 0 a 3.

## Critério, escrito antes

Com 12 e 69 casos não há poder para teste estatístico. A comparação é descritiva e serve só para decidir se a tese.4 segue para o próximo passo. A integração continua dependendo do dono.

A tese.4 segue se cumprir tudo isto, nos dois conjuntos:

1. Nenhuma classificação falsa entre as respostas aceitas da tese.4. No conjunto A vale a leitura manual; no B, a auditoria automática.
2. Menos classificações falsas, no total, do que a tese.3.
3. U1 da tese.4 maior ou igual ao da tese.3.
4. U2 e U3 da tese.4 maiores ou iguais aos da tese.3.

Se falhar em qualquer item, relato e não ajusto para passar nestes casos.

---

## Resultado (16/12/2026, 21:40, Brasília)

Rodada única com o qwen3:8b: 162 respostas e nenhum erro de execução. A tese.3 repetiu as respostas de 06:48 (temperatura 0). O prompt da tese.4 não mudou depois da rodada. As respostas estão em `dados/tese/comparacao_tese4.jsonl`; o resumo sai de `comparar_tese4.py resumo`.

| Medida | A tese.3 | A tese.4 | B tese.3 | B tese.4 |
|---|---|---|---|---|
| Aceitas pela própria conferência | 1 | 2 | 15 | 21 |
| Respostas com classificação falsa (auditoria) | 9 | 5 | 28 | 24 |
| Classificações falsas, total (auditoria) | 18 | 28 | 53 | 149 |
| Falsas entre as aceitas | 0 | 0 | 0 | 0 |
| U1 aproveitáveis | 1 | 2 | 15 | 21 |
| U2 mediana de evidências citadas | 6,5 | 3,5 | 6 | 6 |
| U3 a tese cita número do dossiê | 1 | 3 | 30 | 3 |
| U4 invalidação do lado certo (não decide) | 0 | 11 | 10 | 54 |
| Operou | 0 | 0 | 0 | 0 |
| Segundos por resposta | 20,3 | 25,6 | 23,5 | 31,9 |

**Leitura manual do conjunto A.**

- **O que sumiu.** Na tese.4 não houve nenhuma condição de espera falsa e nenhum "conflito entre os tempos" inexistente. Na tese.3 eram 9 de 12.
- **O erro mudou de lugar.** Em 4 respostas (casos 5, 7, 8 e 10), a LLM pôs evidência sem direção (tempo lateral ou indefinido) a favor ou contra uma hipótese, e chamou "lateral contra alta" de conflito.
- **Um erro que a auditoria não pegou.** No caso 11, a tese diz "falta de conflito direto", mas os conflitos E2 e E7 existem e estão listados.
- **Fora da taxonomia.** No caso 0, o texto diz "volume relativo alto" com volume_relativo=0,53. Não entra na contagem.
- **Erros do filtro e da auditoria.** No caso 6, "Não há conflitos" foi lido como afirmação de conflito, porque a negação não foi considerada. No caso 4, "linhas de tendência em vários horizontes" foi recusado pela regra de estado em vários tempos. Pela leitura manual: 5 respostas com classificação falsa na tese.4, contra 9 na tese.3.

**Critérios:**

1. Nenhuma falsa entre as aceitas: **cumprido** nos dois conjuntos.
2. Menos classificações falsas no total: **não cumprido**. Por resposta, caiu (A: 9 → 5; B: 28 → 24). Pelo total registrado, subiu (A: 18 → 28; B: 53 → 149), porque cada evidência sem direção posta num lado conta uma vez.
3. U1 maior ou igual: **cumprido** (A: 1 → 2; B: 15 → 21).
4. U2 e U3 maiores ou iguais: **não cumprido**. No conjunto A, U2 caiu de 6,5 para 3,5. No conjunto B, U3 caiu de 30 para 3: a tese.4 cita ids no lugar de números.

**Decisão pelo critério escrito antes:** a tese.4 **não segue** como está. Não houve ajuste nestes casos.
