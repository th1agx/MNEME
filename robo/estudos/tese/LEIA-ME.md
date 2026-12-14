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

qwen3:8b, Apple M5 com 16 GB, versão `tese.1`, 14/12/2026:

| Medida | Resultado |
|---|---|
| Respostas aceitas na conferência | 12 de 12 |
| Tempo médio por resposta | 22,8 s |
| Cenário de H4 igual à regra (casos em que a regra decide) | 8 de 8 |
| Escolha | aguardar em 12 de 12 |

Falhas vistas lendo as respostas, que a conferência não pega:

- afirma "lateral em todos os horizontes" quando há tempos em alta ou em baixa (casos 1 e 10);
- coloca quase todas as evidências como "a favor", sem separar o que pesa.

Como sempre aguardou, ainda não há operação simulada para julgar se a escolha é boa.

## Como melhorar

- Prompt, regra dos planos e conferência ficam em `mneme/quadro/tese.py`.
- Mudou o que o modelo lê ou as regras: suba `VERSAO` e anote num adendo datado do registro (`estudos/e9/registro_t1_tese_sombra.json`). Versões diferentes não se misturam na medição.
- Não ajuste o prompt só para o modelo operar mais. Mudança boa é a que reduz erro de leitura ou melhora o resultado simulado fora das 12 situações usadas no ajuste.
- Só um gravador ao vivo alimenta a medição oficial. Testes de cada pessoa usam a própria pasta (`MNEME_TESE`).
