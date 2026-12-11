# Item 15 de Péricles: proposta de protocolo para a frente exata por ε-restrição (9/12/2026)

**Estado: ACEITA pelo autor em 9/12/2026 ("Sim, aceito. Prossiga.", as 5 recomendações sem ajuste); a congelar em `PROTOCOLO_CONGELADO_ITEM15_20261209.json`; campanha não lançada.** A decisão de fazer o item em v9, a2-16 e b2-16, de forma descritiva e com IGD+, é do autor (`PROPOSTA_ITENS15A18_20261208.md` §7). Nada aqui foi aprovado por Péricles.

## 1. O que foi implementado

### `fronteira_epsilon_item15_20261209.py` (módulo novo e datado)

- **Modelo:** o MIP de distância do protótipo da v9 (arcos por veículo, horários, carga, MTZ, janelas, tempo máximo a bordo, duração e capacidade), reescrito no módulo novo. O protótipo não foi editado.
- **Inconveniência linearizada:** igual à métrica do artigo (`src/passenger_service_metrics.py`).
  - Para cada pedido: excesso de viagem `max(0, S_d − S_p − s_p − T_pd)` mais o desvio `|S_pref − meio da janela mais estreita|`.
  - Na janela mais estreita, um empate escolhe a coleta. Se a janela mais estreita cobre o horizonte, não há termo de desvio.
  - Os horários de início de serviço S_i são independentes do veículo e ligados aos do veículo que atende o nó.
- **ε-restrição lexicográfica:** cada ponto resolve duas etapas.
  1. Minimiza a distância D com I ≤ ε.
  2. Minimiza I com D ≤ D1 (D1 é a distância da etapa 1).
  - Isso evita pontos fracamente dominados.
- **Solver:** HiGHS 1.16 com 1 thread, `mip_rel_gap = 0` e `mip_abs_gap = 1e-6`. O padrão de 1e-4 aceitaria 0,01% de subotimalidade.
  - O modelo inclui a regra de simetria de veículos idênticos, o corte de arcos por janela e o limite inferior do tempo a bordo por caminhos mínimos, como no ótimo de 13,86 km da v9.
- **Auditoria de cada ponto:**
  - as rotas passam pelo validador independente (`src/independent_route_validator.py`);
  - a inconveniência é recalculada pela métrica do artigo a partir dos horários.
  - Estado, limite e gap são os que o solver relata. "Ótimo" vale para este modelo e as tolerâncias, não é prova independente.
- **Soluções iniciais:** rotas viáveis geradas pelo pipeline atual (executor do item 16, decoder `route_schedule_optimizer`, 1000 avaliações), reprogramadas pelo modelo com rotas fixas. Servem só para acelerar o solver; nunca entram como pontos da frente.

### Achados durante a preparação

1. **Arquivos antigos com rotas inviáveis.** As rotas marcadas como viáveis em `article_vrppdtw/ablation_results/a2-16/*` (bateria antiga) são inviáveis: há chegadas depois do fim da janela, por exemplo no nó 22 (85 contra 64). O protótipo original, sem nenhuma alteração, também as declara inviáveis. Por isso elas não foram usadas. A bateria antiga não entra no artigo atual, mas o achado fica registrado.
2. **Teste cruzado entre o modelo e o decoder atual.** Todas as rotas viáveis distintas do decoder foram testadas no modelo com rotas fixas: 630 em a2-16, 310 em b2-16 e 838 na v9.
   - Todas são viáveis no modelo e a distância bate em todas.
   - Em nenhuma a inconveniência mínima do modelo ficou acima da inconveniência do decoder.
3. **O decoder agenda de forma heurística.** Para as mesmas rotas, os horários ótimos reduzem a inconveniência em até 97 (a2-16), 100 (b2-16) e 120 (v9).
   - Na v9, a rota de 17,31 km do NSGA-II tem inconveniência 117,88 com os horários do decoder e 0 com os horários ótimos.
   - **Consequência:** comparar a frente exata direto com a frente do NSGA-II mediria principalmente o agendamento, não as rotas. Daí a recomendação 3.

### Piloto (`piloto_item15_20261209/`; exploratório, sem valor inferencial)

| Instância | Distância mínima (I nesse ponto) | Inconveniência mínima (D nesse ponto) | Tempo por etapa |
|---|---|---|---|
| a2-16 | 294,25 (122,19) | 22,25 (366,09) | 2 a 13 s |
| b2-16 | 309,41 (156,55) | 40,80 (326,78) | 6 a 17 s |
| v9 | 13,86 km (131,27) | 0 (17,31 km) | 0,3 a 73 s |

- Todos os estados são "Optimal" com gap 0, e todas as rotas passaram no validador independente.
- As distâncias mínimas de a2-16 e b2-16 coincidem com os valores de referência publicados (294,25 e 309,41). A da v9 reproduz os 13,86 km anteriores.
- Um ponto intermediário em a2-16 (ε = 60) deu D = 311,65 e I = 59,31 em 24 s.
- Montar as soluções iniciais levou de 150 a 230 s por instância, com 1 semente e 2 métodos.

## 2. Recomendações (aguardam o aceite do autor)

1. **Frente completa por enumeração, não grade.**
   - Começa no ponto de distância mínima. Cada novo ponto usa ε = I do ponto anterior − δ, com δ = 0,01. Para quando o modelo fica inviável ou quando se atinge a inconveniência mínima.
   - Limite de 600 s por etapa. Um ponto que não chegar a "Optimal" com gap 0 nas duas etapas é registrado à parte e não entra na frente usada como referência.
   - **Ressalva:** pontos com I a menos de δ abaixo do anterior podem ser pulados. δ é a resolução declarada.
2. **Lado do NSGA-II: novas execuções do método 2D do artigo.**
   - As execuções do item 16 não guardam a inconveniência nem as rotas, por isso não servem.
   - Desenho: `factorial_2d_constraint`, 1000 avaliações, sementes 42001–42030, nas 3 instâncias, ou seja, 90 execuções. Cada execução registra todo candidato viável avaliado (D, I do decoder e rotas).
   - Em a2-16 e b2-16, as sementes são as do item 16. O método é determinístico pela semente, então as trajetórias repetem as do item 16 (conferível pelo hash da curva).
3. **Duas leituras do NSGA-II, ambas descritivas:**
   - **(a) como avaliado:** o conjunto não dominado de cada execução em (D, I do decoder);
   - **(b) rotas reprogramadas:** cada conjunto de rotas viável e distinto da execução é reprogramado pelo modelo com rotas fixas, e toma-se o conjunto não dominado em (D, I ótimo dados as rotas). Isso separa a qualidade das rotas da qualidade do agendamento.
4. **Métricas, todas descritivas e sem teste estatístico.** Há um só método contra uma referência fixa.
   - IGD+ normalizado pelas amplitudes da frente exata (ideal e nadir da própria frente).
   - Fração dos pontos exatos atingidos, com tolerância de 1e-6 em D e I.
   - Diferença da melhor distância para a distância mínima exata.
   - Mediana e quartis sobre as 30 sementes, nas leituras (a) e (b).
   - Mais uma figura por instância: a frente exata contra a união das frentes do NSGA-II.
5. **Ressalvas declaradas antes dos dados:**
   - **Espaço de busca:** o decoder só gera blocos de coleta e entrega adjacentes, e parte da frente exata pode não ser representável por ele. Isso já foi verificado para o ótimo de 13,86 km da v9.
   - **v9:** a proveniência histórica da matriz não está estabelecida.
   - **Natureza do resultado:** IGD+ contra a frente exata mede a distância a uma referência deste modelo. Não é um ranking de algoritmos.

## 3. Custo estimado

- **Frente:** o número de pontos é desconhecido até rodar. Com 25 a 90 s por ponto e algo entre 30 e 150 pontos por instância, estimo de 1 a 4 h no total, em um núcleo por instância (3 em paralelo).
- **NSGA-II:**
  - 90 execuções de cerca de 70 s cada (no item 16, a2-16 e b2-16 levaram cerca de 70 s; a v9 ainda não foi medida nesse executor);
  - mais a reprogramação, de cerca de 0,3 s por conjunto de rotas e 300 a 800 conjuntos por execução;
  - no total, cerca de 1 h com 6 execuções em paralelo.
- **O que ainda falta implementar, depois do aceite:**
  - o executor da enumeração;
  - o executor das 90 execuções, com registro das rotas;
  - a análise (IGD+, leituras a e b);
  - o congelamento com hashes.
  - Nada roda antes do "pode rodar".
