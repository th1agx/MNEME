# Resultado do I8 e da campanha Q2 (11/12/2026)

Este documento consolida duas coisas:

- a exportação somente leitura da A1 (I8);
- a primeira campanha de busca de vantagem em expiração fixa nos pares Forex da Quotex.

Nada no motor, nas estratégias ou na A1 foi alterado.

## 1. I8: execução na A1

- **Dados exportados:** `sinais_forex_sombra` (200 linhas, 100 sinais, 25 colunas) e `decisoes` de forex e ouro (9.167 linhas, 28 colunas).
- **Forma da execução:** `docker compose run --rm --no-deps`, com o banco aberto em `mode=ro` e `query_only`.
- **Conferências:**
  - nenhum contêiner temporário restou;
  - o `motor` seguiu "Up 4 days (healthy)", sem reinício;
  - a contagem de linhas bate com a contagem da tabela;
  - o resultado da sombra é idêntico ao resultado da decisão nos 100 sinais.
- **Procedência:** 198 de 200 velas foram encontradas. Os 2 casos sem vela são sinais ainda abertos. A origem é Yahoo, e o campo `lado` está vazio, porque as velas são anteriores à R1.2.

## 2. O que os dados operacionais mostram (15/11 a 11/12/2026)

| Achado | Evidência |
|---|---|
| O motor nunca operou | 100% das decisões foram recusadas por "expectativa não positiva". A evidência interna de treino era 51,7% de acerto, com IC [50,9%, 52,4%], abaixo do equilíbrio de 54,05% |
| Payout é suposição | 0,85 em todas as decisões, `payout_medido=false` |
| "Ouro" não é ouro | 6.417 decisões usaram o preço de PAXGUSDT, que é cripto, com 48,5% de acerto. É o defeito corrigido na R1.2, que ainda não foi para a A1 |
| Forex no equilíbrio, não acima | 2.594 decisões; 53,3% de acerto sem empates; IC por dia [51,2%, 54,9%] |
| Carteiras da sombra não são amostras independentes | O filtro H1 é um subconjunto dos mesmos 100 sinais. Atual: 46,8%. Filtro: 51,2% (n=43). Bloqueados: 43,1% |
| A confiança do motor não ordena o acerto | Por quintil de `forca`, o Forex fica entre 50% e 54%, sem tendência |
| O melhor caso é tendência, não habilidade | USDJPY 5m/5m acertou 58,4%, mas 93,6% das decisões foram compra. "Sempre comprar" nos mesmos minutos acerta 55,1% (Dukascopy) |
| Preço do Yahoo defeituoso no EURUSD | Empates de 33% a 39% no Yahoo, contra 2% a 4% na Dukascopy. Nos demais pares, Yahoo e Dukascopy concordam em 93% das apurações sem empate |
| Atraso | A vela de entrada chega 68 a 128 s depois da abertura. A decisão leva 41 s em média no Forex (máximo de 323 s) |

## 3. Campanha Q2 a Q4 (Dukascopy BID M1, 5 pares)

### Dados e método

- **Dados:**
  - pares EURUSD, GBPUSD, USDJPY, EURGBP e AUDJPY;
  - período de 01/12/2024 a 10/12/2026;
  - cerca de 633 dias por par, com 1 ou 2 dias de falha de download por par.
- **Liquidação:** igual à `liquidar_fixa`. A entrada é a abertura do minuto seguinte à decisão. A saída é o fechamento do último minuto do prazo. Empate conta como perda.
- **Períodos:**
  - desenvolvimento: 01/12/2024 a 31/01/2026;
  - confirmação P2: 01/02 a 31/07/2026;
  - P2b: 01/08 a 10/12/2026.
- **Higiene aplicada antes de qualquer confirmação:** foram excluídos os minutos de 20h a 22h59 UTC e a abertura de domingo. Com dados só de BID, o spread que abre na virada diária criava falsos sinais. O primeiro teste colocou "comprar EURGBP às 22h" no topo, com 59% de acerto, que é artefato.
- **Famílias testadas:** 1.265 combinações de regra, par e expiração (1, 3, 5, 10 e 15 min):
  - F1: reversão após movimento de z ≥ 2 ou 3 desvios em 1, 5 ou 15 min;
  - F2: momento, o oposto da F1;
  - F3: Bollinger 20/2, reversão;
  - F4: viés de hora, compra e venda em cada hora;
  - F5: horário de referência de Tóquio nos pares de iene, todos os dias ou só nos dias *gotobi*;
  - F6: par líder (USDJPY sobre AUDJPY, GBPUSD sobre EURGBP).
- **Critério para virar candidato, fixado antes de ver o P2:**
  - n ≥ 300;
  - limite inferior de 95% (bootstrap por dia) ≥ 55,56%, que é o equilíbrio com payout de 80%;
  - acerto com 1 minuto de atraso ≥ 55,56%;
  - acerto acima de 54,05% em pelo menos 3 de 4 blocos.

### Resultado

**Nenhum candidato.** O P2 não foi aberto e continua limpo para uma hipótese futura.

| Família | Testes | Acerto > 54,05% | Limite inferior > 54,05% | Melhor limite inferior |
|---|---|---|---|---|
| F1 reversão | 150 | 12 | 1 | 55,4% |
| F2 momento | 150 | 0 | 0 | 48,0% |
| F3 Bollinger | 25 | 0 | 0 | 52,2% |
| F4 hora | 840 | 0 | 0 | 50,5% |
| F5 Tóquio | 80 | 8 (n pequeno) | 0 | 49,2% |
| F6 par líder | 20 | 0 | 0 | 47,9% |

O caso mais próximo é **EURGBP com reversão após 3 desvios em 5 minutos e expiração de 5 minutos**:

- 2.076 operações em 14 meses;
- acerto de 58,0%, com limite inferior de 55,4%;
- com 1 minuto de atraso, 55,9%;
- 3 de 4 blocos acima do equilíbrio.

Ele não passou pelo critério do limite inferior. Entre 1.265 testes, um caso assim é compatível com sorte de seleção. A reversão de curto prazo no EURGBP é a única família com sinal consistente na direção certa: acerto médio de 51,9% contra 46% a 50% nas outras.

## 4. Conclusões

1. Nenhuma regra simples de preço nos 5 pares da Quotex vence um payout de 80% a 85% depois da higiene de dados. Isso vale também para as famílias que imitam o que um trader manual costuma usar: reversão, Bollinger, hora do dia e momento.
2. O motor atual já sabia disso: ele recusou tudo. O que parece acerto na sombra é tendência do mês ou ruído.
3. O payout real é o parâmetro de maior alavanca. Com 90%, o equilíbrio cai para 52,6%, e o caso EURGBP passaria com folga. Hoje nada mede o payout.
4. A única pista com alguma substância é a reversão de 5 minutos no EURGBP depois de movimento extremo. Antes de tratá-la como hipótese registrada, dois testes são necessários:
   - repetir o teste com preço médio (BID+ASK), para eliminar o efeito do spread;
   - medir se a Quotex reproduz esse preço, conforme a Q1 (fidelidade).

**Teste com preço médio (BID+ASK), feito depois, só no período de desenvolvimento:**

| Preço | Atraso | n | Acerto | Limite inferior | Blocos acima |
|---|---|---|---|---|---|
| BID | 0 | 2.076 | 58,0% | 55,3% | 3/4 |
| Médio | 0 | 2.265 | 58,6% | 56,0% | 3/4 |
| Médio | 1 min | 2.265 | 56,2% | 53,4% | 3/4 |

O spread mediano é de 0,8 pip. O padrão não vem do spread. Ainda assim, isso é um diagnóstico feito depois da seleção e não conta como confirmação. Com 1 minuto de atraso, o limite inferior cai abaixo do equilíbrio: a latência do motor, hoje de 41 s em média, decide o resultado.

## 5. Recomendações

| # | Recomendação | Por quê |
|---|---|---|
| R1 | Medir o payout real da Quotex por par e horário (manual, com prints) | É o parâmetro que decide se existe vantagem |
| R2 | Conseguir o histórico do Isaac (Q0) | Ele é a única fonte de hipótese que ainda não foi testada. As regras genéricas falharam |
| R3 | Registrar a reversão EURGBP 5m como hipótese H-EURGBP-REV5, confirmada no P2 uma única vez, com preço médio, após R1 | Só gastar o P2 com uma hipótese bem definida |
| R4 | Fazer deploy da R1.2 na A1 | O "ouro" do motor ainda é PAXG |
| R5 | Não aplicar melhorias técnicas no motor de expiração fixa por enquanto | Não há vantagem a explorar |
| R6 | Remover o IP da A1 de `colaborar/configurar.sh` e mover o valor para o `.env` | O repositório é público |

## 6. O que ficou sem verificar

- O preço médio foi verificado só no desenvolvimento (ver seção 3).
- A fidelidade entre Quotex e Dukascopy (Q1).
- O payout real.
- A sessão OTC.
- A varredura de sigilo (`scripts/sigilo.sh` só existe localmente no computador do dono).
- Os scripts da campanha ficam fora do repositório, na área temporária da sessão.
