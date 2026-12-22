# Adendo do P8 (22/12/2026 15:22 UTC, antes de qualquer resultado)

Gravado depois de escrever o código e os testes sintéticos, durante o download e antes de calcular qualquer posição ou retorno. Nenhuma regra ou critério muda: só fica escrito o que o registro deixou em aberto.

1. **Retornos** somados sobre capital constante, sem juros compostos, como no P4 e no P6. O dia é o de UTC, e os fins de semana sem câmbio e ouro contam como zero. O Sharpe usa 365 dias, igual para todas as carteiras.
2. **Correlação negativa vira zero** no multiplicador, como registrado. Em pares invertidos (EURUSD e USDCHF, por exemplo) isso superestima a diversificação, e a volatilidade realizada pode passar dos 15%. O relatório mostra a volatilidade realizada. O Sharpe quase não muda.
3. **Spread:** é a mediana das horas de janeiro, abril, julho e outubro de todo o período, igual em todas as horas. Horas de abertura e de notícia custam mais que isso: a sensibilidade de custo em dobro cobre só parte.
4. **Juros:** a taxa do mês é a média do próprio mês. Ela só entra no custo de carregar a posição, então não ajuda nenhuma decisão.
5. **Volatilidade fixa (H3):** mediana da volatilidade de janeiro a julho de 2021.
6. **Sem um grupo e período longo:** o peso é dividido igualmente entre os grupos que sobram.
7. **Alfa e beta:** regressão do retorno diário da receita no retorno diário da carteira só comprada.
8. **Placebo:** usa os mesmos preços, tamanhos, custos e multiplicador. Só a previsão é girada. A comparação é pelo Sharpe.
9. **Sharpe deflacionado:** não é usado. Há uma só receita principal, sem escolha entre variantes, e as duas comparações são corrigidas por Holm. Os estudos anteriores (P1 a P7) são tentativas da mesma busca, e o relatório precisa lembrar disso.
10. **Download:** a primeira tentativa parou na fonte de juros, antes de baixar qualquer vela, porque o cabeçalho imitava um navegador. O baixador passou a usar a identificação padrão da biblioteca.

## Depois do resultado (22/12/2026)

Rodada única. Nenhuma regra, parâmetro ou critério mudou depois de ver o resultado. **Veredito da H1: não merece sombra** (8 de 9 itens; o percentil no placebo foi 92, e o mínimo era 95).

**Conferências, fora de `p8.json`:**
- Cortar os dados reais em 31/12/2022 e em 30/06/2024 não muda nenhuma posição anterior ao corte.
- Uma segunda conta, barra a barra, a partir só das posições decididas, deu o mesmo total líquido (0,6144).
- Os preços têm 31 velas de 4 h por semana e nenhum buraco maior que um fim de semana ou feriado. 27 dos 2.064 arquivos falharam na primeira passada e foram baixados depois, antes da rodada.

**Exploratório (visto depois; não confirma nada):**
- O ouro deu 0,48 dos 0,61 de ganho líquido, quase todo em 2025 e janeiro de 2026. Sem o grupo ouro, o Sharpe cai de 0,70 para 0,25.
- Sem janeiro de 2026, o Sharpe da carteira cai para 0,55.
- O câmbio perdeu no período comum e em 2011 a 2026 (Sharpe −0,49, intervalo de −0,94 a −0,04). Tirar o câmbio subiria o Sharpe para 1,03, mas essa escolha seria feita olhando o resultado: só dados novos podem testá-la.
- A volatilidade realizada foi 19%, acima dos 15% de alvo (item 2 deste adendo explica parte).
