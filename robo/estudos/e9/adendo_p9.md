# Adendo do P9 (22/12/2026 16:51 UTC, antes de qualquer resultado)

O dono deu o aval para baixar e rodar em 22/12/2026. Gravado durante o download, antes de escrever o código e de calcular qualquer relação entre fluxo e retorno.

1. **Modelo:** `HistGradientBoostingRegressor` do scikit-learn, com os hiperparâmetros do M2. O LightGBM não carrega neste Mac sem instalar uma biblioteca do sistema. O M2 fez a mesma troca.
2. **Preço de entrada e saída:** entrada no primeiro negócio do futuro a partir de t + 2 s; saída no primeiro negócio a partir de t + prazo. No atraso, os dois vão 60 s para a frente.
3. **Tamanho do negócio:** valor em dólares do negócio agregado. O percentil 99 de cada dia vem de um histograma dos 7 dias anteriores, com faixas de 1%. Os 7 primeiros dias ficam fora do treino dos três modelos.
4. **Sem negócio grande na janela:** desequilíbrio zero.
5. **Absorção:** regressão do retorno da janela no saldo comprador da mesma janela, nos 2.016 pontos de 5 min anteriores a t. O valor usado é o resíduo dividido pelo desvio dos resíduos.
6. **Intervalo do treino:** só entram pontos em que a saída acontece pelo menos 60 min antes do mês de teste.
7. **Limite dos 5%:** quantil 95 do módulo da previsão nos próprios dados de treino, como no M2. Como o modelo é mais confiante no que já viu, o número de sinais no teste pode ficar abaixo de 5%.
8. **Funding:** paga ou recebe quem está posicionado na hora da cobrança, incluindo a que cai no minuto da saída.
9. **Limites inferiores:** o do retorno líquido é o quantil 0,05/82 de 50.000 sorteios de dias. O das diferenças entre modelos é o quantil 2,5%.
10. **Início de cada mês:** a concentração dos primeiros 15 minutos do arquivo fica vazia, porque os segundos do mês anterior não são relidos.
11. **Defeito na origem:** no futuro de SOL, em 16/07/2025, dois trechos (perto de 16:42:40 a 16:43 e de 17:00:30 a 17:05:45 UTC) trazem a quantidade 100 vezes maior: o preço e o número de negócios batem com as velas oficiais, e o volume é 100 vezes o delas. O código divide por 100 só as sequências de 50 ou mais quantidades inteiras seguidas nesse intervalo. Achado ao comparar volume com as velas, antes de calcular qualquer retorno.

## Depois do resultado (22/12/2026)

Rodada única. **Nenhuma das 4 células passou, e o critério de parada foi atingido:** nenhuma teve retorno bruto acima do custo. A linha "fluxo para prever direção com ordem a mercado" fica encerrada neste bloco.

| | SOL 15 min | SOL 60 min | ETH 15 min | ETH 60 min |
|---|---:|---:|---:|---:|
| Operações | 1.867 | 802 | 2.742 | 1.093 |
| Retorno bruto por operação (bps) | 0,7 | 3,4 | 0,5 | 3,6 |
| Custo (bps) | 14 | 14 | 12 | 12 |
| Retorno líquido (bps) | −13,3 | −10,7 | −11,5 | −8,4 |
| Correlação entre previsão e retorno | 0,013 | 0,008 | −0,001 | 0,010 |
| Percentil no placebo | 71,5 | 88 | 77 | 89,5 |

- O modelo com fluxo não superou, com segurança, o modelo só de preço nem o de velas em nenhuma célula.
- O cenário maker, otimista e sem modelo de preenchimento, também ficou negativo nas 4 (de −0,4 a −3,5 bps).
- O fluxo acompanha o preço da mesma janela de 15 min (correlação de 0,66 no SOL e 0,71 no ETH), mas não antecipa a janela seguinte.

**Conferências, fora de `p9.json`:**
- Antes da rodada, com resultados inventados sobre os atributos do SOL: ruído puro foi reprovado e um sinal plantado (correlação de 0,35) foi achado.
- Operações refeitas por outro laço, com a abertura das velas oficiais: mesmo número de operações e retorno bruto a até 0,4 bp do estudo nas 4 células.
- Preço, volume e saldo comprador do futuro batem com as velas oficiais (correlação de 0,9999 ou mais). O spot não tem essa conferência.
