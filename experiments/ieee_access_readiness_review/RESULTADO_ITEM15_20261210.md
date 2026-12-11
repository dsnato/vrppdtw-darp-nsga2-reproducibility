# Item 15: resultado (10/12/2026)

**Origem do pedido:** item 15 de Péricles, comparar com a frente exata por ε-restrição e usar IGD+.

**Protocolo:** `PROTOCOLO_CONGELADO_ITEM15_20261209.json`, SHA `6e8343fb7bf7a555f7ccb5b8402f84ff9193e19277f9ffb404fb5fead5ac3c42`. É um congelamento com hashes locais, não um pré-registro independente. As recomendações foram aceitas pelo autor, não aprovadas por Péricles.

**Análise:** rodada uma única vez em 10/12, gerando `resultado_item15/analise_20261210T101152.json` (SHA `4cd546a1c9465cec39bd2685aaea61b47c547c35e18cda1858c3505fcb3b700c`). **Não reexecutar.**

A análise é **descritiva**, sem teste estatístico: é um método comparado com uma referência fixa.

## Execução

- **Período:** a campanha começou em 9/12 às 19:02 e terminou às 21:31.
- **Falha e retomada:** um processo filho falhou ao iniciar, com erro do Windows 0xC0000142 e nenhuma saída gravada, e os lançamentos foram suspensos. Com autorização do autor, um vigia moveu o log vazio para `_logs/_falha_inicio_20261209/` (sem apagar nada) e relançou o mesmo lançador congelado às 20:57.
- **Completude:** 3/3 frentes e 90/90 execuções.
- **Integridade:** 369 arquivos conferidos, nenhum vazio ou preenchido com zeros.

## Frentes exatas

As frentes foram obtidas por ε-restrição lexicográfica: δ = 0,01, até 600 s por etapa, HiGHS. Um ponto conta como certificado quando as duas etapas terminam com status ótimo e as rotas passam no validador independente.

| Instância | Pontos certificados | Distância mínima | Inconveniência mínima (distância) | Tempo |
|---|---|---|---|---|
| v9_ufrpe | 13/13 | 13,86 km (I = 131,27) | 0 (17,31 km) | 1,9 h |
| a2-16 | 18/18 | 294,25 (= BKS) | 22,25 (366,09) | 38 min |
| b2-16 | 15/15 | 309,41 (= BKS) | 40,80 (326,78) | 39 min |

O ponto de inconveniência mínima foi conferido de forma independente nas três instâncias, e os dois cálculos concordam.

## NSGA-II 2D do artigo contra a frente exata

São 30 sementes, 1000 avaliações cada. Os valores são medianas com [Q1, Q3]. O IGD+ é normalizado pelo ideal e pelo nadir da frente exata; quanto menor, melhor, e 0 significa que o método alcança a frente.

| Instância | Leitura | IGD+ | Cobertura da frente exata | IGD+ da união das 30 | Cobertura da união |
|---|---|---|---|---|---|
| v9_ufrpe | (a) decodificador | 0,866 [0,866; 0,891] | 0 | 0,863 | 0 |
| v9_ufrpe | (b) reprogramada | 0,656 [0,653; 0,659] | 0 (máx. 0,077) | 0,653 | 0,077 (1 de 13) |
| a2-16 | (a) decodificador | 0,595 [0,594; 0,597] | 0 | 0,589 | 0 |
| a2-16 | (b) reprogramada | 0,098 [0,088; 0,106] | 0,083 (máx. 0,167) | 0,070 | 0,556 (10 de 18) |
| b2-16 | (a) decodificador | 0,844 [0,810; 0,943] | 0 | 0,772 | 0 |
| b2-16 | (b) reprogramada | 0,627 [0,539; 0,738] | 0 | 0,471 | 0 |

As duas leituras são:

- **(a) Decodificador:** os pontos como o NSGA-II os avalia, com horários do escalonador heurístico.
- **(b) Reprogramada:** as mesmas rotas, com horários ótimos calculados pelo modelo de rotas fixas.

Distância do melhor ponto até a distância mínima exata, em mediana:

| Instância | Diferença |
|---|---|
| v9 | +24,9% (17,31 contra 13,86 km) |
| a2-16 | +7,4% |
| b2-16 | +6,0% |

**Conferências:**

- Nenhum problema na reprogramação.
- As 60 execuções de a2-16 e b2-16 têm curvas idênticas às do item 16 (SHA igual).

## Leitura

1. **Pela métrica do artigo, o NSGA-II fica longe da frente exata.** Na leitura (a), o IGD+ vai de 0,6 a 0,87 e nenhum ponto exato é alcançado em nenhuma execução.
2. **Boa parte da distância vem dos horários, não das rotas.** Com as mesmas rotas em horários ótimos, o IGD+ cai muito em a2-16 (de 0,595 para 0,098). Ali, as 30 execuções juntas alcançam 10 dos 18 pontos exatos. Em b2-16 e na v9 a queda é menor. Isso confirma o achado do piloto: o escalonador heurístico do decodificador infla a inconveniência.
3. **Na v9, o NSGA-II não alcança a região de distância curta.** A melhor distância é 17,31 km nas 30 sementes, contra 13,86 km da frente exata. Depois da reprogramação, a única rota "boa" vira o ponto exato de inconveniência zero (17,31 km, I = 0), e por isso a cobertura é 1 de 13.
4. **Isto é uma distância até a referência deste modelo, não uma classificação de métodos.**
   - "Exato" significa ótimo para este MIP, com estas tolerâncias.
   - O decodificador constrói blocos coleta–entrega adjacentes e pode não alcançar parte da frente.
   - A procedência da matriz da v9 não está estabelecida.

## Arquivos

- **Dados:** `campanha_item15_20261209/`.
- **Logs:** `campanha_item15_stdout.log` (até a suspensão) e `campanha_item15_retomada_20261209.log`.
- **Análise:** `resultado_item15/analise_20261210T101152.json`.
