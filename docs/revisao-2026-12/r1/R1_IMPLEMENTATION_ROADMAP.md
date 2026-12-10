# R1 — Roteiro de implementação

Proposta de 10/12/2026. **Nada daqui foi implementado.** Cada entrega começa só com autorização do dono.

Regras para todas as entregas:

- Não mudar estratégias, modelos, pesos, critérios de promoção nem parâmetros operacionais.
- Não apagar dados no servidor. Toda migração de dados é reversível e testada em cópia.
- Suíte completa verde antes e depois (`uv run python -m pytest -q` em `robo/`; `npm test` na raiz).
- Cada entrega termina com o relatório de verificação da skill `mneme-verificacao`.

## 1. Ordem recomendada

A sequência sugerida no pedido foi reorganizada. O motivo: a medição na A1 e o catálogo precisam vir antes de tudo, e a separação do PAXG é barata e tira o erro mais grave já na segunda entrega.

| Ordem | Entrega | Depende de |
|---|---|---|
| R1.0 | Medir o estado real na A1 (só leitura) | — |
| R1.1 | Catálogo de instrumentos, sem mudar comportamento | — |
| R1.2 | Origem e lado nas velas; separar o PAXG do `XAUUSD` | R1.0, R1.1 |
| R1.3 | Relatório de qualidade e checagens novas | R1.1 |
| R1.4 | Histórico Dukascopy com BID e ASK | R1.1, R1.2 |
| R1.5 | Fonte ao vivo de Forex e XAU/USD | R1.2, R1.4, decisão D1/D2 |
| R1.6 | Custos de cripto medidos | R1.1 |
| R1.7 | Consumidores na representação nova (treino, motor, E9, digitais) | R1.2 a R1.5 |
| R1.8 | Testes de consistência e observabilidade contínua | R1.3, R1.7 |

**Em paralelo:** R1.1, R1.3 e R1.6 não mexem nos mesmos arquivos depois que o catálogo existir. R1.4 pode correr junto com R1.3. R1.5 espera a decisão do dono sobre a fonte.

```mermaid
flowchart LR
  R10[R1.0 medir A1] --> R12
  R11[R1.1 catálogo] --> R12[R1.2 origem/lado + PAXG]
  R11 --> R13[R1.3 qualidade]
  R11 --> R16[R1.6 custos cripto]
  R12 --> R14[R1.4 Dukascopy BID+ASK]
  R14 --> R15[R1.5 fonte ao vivo]
  R12 --> R15
  R15 --> R17[R1.7 consumidores]
  R13 --> R18[R1.8 consistência]
  R17 --> R18
```

## 2. Entregas

### R1.0 — Medir o estado real na A1

| Item | Conteúdo |
|---|---|
| Problema | Nenhum número de qualidade foi medido; não se sabe quais pares e períodos existem nem quando cada fonte entrou |
| Arquivos | Nenhum no código. Resultado em `docs/revisao-2026-12/r1/R1_A1_MEDICOES.md` |
| Como | Comandos de leitura de `R1_CURRENT_DATA_STATE.md` (seção 6) e `R1_DATA_QUALITY_AUDIT.md` (seção 7), rodados pelo dono ou com acesso autorizado |
| Riscos | Nenhum, se só leitura. Não reconstruir serviços |
| Aceite | Tabela por par: fontes, períodos, sobreposição, lacunas fora de sessão, linhas na quarentena; lista de serviços de pé |
| Testes | — |
| Regressão | — |

### R1.1 — Catálogo de instrumentos

| Item | Conteúdo |
|---|---|
| Problema | Dez listas de ativos divergentes; sessão, tick, lote e moedas de calendário não declarados |
| Arquivos | Novo `robo/mneme/instrumentos.py` e `robo/instrumentos.json`. Depois, um por vez: `forex.py` (`PARES_MONITORADOS`), `dados/dukascopy.py` (`ESCALAS`), `dados/forex_ao_vivo.py` (`MOEDAS`), `digitais/plataformas.py` (`REFERENCIA`), `motor/pine.py` (`ATIVOS`), `quadro/esquema.py` (`LOCAL_POR_MERCADO`) |
| Dependências | — |
| Riscos | Mudar o conjunto de pares monitorados por engano (o veto de calendário depende disso) |
| Aceite | Cada lista antiga passa a ser derivada do catálogo e **produz exatamente o mesmo valor de antes** |
| Testes | Teste que compara cada lista derivada com o valor literal antigo; teste de esquema do JSON; sessão do ouro e do Forex com horário de verão dos EUA |
| Regressão | Suíte completa; `git diff` sem mudança em `operacao.exemplo.json` e estratégias |

### R1.2 — Origem e lado nas velas; PAXG separado

| Item | Conteúdo |
|---|---|
| Problema | Q1 da auditoria: `XAUUSD` mistura ouro e token; Forex mistura BID e Yahoo |
| Arquivos | `dados/velas.py` (coluna `lado`, lida com padrão `indefinido`), `dados/forex_ao_vivo.py` (gravar PAXG como `PAXGUSDT`), `dados/dukascopy.py` (`lado = "bid"`), `dados/binance.py` (`lado = "ultimo"`), script de migração em `robo/scripts/` |
| Dependências | R1.0 (saber o que há no servidor), R1.1 |
| Riscos | Sem fonte ao vivo de ouro até a R1.5: o mercado `ouro` do motor fica sem dado novo e cai no `idade_maxima_dados_min` (o Risk Engine recusa). Isso é o comportamento seguro, mas precisa da decisão D2 |
| Aceite | `XAUUSD` só recebe velas de ouro à vista; `PAXGUSDT` recebe o token; velas antigas de PAXG movidas por script reversível com contagem antes e depois; nenhum consumidor quebra |
| Testes | Gravação e leitura com e sem `lado`; arquivos antigos sem a coluna continuam legíveis; o coletor nunca grava PAXG em `XAUUSD`; migração em diretório temporário |
| Regressão | Suíte completa; replay curto do motor (`python -m mneme.motor reproduzir`) antes e depois com o mesmo resultado em cripto |

### R1.3 — Relatório de qualidade e checagens

| Item | Conteúdo |
|---|---|
| Problema | Q3, Q5, Q11: correção silenciosa no Yahoo, lacunas não registradas, nenhum relatório |
| Arquivos | `dados/velas.py` (checagens de salto e preço parado, sem corrigir), novo `dados/qualidade.py`, `dados/forex_ao_vivo.py` (remover o `max`/`min` corretivo e mandar a vela ruim para a quarentena), `motor/risco.py` só se o dono aprovar recusar por qualidade (D5) |
| Dependências | R1.1 (sessões) |
| Riscos | Mais velas na quarentena no Yahoo; limiar de salto mal calibrado recusando velas boas. Começar só registrando, sem recusar |
| Aceite | `dados/mercado/qualidade/<dia>.json` por fonte e instrumento, com esperadas, recebidas, recusadas, lacunas em sessão e atraso |
| Testes | Vela inconsistente do Yahoo vai para a quarentena; lacuna em sessão é contada e fora de sessão não; preço parado por N minutos é sinalizado |
| Regressão | Suíte completa; contagem de velas gravadas por dia em cripto igual antes e depois (num replay de coleta com respostas gravadas) |

### R1.4 — Histórico Dukascopy com BID e ASK

| Item | Conteúdo |
|---|---|
| Problema | Só existe BID; `laboratorio/forex.py` não tem ASK; o spread histórico não é conhecido |
| Arquivos | `dados/dukascopy.py` (baixar `ASK_candles_min_1.bi5`, gravar com `lado`); parar de inventar `volume_comprador = volume / 2` (gravar vazio ou 0, com o catálogo dizendo que não há agressão) |
| Dependências | R1.1, R1.2 |
| Riscos | Dobra o tempo de importação e o disco do Forex; parar de inventar `volume_comprador` muda atributos `f_` no histórico de Forex. **Isso muda dados de entrada de modelos**: precisa de aprovação (D4) e o retreino fica para depois |
| Aceite | Para cada par e dia importado, BID e ASK alinhados por `conferir_cotacoes` com ASK ≥ BID em todas as velas válidas |
| Testes | Decodificação do arquivo ASK com amostra gravada; ASK < BID vai para a quarentena; escalas por par (JPY) |
| Regressão | Suíte; importação de um dia de teste em diretório temporário |

### R1.5 — Fonte ao vivo de Forex e XAU/USD

| Item | Conteúdo |
|---|---|
| Problema | Yahoo não é executável nem declara o lado; não há XAU/USD ao vivo no motor |
| Arquivos | Novo coletor (por exemplo `dados/oanda.py`), serviço no `compose.yaml` com perfil próprio até ser validado, variáveis no `.env` (nunca no Git) |
| Dependências | R1.2, R1.4; **decisões D1 e D2** |
| Riscos | Conta demo indisponível no Brasil; diferença entre Dukascopy (treino) e o novo fornecedor (ao vivo); credencial nova |
| Aceite | 14 dias de coleta em paralelo com o Yahoo, com relatório de diferença por par; lacunas em sessão abaixo de um limite definido pelo dono |
| Testes | Conversão das respostas gravadas da API; reconexão e recuperação; credencial ausente = serviço avisa e não grava |
| Regressão | Suíte; o serviço novo começa num perfil separado e não substitui o Yahoo até o aceite |

### R1.6 — Custos de cripto medidos

| Item | Conteúdo |
|---|---|
| Problema | `custo_bps` 20 fixo no motor, `TAXA` 0,1 % e `SLIPPAGE` 0,5 % no robô antigo, `CustoSpot` por parâmetro; o spread medido em `laboratorio/horizontes.py` não chega ao motor |
| Arquivos | `laboratorio/horizontes.py` (já mede) → relatório de custo por par e hora; `motor/modalidades.py` **só lê** o custo medido se o dono aprovar trocar a hipótese (D3) |
| Dependências | R1.1 |
| Riscos | Trocar o custo muda a expectativa e, portanto, as decisões: isso é parâmetro operacional e precisa de autorização |
| Aceite | Relatório de spread e slippage por par, tamanho e hora, a partir do livro coletado, com o período coberto |
| Testes | Cálculo de slippage contra livro sintético conhecido |
| Regressão | Suíte; nenhuma decisão do motor muda enquanto D3 não for aprovada |

### R1.7 — Consumidores na representação nova

| Item | Conteúdo |
|---|---|
| Problema | Treino e uso ao vivo com fontes diferentes; atributos de volume degenerados em Forex; E9 e digitais com referência misturada |
| Arquivos | `motor/treino.py` (recusar mistura de origem sem corte registrado), `laboratorio/dataset.py` (omitir família `f_` quando o instrumento não tem agressão), `laboratorio/registro.py` (gravar fonte e lado), `e9/variantes.py`, `digitais/plataformas.py`, `motor/sombra_forex.py` |
| Dependências | R1.2 a R1.5 |
| Riscos | Mudar atributos muda os modelos. O código muda, mas **o retreino e a promoção seguem o processo normal**, com aprovação |
| Aceite | Nenhum consumidor lê série com mais de uma origem sem saber; o registro de experimentos mostra a fonte |
| Testes | Treino recusa série mista; dataset de Forex sem `f_`; cripto inalterado byte a byte |
| Regressão | Suíte; impressão dos dados (`impressao_dos_dados`) de cripto igual antes e depois |

### R1.8 — Consistência e observabilidade

| Item | Conteúdo |
|---|---|
| Problema | Ninguém percebe quando uma fonte muda de comportamento |
| Arquivos | `dados/qualidade.py` (comparação entre fontes do mesmo instrumento), relatório da manhã (`manha.py`) com o resumo de qualidade, alerta no Telegram só para falha prolongada |
| Dependências | R1.3, R1.7 |
| Riscos | Alertas demais |
| Aceite | Um relatório diário com uma linha por instrumento; teste de ponta a ponta "vela entra → qualidade → leitura → decisão" para cada mercado |
| Testes | Fontes divergentes acima do limite geram aviso; fonte parada gera aviso |
| Regressão | Suíte completa e CI |

## 3. Antes de evoluir previsão e descoberta de estratégias

Precisam estar resolvidos:

1. R1.2: nenhuma série misturando instrumentos.
2. R1.4 e R1.5: Forex e ouro com fonte declarada e o mesmo fornecedor (ou diferença medida) entre treino e uso.
3. R1.7: atributos de volume só onde o volume existe.
4. R1.3: relatório de qualidade para saber se um resultado veio de dado ruim.

Cripto já está em condição de pesquisa quantitativa (fonte única, histórico e ao vivo iguais, livro e trades coletados). Forex tem histórico suficiente para pesquisa direcional (Dukascopy), mas não para custos, e o ao vivo não confere com o histórico. Ouro não tem ao vivo real no motor.
