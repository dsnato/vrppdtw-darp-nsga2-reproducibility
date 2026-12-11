# Item 9 de Péricles: proposta de protocolo para curvas de orçamento (7/12/2026)

**Estado (atualizado em 7/12): recomendações da seção 6 ACEITAS pelo autor ("Sim, prossiga"); protocolo congelado em `PROTOCOLO_CONGELADO_ITEM9_20261207.json`; campanha NÃO lançada.** Texto original da proposta:

**Estado original: PROPOSTA, não congelada e não lançada.** Nada aqui foi aprovado por Péricles. As decisões marcadas "para o autor" estão em aberto. Nenhuma campanha roda sem o "pode rodar" explícito do autor.

## 1. Pergunta

O item 10 mostrou que, com 1.000 avaliações, o NSGA-II 2D com restrições ficou abaixo da amostragem repetida da própria inicialização heurística em 3 das 6 instâncias. O item 9 pergunta se essa relação muda quando o orçamento cresce.

## 2. O que já foi feito (preparação, sem valor confirmatório)

- **Executor novo:** `curvas_orcamento_item9_20261207.py`. É um módulo novo e datado; nenhum arquivo preso por hash foi editado.
  - Faz uma execução longa por (instância, método, semente), com teto B_max.
  - Grava cada ponto viável distinto junto com o índice do primeiro candidato que o produziu. Assim, qualquer prefixo B ≤ B_max pode ser reconstruído depois.
- **Equivalência por truncamento:** os primeiros B candidatos de uma execução com teto B_max são os mesmos de uma execução com teto B e a mesma semente. O argumento vem do código: o contador sobe junto com o registro do candidato, e a checagem do teto não consome aleatoriedade.
  - Isso foi conferido empiricamente com `verificar_equivalencia_item9_20261207.py`, comparando o prefixo de 1.000 de uma execução de 2.000 com as execuções antigas de 1.000.
  - Em b2-16, semente 30001: NSGA-II 80/80 pontos idênticos à v4 e amostragem 85/85 idênticos ao item 10.
  - Em a4-32, semente 30001: NSGA-II 468/468 idênticos à v4 e amostragem 304/304 idênticos ao item 10.
  - Em b2-16, semente 30001, o HV do prefixo de 1.000 bateu exatamente com o da v4 nos dois braços de referência.
  - Isso é uma verificação em 2 casos, não uma prova.
- **Piloto exploratório:** semente 49001, fora de qualquer faixa de campanha; 6 instâncias × 2 métodos; B_max = 10.000; 12 execuções, todas completas.
  - Resumo em `piloto_item9_20261207/resumo_piloto.json`, gerado por `resumir_piloto_item9_20261207.py`.
  - É uma semente só, portanto **sem teste e sem conclusão**. Serve apenas para custo e forma das curvas.

### HV primário no piloto (uma semente, exploratório)

| Instância | Método | 1.000 | 2.000 | 5.000 | 10.000 | Tempo da execução (s) |
|---|---|---|---|---|---|---|
| a2-16 | NSGA-II 2D restr. | 0,0755 | 0,0766 | 0,0771 | 0,0771 | 1.514 |
| a2-16 | heuristic_sampling | 0,0751 | 0,0752 | 0,0774 | 0,0775 | 1.503 |
| a3-24 | NSGA-II 2D restr. | 0,1860 | 0,1879 | 0,1886 | 0,1913 | 2.712 |
| a3-24 | heuristic_sampling | 0,1414 | 0,1449 | 0,1559 | 0,1940 | 2.775 |
| a4-32 | NSGA-II 2D restr. | 0,1662 | 0,1665 | 0,1668 | 0,1674 | 3.704 |
| a4-32 | heuristic_sampling | 0,1836 | 0,2098 | 0,2106 | 0,2111 | 3.743 |
| b2-16 | NSGA-II 2D restr. | 0,1219 | 0,1230 | 0,1282 | 0,1286 | 1.515 |
| b2-16 | heuristic_sampling | 0,1253 | 0,1253 | 0,1275 | 0,1276 | 1.498 |
| b3-24 | NSGA-II 2D restr. | 0,1143 | 0,1161 | 0,1219 | 0,1229 | 2.756 |
| b3-24 | heuristic_sampling | 0,1331 | 0,1600 | 0,1630 | 0,1635 | 2.787 |
| b4-32 | NSGA-II 2D restr. | 0,1505 | 0,1519 | 0,1648 | 0,1654 | 3.812 |
| b4-32 | heuristic_sampling | 0,1452 | 0,1461 | 0,1533 | 0,1569 | 3.825 |

Observações do piloto, **descritivas e de uma única semente**:

- Nenhum ponto viável ficou fora das caixas de referência até 10.000 avaliações. A regra do item 3 não precisou excluir nada no piloto.
- As curvas ainda sobem entre 5.000 e 10.000 em várias células, mas de forma pequena.
- Os dois métodos custam praticamente o mesmo tempo por avaliação; o custo é dominado pelo decoder.
- Os tempos foram medidos com 14 processos simultâneos, e são de 2 a 3 vezes maiores que os da v4 rodada com menos concorrência. Exemplo: em a4-32, 0,37 s por avaliação, contra cerca de 0,13 s na v4.

## 3. Regra de HV proposta (diferente da v4 e do item 10; precisa ser declarada)

- Usa as mesmas caixas fixas (`referencias_propostas_2x2_20261202.json`), com o braço primário de 50% e o de sensibilidade de 20%.
- Com o limite inferior [0,0,0], o HV de um prefixo B é calculado sobre os pontos viáveis distintos com índice < B que estão estritamente dentro da caixa.
- Um ponto além da referência em qualquer coordenada contribui com hipervolume zero por definição. Ele é **excluído e contado**, e a contagem é relatada por célula.
- **Motivo:** a v4 e o item 10 bloqueavam a execução inteira se houvesse um ponto fora. Com 10 a 50 vezes mais avaliações, um único ponto viável distante tornaria a execução não avaliável. Em toda execução que a regra antiga aceitava (nenhum ponto fora), a regra nova dá exatamente o mesmo HV.

## 4. Desenho proposto

- **Métodos:** `factorial_2d_constraint` (configuração da v4, com `generations` ilimitado e só o teto de avaliações limitando) e `heuristic_sampling` (item 10, inalterado; `max_attempts` = 10 × B_max).
- **Instâncias:** as mesmas 6 (a2-16, a3-24, a4-32, b2-16, b3-24 e b4-32).
- **Sementes:** 40001–40030, novas. Separadas da v4 e do item 10 (30001–30030) e do piloto (49001).
- **Pontos de corte:** 1.000, 2.000, 5.000 e 10.000; também 20.000, se B_max = 20.000.
- **Família confirmatória:**
  - em cada instância, o HV primário em B_max, NSGA-II menos amostragem;
  - Wilcoxon pareado exato bilateral pela semente, com Holm sobre 6 testes e α = 0,05;
  - rank-biserial e IC bootstrap da mediana da diferença, sendo o IC descritivo;
  - mesma estrutura do item 10.
- **Fora da família, sem teste:**
  - curvas medianas com Q1–Q3 por ponto de corte;
  - braço de sensibilidade de 20%;
  - número de pontos fora da caixa.
- **Ausência de diferença:** não significativo não é equivalência (item 13).
- **Execução:**
  - lançador com conferência de hashes antes de cada execução;
  - protocolo congelado em JSON antes dos dados;
  - criação exclusiva de diretórios;
  - análise rodada uma única vez com um script escrito antes dos dados.

## 5. Custo estimado (pelo piloto, com 14 processos em paralelo)

A soma dos tempos das 12 execuções do piloto com 10.000 avaliações foi de cerca de 32.100 s por semente, ou 8,9 h-processo.

| B_max | Métodos | Execuções | Tempo-processo | Parede com 14 em paralelo |
|---|---|---|---|---|
| 10.000 | 2 | 360 | ~268 h | **~19 h** |
| 20.000 | 2 | 360 | ~536 h | ~38 h |
| 50.000 | 2 | 360 | ~1.340 h | ~4 dias |
| 10.000 | 3 (+5D Pareto) | 540 | ~400 h | ~29 h |

As estimativas são lineares no orçamento. Com menos processos simultâneos, cada execução fica mais rápida, mas o paralelismo é menor; o total de parede deve ficar parecido. A máquina precisa ficar ligada durante toda a campanha.

## 6. Decisões para o autor

1. **B_max:** recomendo 10.000 (~19 h). 20.000 dobra o custo; 50.000 é inviável aqui.
2. **Métodos:** só os 2 do item 10 (recomendado) ou incluir 5D Pareto, que foi a maior mediana descritiva no item 10.
3. **Família:** um teste por instância apenas em B_max (recomendado), ou uma família maior com todos os cortes, mais Holm e menos poder.
4. **Regra de HV:** aceitar a regra de exclusão contada da seção 3.
5. **Sementes:** 40001–40030.

Depois das decisões, o próximo passo é escrever o lançador e o script de análise e congelar o protocolo com os hashes, sem rodar. A campanha só começa com autorização explícita.

## 7. Decisões tomadas (7/12)

O autor aceitou as cinco recomendações: B_max = 10.000; 2 métodos; família de 6 testes em B_max (HV primário, Holm m = 6); regra de exclusão contada; sementes 40001–40030. Paralelismo de 14 processos. Isto é decisão do autor, não aprovação de Péricles. Lançador: `lancar_item9_20261207.py`; análise pré-declarada: `analisar_item9_20261207.py` (bootstrap com semente 41999).
