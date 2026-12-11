# Estudo de Ablacao

Este estudo compara componentes do metodo proposto para identificar o efeito de dominancia restrita, busca local/ALNS e surrogate.

## Metodos

- `baseline_nsga2`: NSGA-II original, sem busca local, sem ALNS e sem surrogate.
- `advanced_2d`: NSGA-II original reduzido para 2 objetivos, sem constraint-domination explicita.
- `constraint_only`: Dominancia restrita em 2 objetivos, sem busca local, sem ALNS e sem filtro surrogate.
- `constraint_local_search`: Dominancia restrita em 2 objetivos com busca local/ALNS, sem filtro surrogate.
- `constraint_lite_search`: Dominancia restrita com intensificacao leve: busca local/ALNS reduzidos para melhorar distancia com baixo custo adicional.
- `constraint_ppdd_search`: Dominancia restrita com intensificacao leve e operador PPDD opt-in.
- `constraint_kpd3_search`: Dominancia restrita com intensificacao leve e operador k-PD ate PPPDDD.
- `constraint_kpd4_search`: Dominancia restrita com intensificacao leve e operador k-PD ate PPPPDDDD.
- `constraint_adaptive_lite_search`: Dominancia restrita com intensificacao leve adaptativa acionada por estagnacao ou baixa diversidade.
- `constraint_medium_lite_search`: Dominancia restrita com intensificacao leve apenas em instancias de 32 requisicoes.
- `full_surrogate`: Metodo completo: dominancia restrita, busca local/ALNS e surrogate.
- `surrogate_quality`: Surrogate adaptativo priorizando qualidade: sem limite pratico no filtro final.
- `surrogate_efficiency`: Surrogate adaptativo priorizando eficiencia: limite final igual ao tamanho da populacao.
- `surrogate_selective`: Surrogate acionado seletivamente por estagnacao ou baixa viabilidade.
- `surrogate_selective_fast`: Surrogate seletivo de baixo custo: menos busca local/ALNS e filtro mais conservador.

## Resumo

### a5-40 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 713.20
- Violacao media: 0.00

### a5-40 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 720.48
- Violacao media: 0.00

### a5-40 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 709.57
- Violacao media: 0.00

### a6-48 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 840.03
- Violacao media: 0.00

### a6-48 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 841.18
- Violacao media: 0.00

### a6-48 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 841.39
- Violacao media: 0.00

### a7-56 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1078.02
- Violacao media: 0.00

### a7-56 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1079.23
- Violacao media: 0.00

### a7-56 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1073.01
- Violacao media: 0.00

### a8-64 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1083.33
- Violacao media: 0.00

### a8-64 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1105.01
- Violacao media: 0.00

### a8-64 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1095.96
- Violacao media: 0.00

### a8-96 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1799.42
- Violacao media: 0.00

### a8-96 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1783.38
- Violacao media: 0.00

### a8-96 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1758.19
- Violacao media: 0.00

### b5-50 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 974.50
- Violacao media: 0.00

### b5-50 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 959.99
- Violacao media: 0.00

### b5-50 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 971.06
- Violacao media: 0.00

### b6-48 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 913.95
- Violacao media: 0.00

### b6-48 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 924.06
- Violacao media: 0.00

### b6-48 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 919.69
- Violacao media: 0.00

### b7-56 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1085.69
- Violacao media: 0.00

### b7-56 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1086.99
- Violacao media: 0.00

### b7-56 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1086.09
- Violacao media: 0.00

### b8-64 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1133.32
- Violacao media: 0.00

### b8-64 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1132.12
- Violacao media: 0.00

### b8-64 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1126.29
- Violacao media: 0.00

## Estatistica Pareada Preliminar

