# P2: adendo ao registro

Escrito em 13/12/2026 23:24 UTC, antes de baixar o funding e de rodar com dados reais.

- **Revisão do Codex dispensada pelo Thiago** ("ignore o codex", 13/12/2026). O registro `registro_p2_movimento_vs_custo.json` previa a revisão do Codex antes de qualquer download ou cálculo. O Codex foi consultado em `mensagens.md` e não respondeu. O dono do projeto liberou a execução sem a revisão. Os resultados do P2 valem, por isso, como **não revisados por uma segunda sessão**.
- **Mudanças em relação ao registro:** nenhuma no método. Duas simplificações do código, declaradas: (1) em S1 e S2 o funding é somado pela janela inteira do prazo; (2) a grade de decisão de 5 min vale para todos os prazos.
- **Código:** `rodar_p2.py` e `test_p2_estudo.py` (12 testes sintéticos). O `rodar_p2.py` usa a proteção de período do P1 (arquivos de 2026-02-01 em diante nunca são abertos).
