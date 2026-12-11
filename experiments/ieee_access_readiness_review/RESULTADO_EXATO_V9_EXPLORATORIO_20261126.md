# Resultado exploratório do modelo exato de distância para v9

## Resultado informado pelo solver

Na execução `v9_exact_ridebound_symmetry_warm_60s_20261126`, HiGHS 1.16.0 encerrou em 35,746 s de parede no solver (35,516 s de CPU) com estado `Optimal`, distância candidata 13,8600 km, limite inferior reportado 13,8600 km e gap reportado 0%. O modelo tinha regra de simetria de veículos idênticos e desigualdades de tempo mínimo a bordo obtidas por caminhos mínimos na matriz temporal, ignorando serviços não negativos. A poda de arcos não foi usada. O solver foi configurado com gap relativo de 0,0001, gap absoluto 1e-6 e tolerância MIP de 1e-6. Portanto a conclusão é **ótimo reportado para este modelo e tolerâncias**, não uma prova independente da fidelidade total ao problema científico.

A candidata foi auditada pelo validador independente: todos os 16 pedidos atendidos, nenhuma duplicação, coleta antes da entrega, capacidade, frota, janelas, tempo a bordo e duração dentro da tolerância empregada. Distância recalculada: 13,8600 km. As mesmas rotas foram novamente aceitas pelo modelo original com arcos fixados, sem o reforço nem a regra de simetria, e auditadas pelo validador. Isso verifica a candidata sob as implementações disponíveis; não valida independentemente o limite inferior, nem prova que as duas formulações possuam rigorosamente o mesmo espaço de soluções para toda entrada possível.

## Comparação e cuidados

A solução inicial kPD3 da seed 7 tinha 16,0409 km sob a matriz atual; a nova candidata é 2,1809 km menor, cerca de 13,60% em relação àquela solução específica. **Não** comparar diretamente com o campo histórico arredondado `16,0` nem tratar uma única execução como avaliação estatística dos métodos. A matriz atual possui hash registrado, mas sua identidade integral com a matriz histórica ainda não foi comprovada por hash.

O objetivo exato minimiza apenas distância. Os horários retornados nesta execução somam 960 min de duração entre os dois veículos, com 680,1667 min de espera; isso é a **soma das durações das rotas**, não a duração de uma viagem individual. O modelo não minimizou tempo, espera ou inconveniência, de modo que os horários encontrados não devem ser interpretados como melhores em qualidade de serviço ou como impossibilidade de uma programação melhor para as mesmas rotas. É preciso analisar esses objetivos separadamente.

Uma análise posterior reprogramou as mesmas rotas com o otimizador heurístico de horários do projeto: a distância permaneceu 13,8600 km, a soma das durações foi 658,7167 min, espera 524,2001 min e inconveniência 206,9833 min; todas as restrições foram verificadas independentemente. No registro histórico kPD3 seed 7 recalculado, os valores correspondentes foram 16,0409 km, 789,6500 min, 649,1001 min e inconveniência 142,7333 min. Logo, neste par específico, o reprogramador reduziu distância/duração/espera, mas a inconveniência permaneceu maior. Os horários dos dois casos têm origens diferentes; é análise descritiva de uma seed, não conclusão estatística, e a reprogramação não é prova de ótimo temporal. Detalhes e definições em `v9_exact_schedule_audit_20261126/RELATORIO.md`.

## Verificações futuras

1. Revisão independente da equivalência entre a formulação MIP, o reforço temporal e as regras efetivamente consideradas no artigo, em especial os Big-M, simetria e política de depósitos/horários.
2. Confirmar proveniência da matriz, instância e referências históricas; repetir a resolução e/ou verificar com outro solver se possível, registrando modelos, logs, tolerâncias e limites.
3. Analisar a programação temporal e a inconveniência das mesmas rotas, sem alterar o valor da distância e sem misturar objetivos. Comparar com os resultados heurísticos por orçamento explícito.
4. Discutir a evidência com o professor antes de alterar o manuscrito. Uma eventual alegação de ótimo científico requer modelo auditado e compatível; `Optimal` aplica-se ao modelo exportado e às tolerâncias do solver.

Artefatos brutos: `v9_exact_ridebound_symmetry_warm_60s_20261126/` (`model.mps`, `instance_snapshot.json`, `warm_start.json`, `manifest.json`, `result.json`, `solver.log`).

## Verificação posterior com outro solver

CBC 2.10.3 confirmou 13,8600 km para o MPS com as rotas fixadas. No MPS completo, porém, a execução foi interrompida pelo limite externo após 90 segundos sem relatório final; não há confirmação independente do limite global. Detalhes e logs em `v9_cbc_audit_20261126/RELATORIO.md`. Ambos os solvers usaram modelos derivados da mesma formulação, portanto não constituem revisão matemática independente.

Duas tentativas posteriores de iniciar o CBC com a solução de 13,86 km também terminaram por limite externo sem relatório final. A primeira usou um caminho absoluto que o CBC interpretou incorretamente; na segunda, corrigida para caminho relativo, um teste separado confirmou a leitura de 2.378 variáveis, mas o log da execução completa ficou vazio. Não se pode afirmar que o ponto inicial foi aceito durante a busca nem que o CBC confirmou o limite. Detalhes em `v9_cbc_warm_relative_audit_20261126/RELATORIO.md`.

Uma verificação posterior com **SCIP 10.0.2**, usando o mesmo MPS e uma solução inicial de 13,86 km, terminou com status ótimo, primal e dual 13,86 km e gap reportado zero. A solução foi validada independentemente. Isso confirma que dois solvers reportaram o mesmo resultado para o MPS, mas não constitui uma formulação independente nem resolve as pendências sobre fidelidade do modelo e proveniência histórica. Detalhes e limitações em `v9_scip_warm_audit_20261126/RELATORIO.md`.

Auditoria posterior de representabilidade: na v9, o caminho do decoder `route_schedule_optimizer` usado pelo candidato congelado insere blocos de coleta e entrega adjacentes. As rotas exatas contêm coletas simultâneas e, portanto, não podem ser produzidas por esse decoder sozinho; duas codificações diretas produziram 20,1698 e 18,6646 km. A limitação decorre do código de construção dos blocos, não da exaustão de todos os cromossomos. Operadores externos PPDD/kPD que rearranjam rotas exigem análise separada; não generalizar a limitação para eles. A comparação entre MIP e candidato deve explicitar que os espaços de busca podem ser diferentes. Detalhes em `v9_decoder_representation_audit_20261126/RELATORIO.md`.

Auditoria subsequente de PPDD/kPD (`v9_kpd_operator_audit_20261126/RELATORIO.md`): uma chamada modifica um bloco em apenas uma das rotas da solução-base. Como a solução exata tem pares não adjacentes em ambas as rotas, ela não é reproduzida em uma única chamada a partir de rotas totalmente adjacentes. Isso não prova impossibilidade para toda a execução sem auditoria adicional de evolução e arquivo. Os 120 logs da bateria v9 de 30 sementes registram `legacy` e `distance_violation`, não o decoder e objetivos do candidato congelado; a atribuição dessa bateria ao candidato distância/inconveniência exige correção ou reexecução antes do manuscrito.
