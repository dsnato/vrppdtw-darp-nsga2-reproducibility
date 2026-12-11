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

### a5-50 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 916.22
- Violacao media: 0.00

### a5-50 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 902.66
- Violacao media: 0.00

### a5-50 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 900.20
- Violacao media: 0.00

### b5-40 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 783.46
- Violacao media: 0.00

### b5-40 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 785.38
- Violacao media: 0.00

### b5-40 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 780.85
- Violacao media: 0.00

### b8-96 - constraint_kpd3_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1706.99
- Violacao media: 0.00

### b8-96 - constraint_only

- Taxa de viabilidade: 100.00%
- Distancia media: 1719.39
- Violacao media: 0.00

### b8-96 - constraint_ppdd_search

- Taxa de viabilidade: 100.00%
- Distancia media: 1709.90
- Violacao media: 0.00

## Estatistica Pareada Preliminar

