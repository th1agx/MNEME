# MNEME Sinais (extensão do Chrome)

Mostra os sinais do MNEME num card no canto da Quotex ou da IQ Option. **Só desenha:** não lê, não clica e não opera nada na corretora. Quem decide entrar e clica é sempre a pessoa. As regras da Quotex (cláusula 2.5.2 das Rules of Trading Operations) proíbem software operando no lugar do cliente.

## Como chega o sinal

Tudo fica na VPS:
1. O motor decide.
2. O serviço `sinais` lê o diário (só leitura) e responde **apenas dentro da VPS** (127.0.0.1:8787), sem nenhuma porta aberta para a internet.
3. Neste computador, um **túnel SSH** liga o `127.0.0.1:8787` local ao da VPS.
4. A extensão consulta o túnel a cada 2 segundos.

Os sinais aprovados e os testes demo continuam vindo do cenário escolhido em `dados/digitais/cenario.json` na VPS (exemplo em `robo/digitais_cenario.exemplo.json`). O HUD também mostra, numa seção própria, as operações Forex recentes da carteira `sombra_atual`, lidas do diário do motor. Essa seção identifica **paridade**, **timeframe**, **compra/venda**, horário, resultado e P&L simulado. Ela não mistura esses registros com recomendações aprovadas nem com o placar oficial.

## Instalar

1. Configure o acesso à VPS uma vez: `bash colaborar/configurar.sh`.
2. Ligue o túnel: `bash colaborar/tunel-sinais.sh instalar` (no macOS fica ligado sozinho). Confira com `bash colaborar/tunel-sinais.sh testar`.
3. No Chrome, abra `chrome://extensions`, ligue o **Modo do desenvolvedor**, clique em **Carregar sem compactação** e escolha esta pasta (`extensao/`).
4. Nas **opções** da extensão, cole a chave `MNEME_SINAIS_LER` do `.env` (vem no e-mail de chaves do projeto).
5. Abra a corretora: o card aparece no canto inferior direito. Dá para arrastar pelo topo e minimizar.

## O card

- **prepare** (até 1 min antes) → **ENTRE AGORA** (15 s a partir do minuto de entrada) → **em andamento** → **resultado**.
- 🟢 CALL ou 🔴 PUT, ativo, expiração e contagem regressiva. O botão 🔔 no topo liga ou desliga o som dos avisos; clique em **Todas ▾** para escolher a paridade dos sinais. Os pares Forex vistos pelo motor também entram nesse seletor.
- Clique em **▦** para abrir o histórico do cenário: ele separa testes demo de recomendações paper e mostra ganhos/perdas, taxa de acerto, expectativa por operação, payout médio e ponto de equilíbrio por paridade e hora de Brasília. Empates não entram na taxa; o histórico mede o que ocorreu, não promete resultado futuro.
- A primeira abertura desta versão começa em **Todas**: o motor continua acompanhando todos os pares e o card mostra qualquer indicação ativa. Escolher um par passa a filtrar apenas o que aparece no card.
- **Recomendação aprovada**: só entra no placar e no alerta principal quando o Motor e o Risk Engine aprovaram o sinal em `paper`.
- **Teste em validação · conta demo**: hipóteses em sombra aparecem separadas, com paridade, direção, horário e alerta próprio. Não contam no placar oficial nem são recomendação para dinheiro real.
- **Forex · sinais do motor em simulação**: últimas operações Forex da carteira sombra aparecem em uma lista separada, com estado aberto/ganho/perda e P&L simulado. São registros de estudo, não execução real.
- **"entrei" + payout %**: registra na VPS (`dados/digitais/entradas.db`) o que a corretora mostrou. É a captura assistida do Motor 02, que mede o payout e o resultado reais.
