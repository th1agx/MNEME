# Enviar XAUUSD M5 do TradingView ao MNEME

O receptor aceita somente velas M5 fechadas de `OANDA:XAUUSD`. O OHLC fica numa série nativa `velas_5m/OANDA_XAUUSD`; não é convertido em cinco velas M1 e não recebe volume inventado. A cotação continua sendo da fonte OANDA selecionada no TradingView.

O alerta Pine abaixo é somente o transporte dos candles ao MNEME. Desative notificações sonoras, pop-up, app e e-mail na janela do alerta; deixe habilitada somente a URL do webhook. Não gera sinal de compra/venda para você.

## Segredos

Gere duas chaves aleatórias diferentes (32 bytes cada). Configure `TRADINGVIEW_WEBHOOK_SECRET` e `MNEME_MARKET_READ_SECRET` como secrets do projeto Pages `mneme`. Na VPS, crie `robo/.env.tradingview` com:

```dotenv
MNEME_TRADINGVIEW_CANDLES_URL=https://mneme-1b8.pages.dev/api/market/tradingview
MNEME_TRADINGVIEW_READ_SECRET=mesma-chave-de-leitura-do-Pages
```

No TradingView, a chave de escrita vai no campo **Chave do webhook** do indicador. Não coloque nenhuma chave no repositório.

## Alerta no TradingView

1. Abra `OANDA:XAUUSD` no gráfico e selecione `5m`.
2. Em Pine Editor, abra `mneme_oanda_xauusd_m5.pine`, adicione ao gráfico e informe a chave de escrita.
3. Crie um alerta para esse indicador e selecione **Any alert() function call**.
4. Ative **Webhook URL** com `https://mneme-1b8.pages.dev/api/market/tradingview` e salve o alerta.

O script envia OHLC ao fechamento de cada vela. Se não houver alerta ou conexão, o coletor não inventa dados. A chave de leitura só autoriza a VPS a baixar as velas; a chave de escrita só autoriza alertas a acrescentá-las. Reenvios da mesma vela não a sobrescrevem.

## Inicialização

Exporte também o JSON completo na página Configurações → Fimathe. Copie-o para `/dados/operacao/fimathe_xauusd_config.json` na VPS. O acompanhamento só roda com parâmetros completos e M5/quatro velas do canal; sem esses parâmetros ele fica em observação.

Após configurar os secrets, publicar a versão da `main` e instalar os arquivos na VPS, inicie o perfil `tradingview` do Compose em `robo/`. O fluxo de deploy do Worker aplica a migração D1 que acompanha `migrations/`. O coletor busca velas a cada 15 segundos e grava Parquet. O rastreador reavalia os candles recebidos, adiciona cada sinal/entrada/saída uma única vez a `/dados/operacao/fimathe_xauusd_operacoes.jsonl` e atualiza `/dados/operacao/fimathe_xauusd_status.json` com acertos, perdas, P&L líquido e posição aberta. As saídas são simuladas com os custos da configuração; nenhuma ordem é enviada.
