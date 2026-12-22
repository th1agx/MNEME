# Nota: LangGraph, divergência entre documentos

18/12/2026. Só análise. Nenhum documento de arquitetura foi editado.

**Conclusão: não adotar agora.** Vale a D-11, mais recente e baseada no código. Os outros textos precisam ser corrigidos.

## A divergência

| Documento | O que diz |
|---|---|
| `docs/architecture/TECH_STACK.md`, tabela | "Adotar", fase 7 |
| `docs/architecture/TECH_STACK.md`, stack final | "LangGraph + Ollama" |
| `ADR/0003` | Usar nos fluxos analíticos. Mas a situação é **"proposta"**, não aceita |
| `docs/revisao-2026-12/MNEME_DECISIONS.md`, D-11 | Não agora: nenhum fluxo exige, e custa memória e manutenção na A1 |
| Código e `RASTREABILIDADE.md` | Não existe |

`SYSTEM_OVERVIEW.md`, `MULTI_AGENT_ARCHITECTURE.md`, `ORACLE_ALWAYS_FREE_DEPLOYMENT.md`, `ANALISE_CRITICA.md` e `ROADMAP.md` também o citam como parte do desenho.

O Product Charter lista o LangGraph como "não implementado". Por ele, o item continua no escopo: adiar não é retirar.

## O que o D1 ensinou

O debate tem três papéis e uma correção, e retoma depois de interrupção. Tudo em Python e SQLite, sem LangGraph. Ele retoma por braço: se parar no Juiz, refaz Bull e Bear daquele caso, o que custa cerca de 1 minuto.

Logo, o gatilho da D-11 ("mais de 3 passos com retomada") está frouxo: o D1 quase o atinge e não precisou da biblioteca.

## Texto proposto

**`TECH_STACK.md`, linha da tabela:**

> | LangGraph | **Não agora** | Se o gatilho da D-11 ocorrer | Nenhum fluxo atual exige estado e retomada que Python e SQLite não resolvam; custa memória e manutenção na A1 | Código próprio com SQLite |

**`TECH_STACK.md`, stack final:**

> LLM         Ollama com Qwen pequeno, sob demanda, em código próprio (LangGraph: D-11)

**`ADR-0003`, situação e nota no topo:**

> **Situação:** adiada em parte. Continua valendo: LLM fora do caminho da ordem, e risco, decisão e execução em código comum. Fica adiado: adotar o LangGraph, conforme a D-11 de 12/2026.

**`MNEME_DECISIONS.md`, D-11, "Reverteria":**

> Um fluxo em uso que cumpra o gatilho abaixo, com nova ADR antes de adotar.

**Demais documentos:** trocar "LangGraph" por "fluxo analítico em código próprio" nos diagramas, ou marcar como "planejado, condicionado à D-11".

## Gatilho para adotar

Todas as condições:

1. há um fluxo **em uso** com mais de 3 passos, que se ramifica conforme o resultado ou espera uma pessoa ou fonte por horas;
2. refazer passos perdidos já custou mais de 1 hora de inferência numa semana, medido;
3. guardar cada passo em SQLite foi tentado e ficou mais difícil de manter;
4. um teste curto mostra que a memória cabe na A1 e que a retomada funciona;
5. o fluxo continua fora do caminho da ordem.

Candidato mais provável: investigar um evento macro em várias fontes, com aprovação humana no meio.
