# Referências externas para leitura técnica e simulação

18/12/2026. Li o código e a documentação. Não instalei nem executei nada, e não copiei código. A nossa implementação foi mantida.

## O que cada uma resolve e o que fizemos

| Referência (versão lida, licença) | Solução concreta | No MNEME |
|---|---|---|
| **smart-money-concepts** (1b62fd6, MIT) | Cada detecção sai com sentido, +1 ou −1 | **Adotado:** todo achado do dossiê leva `[alta]`, `[baixa]` ou `[sem direção]` |
| | Liquidez por topos ou fundos próximos | **Adotado:** a varredura diz quantos topos ou fundos estavam juntos no nível |
| | Separa rompimento a favor (BOS) e contra a estrutura (CHoCH) | **Adotado:** o rompimento diz se é a favor ou contra a estrutura |
| | Marca quando uma zona já foi tocada | **Adotado** para FVG, só com velas já fechadas |
| **pymarket-structure** (3502b8e, MIT) | Ciclo de vida da zona: intacta, rompida, retestada, invertida | **Adotado em parte:** varredura anulada; linha provisória, em teste, distante ou confirmada; Fibonacci desfeito |
| | Zona pelo corpo, stop pelo pavio | **Candidato.** Mudaria os planos, então exige estudo próprio |
| | Teste de paridade entre lote e vela a vela | Já temos o teste de que o futuro não muda a leitura |
| **hftbacktest** (5f3ec40, MIT) | Atraso medido e posição na fila do livro | **Não agora.** Exige dados de livro. Hoje a ordem simulada parte do fim real da decisão |
| **nautilus_trader** (6c9aeb3, LGPL-3) | Regra explícita para stop e alvo na mesma vela | Já temos, e mais conservadora: em dúvida, vale o stop. Só a ideia foi comparada |
| **hummingbot** (3351ada, Apache-2.0) | Três saídas: stop, alvo e tempo. Ignora o preço da própria vela antes da entrada | Já temos: entrada na abertura do minuto seguinte, com as três saídas |
| **vectorbt** (16eae93, Apache com Commons Clause) | Aviso sobre olhar o futuro ao misturar sinal e stop na mesma vela; varredura de muitos parâmetros | O cuidado já é seguido. A varredura não: ela facilita ajustar ao passado |

## Por que não usar as bibliotecas direto

- **smart-money-concepts olha o futuro.** O pivô usa velas dos dois lados, o FVG usa a vela seguinte, e a marca de zona tocada vem do que acontece depois. Serve para desenhar o passado, não para decidir na hora.
- **pymarket-structure** define as ondas por um oscilador. Trocar a nossa estrutura pela dele mudaria todos os níveis, sem prova de ganho.
- **vectorbt** tem restrição comercial na licença, e o MNEME tem acesso pago.
- **nautilus_trader** e **hummingbot** são plataformas inteiras de execução. O estudo não envia ordens.

## Artigo 2410.12464 (FS-ReasoningAgent)

Separa a análise de fatos da análise de opinião em notícias, e só então decide.

- **O que apoia:** separar fato de interpretação antes da decisão. É o princípio das quatro camadas.
- **O que não prova:** os testes são com dados diários, notícias e modelos pagos, entre novembro de 2023 e julho de 2024. Não há day trade em M5 ou M15.
- **Ganho pequeno e incerto:** no BTC, o sistema completo rendeu 76,2% na alta e −15,9% na queda. Sem o agente de fatos, 72,2% e −19,2%. É um período de cada tipo, e o texto que li não traz intervalo de confiança para essa comparação.
- O próprio mercado subiu 79,6% no período de alta: o sistema ficou abaixo de só comprar e segurar. Na queda, o mercado caiu 17,1%.

## Conclusão

O problema do primeiro ensaio não era falta de biblioteca. Os nossos detectores já sabiam o sentido de cada técnica, e o dossiê não contava isso à IA. A correção foi no texto que ela recebe e na conferência do que ela responde.
