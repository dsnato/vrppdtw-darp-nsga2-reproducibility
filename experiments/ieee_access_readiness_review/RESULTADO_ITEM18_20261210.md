# Item 18: resultado (10/12/2026)

**Origem do pedido:** item 18 de Péricles, mais instâncias de Cordeau e janelas de tempo mais apertadas.

**Protocolo:** `PROTOCOLO_CONGELADO_ITEM18_20261209.json`, SHA `a5668dab43c1939097b9876b2edf02906b5ccb7daf0b6e626e43cb28cb79ef93`. É um congelamento com hashes locais, não um pré-registro independente. As decisões foram aceitas pelo autor, não aprovadas por Péricles.

**Análise:** rodada uma única vez em 10/12, gerando `resultado_item18/analise_20261210T151445.json` (SHA `fdfd14efb5b30f152a99aae29febacc5b91a72d32ce18f3d9fe619f89ff3b7fa`). **Não reexecutar.**

## Execução

- **Período:** a campanha começou em 10/12 às 08:28 e terminou às 12:13 (3,75 h), sem falhas nem retomadas.
- **Autorização:** do autor ("Se você considerar melhor fazer os dois, pode fazer os dois").
- **Completude:** 720/720 execuções (12 instâncias × 2 métodos × 30 sementes, 48001–48030, 1000 avaliações cada).
- **Integridade:** 3240 arquivos conferidos, nenhum vazio nem preenchido com zeros (logs vazios só de execuções completas), todos os `result.json` legíveis. Hashes em `resultado_item18/sha256_campanha_item18.txt`.

## Desenho

- Comparação do item 10: amostragem repetida da inicialização heurística (`heuristic_sampling`) contra o NSGA-II 2D com dominância por restrições do artigo (`factorial_2d_constraint`), com o mesmo orçamento.
- **Métrica:** hipervolume normalizado na caixa primária (margem de 50%) dos pontos viáveis distintos (distância, tempo total, espera); pontos fora da caixa excluídos e contados.
- **Teste:** Wilcoxon pareado exato bilateral; Holm separado em F1 (6 instâncias oficiais novas) e F2 (6 variantes sintéticas com janelas apertadas, folga de 15 min); α = 0,05.
- Diferença positiva favorece o NSGA-II.

## F1: instâncias oficiais novas

| Instância | HV mediano amostragem | HV mediano NSGA-II | Diferença mediana [IC 95% bootstrap] | r_rb | p Holm | Leitura |
|---|---|---|---|---|---|---|
| a2-20 | 0,2327 | 0,2361 | +0,0039 [+0,0020; +0,0059] | 0,57 | 0,020 | NSGA-II melhor |
| b2-20 | 0 | 0 | 0 | — | 1 | nenhum método achou solução viável |
| a3-30 | 0,0875 | 0,0919 | +0,0045 [+0,0035; +0,0058] | 1,00 | 2,2e-8 | NSGA-II melhor |
| b3-30 | 0 | 0 | 0 | — | 1 | nenhum método achou solução viável |
| a5-40 | 0,2471 | 0,2051 | −0,0408 [−0,0459; −0,0355] | −1,00 | 2,2e-8 | amostragem melhor |
| b5-40 | 0,1774 | 0,1852 | +0,0065 [−0,0032; +0,0132] | 0,31 | 0,44 | nenhuma diferença detectada |

## F2: variantes com janelas apertadas (tw15)

| Instância | HV mediano amostragem | HV mediano NSGA-II | Diferença mediana [IC 95% bootstrap] | r_rb | p Holm | Leitura |
|---|---|---|---|---|---|---|
| a2-16-tw15 | 0,0800 | 0,0805 | +0,0006 [−0,0000; +0,0008] | 0,28 | 0,37 | nenhuma diferença detectada |
| a3-24-tw15 | 0,1823 | 0,1704 | −0,0141 [−0,0241; −0,0023] | −0,56 | 0,025 | amostragem melhor |
| a4-32-tw15 | 0,2240 | 0,2169 | −0,0071 [−0,0153; −0,0002] | −0,51 | 0,044 | amostragem melhor |
| b2-16-tw15 | 0,1205 | 0,1210 | +0,0002 [−0,0006; +0,0011] | 0,15 | 0,49 | nenhuma diferença detectada |
| b3-24-tw15 | 0,1658 | 0,1622 | −0,0040 [−0,0052; −0,0020] | −0,88 | 1,4e-5 | amostragem melhor |
| b4-32-tw15 | 0,1583 | 0,1632 | +0,0056 [+0,0040; +0,0077] | 0,95 | 7,8e-7 | NSGA-II melhor |

## Descritivos

- **Pontos fora da caixa:** nenhum, em nenhuma instância, nas duas caixas.
- **Caixa de sensibilidade (20%):** mesma direção da primária em todas as instâncias (medianas no JSON).
- **b2-20 e b3-30:** nenhuma das 120 execuções achou solução viável. Por isso a caixa de reserva não pôde ser construída (não há pontos), o HV é 0 nos dois métodos e as 30 diferenças são nulas (p = 1 pela regra declarada). No piloto, o modelo exato achou o ótimo auditado de b2-20 (332,64) em 1 s: é uma limitação do decodificador nessas instâncias, não inviabilidade.
- **Melhor distância (mediana):** menor no NSGA-II em todas as 10 instâncias com soluções, por exemplo a2-20 369,5 contra 380,3 e a5-40 681,4 contra 703,4. Não foi testada.
- **Candidatos viáveis:** o NSGA-II avalia mais candidatos viáveis nas variantes apertadas (por exemplo b4-32-tw15, mediana 951,5 contra 778); em a3-30 a amostragem tem só 205,5 contra 593,5.
- **Tempo de parede:** praticamente igual entre os métodos (diferença de até ~4%), de ~33 s (16 pedidos) a ~228 s (40 pedidos).

## Leitura

1. **Nas instâncias oficiais novas o resultado é misto.** O NSGA-II foi melhor em a2-20 e a3-30, a amostragem em a5-40, sem diferença detectada em b5-40. Em b2-20 e b3-30 nada pôde ser comparado, porque o decodificador não produziu nenhuma solução viável em 1000 avaliações.
2. **Com janelas apertadas, o padrão do item 10 se repete instância por instância.** Amostragem melhor nas variantes de a3-24, a4-32 e b3-24; NSGA-II melhor na de b4-32; sem diferença detectada nas de a2-16 e b2-16. Apertar as janelas não mudou a conclusão do item 10 com este orçamento.
3. **A conclusão do artigo se mantém:** com 1000 avaliações, a vantagem da busca evolutiva sobre a amostragem da inicialização heurística não é geral; parte da qualidade vem da inicialização e do decodificador.
4. **Limitações:**
   - as variantes F2 são sintéticas, derivadas de Cordeau por uma regra declarada, não benchmarks;
   - a regra mais estrita (folga 0) gerou duas instâncias comprovadamente inviáveis e foi descartada antes dos dados;
   - as caixas vieram de um piloto exploratório de 2 sementes;
   - não significância não é equivalência; o pareamento por semente é nominal;
   - um único orçamento (1000 avaliações).

## Arquivos

- **Dados:** `campanha_item18_20261209/` (não versionado).
- **Log:** `campanha_item18_stdout.log`.
- **Análise:** `resultado_item18/analise_20261210T151445.json`.
- **Hashes da campanha:** `resultado_item18/sha256_campanha_item18.txt`.
