# Adendo do P6 (22/12/2026, antes de qualquer resultado)

Gravado depois de escrever o código e os testes sintéticos, e antes de ler os dados reais. Nenhuma regra muda: só fica escrito o que o registro deixou em aberto.

1. **Referências sem custo.** As três referências não pagam taxa, slippage nem funding. Elas existem para comparar, não para operar.
2. **Cesta igual do universo:** o peso fica igual (1/n) todos os dias do mês, o que equivale a rebalancear todo dia sem custo. O registro dizia "rebalanceada no início do mês". A diferença é pequena e só afeta uma referência.
3. **E1a por janela (item 5):** cada janela N é medida sozinha no BTC, com o mesmo alvo de volatilidade e o mesmo teto de 1x do E1a.
4. **Itens 5 e 7:** "2/3 dos parâmetros" é 6 de 9 em E1a e E1b e 2 de 3 em E2. A maior queda é medida na soma dos retornos diários (capital constante, como no P4), tanto na estratégia quanto no BTC comprado.
5. **Pesos sem preço:** se uma moeda não tem vela num dia (retirada, pausa ou falha), o peso fica zero nesse dia e o retorno do intervalo também.
6. **Sharpe deflacionado:** a variância entre Sharpes usa os 4 do P6 e os 8 do P4, convertidos para Sharpe diário.
7. **Registro do laboratório:** cada estratégia é anotada com `Registro.anotar` em `dados/e9/experimentos.jsonl`, família "P6".

## Correção de 22/12/2026, depois da primeira rodada

A primeira rodada saiu com funding zero em todas as estratégias: a leitura perdia o fuso na soma por dia e jogava cada liquidação um dia antes. O teste `test_funding_cai_no_dia_em_que_a_posicao_esta_aberta` reproduz o erro, e a leitura foi corrigida. Nenhuma regra, parâmetro ou critério mudou. A rodada errada fica guardada em `dados/e9/p6_sem_funding_erro.json`. As 4 estratégias deram "sem vantagem medida" nela; o funding pode mudar números, mas não pode servir para escolher nada.
