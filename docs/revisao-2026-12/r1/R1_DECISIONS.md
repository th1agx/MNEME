# R1 — Decisões

10/12/2026. Recomendações da auditoria R1. Nenhuma foi aplicada.

## 1. Decisões recomendadas (técnicas)

| # | Decisão | Motivo | Evidência |
|---|---|---|---|
| T1 | A chave do armazém é o instrumento; a fonte e o lado vão em colunas | Evita séries mistas sem mexer nos consumidores | `R1_CURRENT_DATA_STATE.md`, seção 2 |
| T2 | Manter Parquet, `ArmazemVelas` e `ArmazemEventos` | Funcionam, são baratos na A1 e já fazem ponto no tempo | `dados/armazem.py`, `dados/eventos.py` |
| T3 | Catálogo de instrumentos em JSON + dataclass, sem biblioteca nova | Substitui dez listas divergentes | `R1_INSTRUMENT_SPECIFICATION.md`, seção 1 |
| T4 | Uma função de coleta por provedor, sem hierarquia de classes | Mesmo padrão de `FonteBinance` e `dukascopy.baixar_dia` | `R1_MARKET_DATA_ARCHITECTURE.md`, seção 4 |
| T5 | Vela ruim nunca é corrigida, inclusive no Yahoo | Regra já declarada no armazém e violada em `velas_yahoo` | Q3 da auditoria de qualidade |
| T6 | Atributo ausente em vez de inventado | `volume_comprador = volume / 2` cria um delta sempre zero no Forex | Q2 da auditoria de qualidade |
| T7 | Começar o relatório de qualidade só registrando, sem recusar | Calibrar limiares com dado real antes de bloquear | R1.3 |
| T8 | Toda migração de dados é reversível, testada em cópia | Os dados ao vivo não podem ser recriados | R1.2 |

## 2. Alternativas descartadas

| Alternativa | Por que não |
|---|---|
| Trocar Parquet por PostgreSQL, TimescaleDB ou DuckDB | Volume pequeno; mais um serviço na A1; nenhum problema encontrado é de armazenamento |
| Framework de dados de mercado pronto (bibliotecas genéricas de coleta) | Esconde a origem e o lado, que são exatamente o problema; dependência nova sem necessidade |
| Continuar com PAXG como `XAUUSD` e "corrigir" o preço por um fator | O token tem prêmio variável, horário e liquidez próprios; um fator não transforma um instrumento em outro |
| Usar Yahoo como fonte principal de Forex | Não oficial, sem lado declarado, sem garantia |
| MT5 na A1 | O pacote Python oficial só roda no Windows |
| Serviços pagos de dados (Forex e ouro em tempo real) | Charter: custo zero; Dukascopy + conta demo cobrem o necessário, se a demo for possível |
| Apagar o histórico misturado | Os dados ao vivo não se recriam; mover ou filtrar por `origem` basta |
| Tabelas novas de `Quote` e `OrderBook` agora | Nenhuma fonte as preenche ainda; o livro de cripto já existe como evento |

## 3. Decisões que dependem do dono

| # | Pergunta | Opções | Recomendação |
|---|---|---|---|
| D1 | Qual fonte ao vivo para Forex? | (a) OANDA demo, com conta e credencial no `.env`; (b) continuar no Yahoo, marcado como indicativo; (c) Dukascopy com atraso | **(a)**, depois de confirmar que a conta demo é aceita para residentes no Brasil. Se não for, (b) com o Forex do motor só em expiração fixa |
| D2 | O que fazer com o mercado `ouro` do motor até existir XAU/USD ao vivo? | (a) Sombra, com motivo "sem fonte de XAU/USD"; (b) continuar com PAXG, renomeado e marcado como aproximação; (c) usar o TradingView M5 também no motor | **(a)**. Resultados em PAXG não valem para ouro |
| D3 | Trocar os custos supostos de cripto (`custo_bps` 20) por custos medidos do livro? | Sim / não / só relatório | **Só relatório** na R1.6; a troca no motor é mudança operacional e fica para depois de medir |
| D4 | Parar de inventar `volume_comprador` no histórico da Dukascopy, sabendo que isso muda atributos de modelos de Forex? | Sim / não | **Sim**, com o retreino seguindo o processo normal de promoção |
| D5 | O Risk Engine pode recusar operação por qualidade de dado (além da idade)? | Sim, depois de calibrar / não | **Sim, depois** de 30 dias de relatório (R1.3) mostrando os limiares |
| D6 | O serviço `traders` (robô antigo, com coleta própria em SQLite e DexScreener) deve rodar na A1? | Manter / perfil próprio / desligar | Decidir com a medição R1.0; o Charter diz que ele não roda como serviço, mas o compose o sobe por padrão |
| D7 | Aceitar a chave gratuita do FRED (ALFRED) para o histórico macro com versões? | Sim / não | **Sim**, se o dono quiser estudar reação a dados macro sem revisão |

## 4. Riscos que continuam abertos

| Risco | Situação |
|---|---|
| A troca de fornecedor de Forex e ouro entre treino (Dukascopy) e uso (OANDA) | Menor que hoje, mas existe; a R1.5 mede antes de aceitar |
| Termos de uso de Yahoo, Dukascopy, Nasdaq e do calendário semanal | Não verificados nesta auditoria |
| Fontes não oficiais mudarem o formato sem aviso | O relatório de qualidade (R1.3) detecta; não evita |
| O TradingView depende do plano e do navegador do dono | Fica restrito à Fimathe |
