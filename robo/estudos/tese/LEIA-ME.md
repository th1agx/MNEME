# Comparar modelos na tese em sombra

Roda modelos sobre as mesmas 12 situações fixas (`situacoes.json`: BTC, ETH e SOL, só dados de mercado). Mede o **texto** da tese, não resultado de operação. Nada é operado.

Não precisa de acesso ao servidor, de chave nem de serviço pago.

## Como rodar

A partir da pasta `robo/`, com o [Ollama](https://ollama.com) instalado e ligado:

```bash
ollama pull qwen3:8b
uv run python estudos/tese/comparar.py qwen3:8b      # aceita vários modelos
uv run python estudos/tese/comparar.py --resumo
uv run pytest -q tests/test_quadro_tese.py           # não usa modelo de verdade
```

As respostas ficam em `dados/tese/comparacao.jsonl` (fora do Git). O endereço do modelo é `MNEME_LLM_URL` (padrão: `http://127.0.0.1:11434`).

## Referência medida

qwen3:8b, Apple M5 com 16 GB. As situações foram guardadas na `tese.1`; o script as mostra na versão atual (os níveis ganham a distância em ATR). As evidências são as mesmas.

| Medida | tese.1 (14/12/2026) | tese.2 (15/12/2026) |
|---|---|---|
| Respostas aceitas na conferência | 12 de 12 | 11 de 12 |
| Tempo médio por resposta | 22,8 s | 49,8 s |
| Cenário de H4 igual à leitura do dossiê | 8 de 8 (só as que tinham direção) | 12 de 12 (inclui "indefinida") |
| Escolha | aguardar em 12 de 12 | aguardar em 11 de 11 |

Na tese.1 a conferência deixava passar leituras erradas (por exemplo "lateral em todos os horizontes" com tempos em alta ou em baixa). A tese.2 recusa o que não bate com as evidências, e a recusa vira "aguardar": o estado de cada tempo, o cenário de H4, frases como "em diferentes horizontes", "próximo" ou "longe" sem número, e invalidação fora do espaço entre a entrada e o stop. A recusa da tese.2 nesta referência foi correta: o texto dizia H1 "indefinida" e a leitura era "lateral".

Aguardar não é falha. O que se mede é se a leitura e a justificativa batem com as evidências.

## Como melhorar

- Prompt, regra dos planos e conferência ficam em `mneme/quadro/tese.py`.
- Mudou o que o modelo lê ou as regras: suba `VERSAO` e anote num adendo datado do registro (`estudos/e9/registro_t1_tese_sombra.json`). Versões diferentes não se misturam na medição.
- Não ajuste o prompt só para o modelo operar mais. Mudança boa é a que reduz erro de leitura ou melhora o resultado simulado fora das 12 situações usadas no ajuste.
- Só um gravador ao vivo alimenta a medição oficial. Testes de cada pessoa usam a própria pasta (`MNEME_TESE`).
