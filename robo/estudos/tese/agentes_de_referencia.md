# O que aproveitar de agentes de trading existentes

18/12/2026. Só leitura: nenhum código de terceiros foi executado, nada foi implementado, e o gravador não foi tocado.

Versões lidas:

| Projeto | Versão | Licença | O que isso permite |
|---|---|---|---|
| TradingAgents 0.7.1 (Python, 27/10/2026) | `c454491` | Apache-2.0 | Adaptar, com crédito |
| TradingAgents 1.0.3 (TypeScript, 13/12/2026) | `1d94c9c` | Apache-2.0 | Adaptar, com crédito |
| FinRobot | `b22459c` | Apache-2.0 | Adaptar, com crédito |
| AI Quant Arena | `8c0db8c` | README diz MIT, mas falta o arquivo | Só ideias |
| Freqtrade | `89e96f9` | GPL-3.0 | Só ideias, sem copiar código |

## Resumo

1. **Nenhum dos quatro prova que a LLM ganha dinheiro.** Não há resultado medido nos repositórios que sirva de evidência para nós. O que se aproveita é engenharia.
2. **O MNEME já confere fatos com mais rigor que eles.** O que falta é dividir o raciocínio em etapas, cobrar uma posição e devolver o resultado à LLM.
3. **O problema maior não era o que vínhamos medindo.** A LLM quase sempre espera: 113 das 114 teses do gravador e as 60 respostas do diagnóstico. Sem posição, não há como medir se ela entende o mercado.

## O que os dados do MNEME mostram

Contagem nas respostas já coletadas:

| Conjunto | Respostas | Escolheram um plano | Planos aceitos |
|---|---|---|---|
| Gravador, tese.1 | 30 | 1 | 1 |
| Gravador, tese.2 | 84 | 0 | 0 |
| Comparação, tese.3 (A e B) | 81 | 31 | 0 |
| Comparação, tese.4 (A e B) | 81 | 0 | 0 |
| Diagnóstico, 4 variantes | 60 | 0 | 0 |

Havia planos disponíveis em todos os dossiês dos conjuntos B e C (média de 4,4 e 5,9 por caso).

Esperar não é falha. Mas esperar sempre não mostra entendimento: uma regra fixa "aguardar" daria o mesmo resultado. Nesse ritmo, o estudo da tese em sombra também nunca chega às 200 operações que exige.

Uma causa provável está no pedido. O da tese.4 diz que aguardar é correto "quando as evidências se contradizem", e há quase sempre alguma contradição entre quatro tempos, técnicas, modelo e fluxo. O TradingAgents diz o contrário (seção 1, item 2). Isso é hipótese, ainda não testada.

## Como cada projeto resolve

| Tema | TradingAgents 0.7.1 | TradingAgents 1.0.3 | FinRobot | MNEME hoje |
|---|---|---|---|---|
| Especialistas | 4 analistas em paralelo, cada um com histórico próprio e só o relatório como saída (`graph/setup.py`) | 4 agentes, chamados pelo principal conforme a pergunta | Papéis em sequência fixa; quase toda a análise é código | Especialistas em código; uma LLM lê tudo de uma vez |
| Análise técnica | A LLM escolhe até 8 indicadores e consulta um retrato verificado (`yahoo/snapshot.py`) | Indicadores com definição, trajetória no tempo e datas de cruzamento | Calculada por código, voltada a ações | Mais rica que a deles, mas só a última vela |
| Fundamentos | Balanços e notícias | Balanços, estimativas, macro | Parte mais forte: DCF, múltiplos, dividendos | Não se aplica a cripto; calendário e notícias entram resumidos |
| Bull e Bear | Duas chamadas separadas; a segunda lê e rebate a primeira | Sem debate fixo. Há um método de cenários e um de contestação da tese | Escrito nas instruções, mas **nenhum código chama** | Um só JSON preenche os dois lados; sai espelhado |
| Síntese | Um gerente julga o debate, um trader propõe e outro gerente decide, após 3 papéis de risco | O agente principal responde citando ids | **O código decide** compra, venda ou espera; a LLM explica | A mesma chamada analisa e decide |
| Memória | Decisão, resultado real e lição de 2 a 4 frases, relidos depois | O mesmo, com corte por data | Relatórios salvos e comparáveis | Resultado apurado e guardado, mas a LLM nunca lê |
| Contra invenção | Pede para usar o retrato verificado; nada confere depois | Cada número aponta para o id de um resultado gravado | Lista de números permitidos, correção por código e aviso | Filtro em código; recusa a resposta inteira |
| Modelos | Rápido para analistas e debate, forte para os dois gerentes | Nível por agente | Um modelo para todos | Um modelo, sem raciocínio |

O AI Quant Arena é um agente único com ferramentas, que relê os próprios textos a cada ciclo. O pedido incentiva a operar e a LLM define o tamanho da posição. Não serve de modelo para o MNEME, porque contraria nossa regra de risco.

Dois cuidados com o que se lê por aí:

- **O debate Bull/Bear saiu da versão atual do TradingAgents.** Na 1.0.3 ele não aparece no código; a contestação virou um método opcional. O repositório não explica o motivo.
- **O FinRobot faz o que você não quer.** O código define o veredito e obriga a LLM a repeti-lo (`apply_canonical_override`). A LLM só escreve a justificativa.

## 1. O que eles fazem e o MNEME ainda não faz

1. **Separam quem defende de quem julga.** No TradingAgents 0.7.1, alta, baixa e decisão são chamadas diferentes. No MNEME, uma chamada preenche tudo.
2. **Cobram uma posição com força.** O juiz é instruído assim: conflito sozinho não justifica esperar; escolha o lado mais forte, na medida em que ele vence; espere só se continuar equilibrado depois de pesar.
3. **Separam a opinião da operação.** O FinRobot mantém a direção mesmo quando não dá para publicar um preço-alvo. No MNEME, "aguardar" apaga a opinião.
4. **Devolvem o erro para correção.** O FinRobot refaz a etapa com o pedido original, a resposta e o motivo da falha (`pipelines/runner.py`). O MNEME recusa e descarta.
5. **Aprendem com o resultado.** A decisão vencida vira lição, e só entra em análises posteriores à data em que o resultado ficou conhecido.
6. **Usam níveis de modelo.** O mais forte fica só para julgar.
7. **Mostram trajetória.** A 1.0.3 pede o caminho do indicador na janela e a data dos cruzamentos, não só o último valor.

## 2 e 3. Técnicas aproveitáveis e o problema que cada uma ataca

| Técnica | Origem | Problema do MNEME | Evidência do problema |
|---|---|---|---|
| Alta e baixa em chamadas separadas, sem uma ver a outra | TradingAgents 0.7.1, com isolamento da 1.0.3 | Hipóteses espelhadas | 56 de 81 na tese.4; 14 de 15 com a tese primeiro |
| Poder apresentar poucos argumentos ou nenhum; proibido torcer evidência contrária | FinRobot, `bull_agent.md` e `bear_agent.md` | Listas enchidas com evidência neutra | 5 de 7 respostas com até 2 evidências direcionais |
| Juiz que precisa pender para um lado e dizer quanto | TradingAgents 0.7.1 | Espera em todos os casos | 60 de 60 no diagnóstico |
| Opinião (direção e força) separada do plano | FinRobot | Não há o que medir quando espera | 84 de 84 na tese.2 |
| "Do que a decisão depende" e "o que me faria mudar de ideia" | FinRobot, `judge_agent.md` | Invalidação vira só um id de nível | Lado errado em 11 de 69 no conjunto B |
| Número por referência: a LLM cita o id e o código escreve o valor | FinRobot; ids da 1.0.3 | Perda de preços e níveis | 0,2 número por tese, contra 1,4 na tese.3 |
| Uma nova tentativa com o motivo da recusa | FinRobot | Resposta boa perdida por uma frase | 20 das 40 recusas do diagnóstico foram "distância sem número" |
| Lição a partir do resultado, com corte por data | TradingAgents | A LLM não aprende com o que passou | `resultados` existe e nada o lê |
| Raciocínio ligado só no juiz | TradingAgents, dois níveis | Raciocínio custa 5 vezes mais tempo | 122 s contra 25 s |

As instruções Bull, Bear e Juiz do FinRobot são o melhor texto que encontrei para o nosso formato, porque já usam evidências com id. Como nenhum código as chama, são uma boa ideia sem prova de uso.

**Freqtrade:** confirma que o simulador do MNEME está no caminho certo. Stop e alvo na mesma vela já contam como stop, e já há testes contra olhar o futuro. Três ideias para depois:

- **Detector automático de vazamento:** recalcula cada indicador com dados cortados e aponta a coluna que mudou. Generaliza testes que hoje são escritos um a um.
- **Pausa por ativo e por lado** depois de vários stops. Hoje a pausa do MNEME é por estratégia.
- **Saída por motivo próprio.** O MNEME já registra se o preço cruzou a invalidação da tese, mas não mede o resultado de sair ali.

## 4. O que cabe no código atual, sem reconstrução

| Arquivo | Muda | Fica igual |
|---|---|---|
| `quadro/` (especialistas, esquema, coordenador) | Nada no primeiro passo | Evidência tipada, com hora e origem. É melhor que o texto livre que os agentes deles trocam |
| `analista.py` | `ClienteLLM.json` passa a aceitar raciocínio ligado por chamada | Saída por esquema, temperatura zero, conferência literal de notícias |
| `leitura.py` | Depois: trajetória curta de RSI, MACD e ADX | Cálculo dos estados |
| `desenho.py` | Depois: preço atual da LTA e da LTB no dossiê. Hoje vai só "LTA com 3 toques" | Níveis, zonas e Fibonacci |
| `quadro/tese.py` | Nada: planos, custos e simulação são reaproveitados | Tudo |
| `quadro/tese4.py` | A função `fatos` e as checagens são reaproveitadas | Continua como referência, sem integração |
| `quadro/tese_servico.py` | Depois: lições a partir de `resultados` | Gravação só de acréscimo |
| `e9/propositor.py` | Nada | Já separa Estrategista e Contestador em duas chamadas. É o padrão da casa a repetir |

Não vale trazer:

- LangGraph ou outro framework: três chamadas em sequência são uma função;
- os três papéis de risco em debate: o Risk Engine é código e tem a palavra final;
- a conversa livre entre agentes: no MNEME, o que circula é evidência tipada;
- o veredito escrito pelo código;
- o tamanho da posição escolhido pela LLM.

## 5. Recomendação

**Construir uma única versão da tese em três papéis, em sombra, e medir a opinião dela em horas passadas.**

1. **Defensor da alta** e **defensor da baixa**: recebem o mesmo dossiê e não se veem. Cada um traz de zero a cinco argumentos com ids.
2. **Juiz**, com raciocínio ligado: recebe os fatos e os dois lados. Escreve a análise primeiro e depois dá a direção, a força, do que a decisão depende, o que o faria mudar de ideia e, separado, o plano ou aguardar.
3. **Código**: calcula fatos, confere ids e direções, escreve os números e devolve o erro uma única vez. O Risk Engine não muda.

A memória de lições fica para depois. Se entrar junto, não dá para saber o que causou a melhora.

### Como medir sem esperar o gravador

As velas guardadas permitem remontar o dossiê de horas passadas, só com o que existia em cada instante. O modelo foi lançado antes desse período, então não pode ter decorado os preços. Isso troca 15 casos por centenas. É preciso conferir antes quais fontes têm histórico: fluxo, notícias e previsões podem faltar em parte do período.

- **Medida principal:** acerto da direção nas horas seguintes, contra a regra de H4 e contra uma única chamada com o mesmo tempo total de LLM. Sem essa segunda referência, não dá para saber se dividir ajudou ou se só gastou mais.
- **Medidas de apoio:** classificações falsas, hipóteses espelhadas, números citados e fração de esperas.
- **Amostra:** distinguir 55% de 50% exige cerca de 780 casos independentes. Horas vizinhas e os três ativos andam juntos, então é preciso mais, ou aceitar detectar só diferenças maiores. A conta final entra no pré-registro.
- **Parada:** critério escrito antes e uma rodada só. Se não vencer as duas referências, a divisão em papéis é abandonada, sem ajuste de texto para passar.

### Custo e riscos

- Cerca de 170 s por caso (25 + 25 + 122), sem contar nova tentativa. São 14 horas de máquina para 300 casos.
- Ao vivo, seriam 8 a 9 minutos para os três ativos. O gravador começa no minuto 6 e o limite é o minuto 15: fica no limite.
- O defensor pode exagerar, porque é pago para defender. Por isso ele pode ficar sem argumentos e o juiz vê os fatos.
- O qwen3:8b pode ser fraco para julgar. Se os defensores forem bem e o juiz não, o próximo teste é trocar só o modelo do juiz. O TradingAgents sugere, para uso local, modelos de 20B e 30B no nível forte. A máquina tem 16 GB, então isso precisa ser verificado antes.

## Limites deste estudo

- Li o código dos trechos ligados às perguntas, não cada arquivo dos quatro projetos.
- Nenhum projeto foi executado. As afirmações são sobre o que o código faz, não sobre a qualidade das respostas.
- Os projetos usam modelos comerciais grandes por padrão. O que funciona neles pode não funcionar em um modelo local de 8B.
