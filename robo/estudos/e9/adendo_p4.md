# Adendo ao registro P4

## 2026-12-14: dispensa de revisão anotada e retirada; rodada interrompida

1. Anotei aqui que o dono tinha dispensado a revisão independente e, com isso, iniciei `rodar_p4.py` nos dados reais.
2. Durante a execução o dono pediu que P4 e P5 sejam revisados pelo Codex, sem executar nos dados reais antes da aprovação. A dispensa fica retirada e o registro volta a valer como está.
3. Interrompi o processo. Ele tinha calculado em memória F1_momentum em 4h e em 1d. **Nenhum arquivo foi gravado** (`dados/e9/p4.json` não existe) e **nenhum resultado foi exibido ou lido**: a saída só trazia o nome da família e "ok".
4. Antes disso, conferi funding na grade horária (soma igual nos três ativos), o período aberto (até 2026-01-31) e rodei os 17 testes sintéticos. Essa conferência é de quem escreveu o código e não substitui a revisão.

Nenhuma regra, parâmetro ou critério mudou.

## 2026-12-14 14:07: liberação para rodar sem revisão independente

- O dono do projeto respondeu "sim, rode o P5 e o P4 sem revisão". Os resultados **não têm conferência independente**.
- Regras, parâmetros e critérios seguem os do registro. Fevereiro a julho de 2026 e o período selado continuam intocados.
- Qualquer candidata precisa ser conferida antes de se usar a confirmação.
