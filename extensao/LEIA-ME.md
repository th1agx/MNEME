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
- Abra **Histórico** para ver ganhos/perdas, taxa de acerto, expectativa por operação, payout médio e ponto de equilíbrio por paridade e hora de Brasília, com testes demo e recomendações paper separados. Empates não entram na taxa.
- A primeira abertura desta versão começa em **Todas**: o motor continua acompanhando todos os pares e o card mostra qualquer indicação ativa. Escolher um par passa a filtrar apenas o que aparece no card.
- **Recomendação aprovada**: só entra no placar e no alerta principal quando o Motor e o Risk Engine aprovaram o sinal em `paper`.
- **Teste em validação · conta demo**: hipóteses em sombra aparecem separadas, com paridade, direção, horário e alerta próprio. Não contam no placar oficial nem são recomendação para dinheiro real.
- **Forex · sinais do motor em simulação**: últimas operações Forex da carteira sombra aparecem em uma lista separada, com estado aberto/ganho/perda e P&L simulado. São registros de estudo, não execução real.
- **"entrei" + payout %**: registra na VPS (`dados/digitais/entradas.db`) o que a corretora mostrou. É a captura assistida do Motor 02, que mede o payout e o resultado reais.

## Scan de engolfo na Quotex

Abra o gráfico de velas no ponto ao vivo. Na aba **Scan** do card, informe o período de vela configurado no gráfico (5, 10 ou 30 s) e clique em **Scan · 5 min**. A janela usa a aparência de 5 minutos de velas fechadas (60, 30 ou 10 velas, conforme o período) mais a vela mais à direita. Se faltarem velas visíveis, ajuste o zoom.

O Scan lê a imagem do gráfico aberto na Quotex sem túnel. Enquanto a vela aberta ainda está entrando no corpo anterior, mostra **em formação** e o percentual coberto. Quando já o cobriu, exibe **Compra** ou **Venda** e a expiração experimental, que dura uma vela a partir da entrada manual. Por exemplo, em um gráfico de 10 s, a sugestão é de 10 s. O horizonte é uma regra fixa do teste demo. A leitura pode mudar antes do fechamento; escaneie de novo para atualizar.

A cada captura, um feixe azul passa sobre o gráfico. Com movimento reduzido ativado, aparece apenas um contorno breve. O efeito deixa os controles da corretora acessíveis.

Pela imagem, a extensão não verifica o período, a idade da cotação nem se a corretora oferece a expiração escolhida. O Scan não envia ordens, não apura o resultado do teste e não entra no placar do motor.

Na conta real, o Scan identifica o engolfo e mostra o viés visual. Em **Padrões visuais OTC**, compara na mesma captura as quatro leituras. A expiração sugerida, a marcação de entradas e a apuração pertencem ao modo demo.

### Estudo OTC demo

Em **Scan**, expanda **Estudo OTC demo**. Abra um ativo OTC na conta demo e informe o nome, o payout em porcentagem e o período das velas. Selecione a estratégia que vai testar e a expiração (30 s inicial, com 5 s e 10 s disponíveis). Clique em **Scan · 5 min**. As quatro leituras usam a mesma captura. Só o cenário selecionado pode ser marcado.

Clique em **Marcar teste demo** enquanto a leitura estiver válida. Faça a entrada demo manualmente na Quotex com o mesmo lado, ativo, payout e expiração. Depois, informe ganho, perda ou empate devolvido no painel. Use **Inconclusivo** se a entrada não aconteceu, os dados não bateram ou o resultado ficou duvidoso. O horário e o atraso guardados são os da marcação no navegador. O diário fica neste Chrome e independe do túnel.

#### Protocolo exploratório OTC v1 (09/12/2026)

As três hipóteses são de previsão em dados futuros da própria Quotex demo. Cada uma é contrastada com o **Engolfo aberto** já existente, a referência. Estas são as regras registradas antes da coleta:

| Candidato | Gatilho visual | Previsão a testar |
|---|---|---|
| Engolfo confirmado | O corpo da última vela aparentemente fechada cobre o corpo oposto da anterior | A confirmação reduz o ruído da vela aberta |
| Rejeição nas bordas | Em estrutura lateral, a última vela fechada ultrapassa uma borda da faixa com o pavio, volta para dentro e fecha na direção da rejeição | O retorno à faixa antecipa continuação para dentro |
| Rompimento + reteste | Na direção da estrutura, uma vela fecha fora da faixa e a seguinte testa a borda e fecha novamente do lado de fora | O reteste favorece continuação na direção do rompimento |

Para os dois sinais de faixa, os extremos vêm somente das velas anteriores ao gatilho. A estrutura usa dois topos e dois fundos, com pivôs confirmados por uma vela fechada de cada lado. Um pixel de tolerância evita classificar um toque como rompimento. A referência de engolfo aberto é a única regra que lê a vela em formação.

O placar separa **estratégia, ativo OTC, período da vela e expiração**. Acerto é ganhos ÷ (ganhos + perdas). O saldo soma o payout do ganho, subtrai uma unidade por perda e zera empate devolvido. A média inclui empates devolvidos e exclui pendentes e inconclusivos. Os três candidatos em três expirações são nove combinações em cada período da vela, além dos controles. Registre em sessões diferentes. Poucas entradas, seleção manual, deformação da imagem, atraso e variação de payout podem explicar diferenças. Use novos dias reservados e uma comparação com a referência e com direção aleatória antes de interpretar resultado como vantagem. O placar é descritivo e o diário manual não valida nem promove nenhuma estratégia.

O equilíbrio estimado usa 1 ÷ (1 + payout médio), com o payout registrado em ganhos e perdas, expresso como fração. Empates devolvidos, pendentes e inconclusivos ficam fora. Com payout variável, a relação entre payout e resultado pode alterar o equilíbrio efetivo; confira também o saldo e a média registrados.
