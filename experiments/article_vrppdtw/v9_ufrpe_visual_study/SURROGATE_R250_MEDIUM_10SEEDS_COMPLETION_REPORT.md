# Complementacao `surrogate_r250 medium` na v9/UFRPE

Data: 2026-07-11

## Objetivo

Completar a configuracao `surrogate_r250` no orcamento `medium` da instancia
`v9_ufrpe`, passando de 4 para 10 sementes, sem reexecutar sementes ja
existentes.

## Protocolo

- Instancia: `instances/v9_ufrpe.txt`
- Diretorio de saida:
  `experiments/article_vrppdtw/v9_ufrpe_visual_study/`
- Script:
  `experiments/article_vrppdtw/run_v9_ufrpe_visual_study.py`
- Metodo: `surrogate_r250`
- Orcamento: `medium`
- Populacao: 40
- Geracoes: 60
- Sementes existentes antes da complementacao: `1`, `2`, `3`, `4`
- Sementes executadas nesta complementacao: `5`, `6`, `7`, `8`, `9`, `10`
- Modo de execucao: `--resume`, preservando resultados existentes.

O metodo `surrogate_r250` permaneceu sem extensao k-PD nesta bateria:
`ppdd = 0.0`, `pd_pattern_max_k = 2` e `surrogate_filter = 0.25`.

## Resultados por semente

| Seed | Viavel | Distancia (km) | Tempo total (min) | Espera (min) | Violacao | Runtime (s) | Avaliacoes | Pareto |
|---:|:---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 456.0427 | 12369 | 30 |
| 2 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 649.2182 | 13552 | 30 |
| 3 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 571.2365 | 12266 | 30 |
| 4 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 632.1203 | 13181 | 30 |
| 5 | Sim | 17.3000 | 789.65 | 645.58 | 0.0000 | 202.7425 | 5447 | 30 |
| 6 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 189.8864 | 5564 | 30 |
| 7 | Sim | 17.3000 | 789.65 | 645.58 | 0.0000 | 163.7967 | 5301 | 30 |
| 8 | Sim | 17.6000 | 811.68 | 666.78 | 0.0000 | 152.0757 | 5064 | 30 |
| 9 | Sim | 17.3000 | 789.65 | 645.58 | 0.0000 | 162.3784 | 5268 | 30 |
| 10 | Sim | 17.3000 | 811.68 | 667.62 | 0.0000 | 176.6675 | 5582 | 30 |

## Comparacao 4 sementes vs. 10 sementes

| Agregado | Execucoes | Viabilidade | Distancia media | Distancia mediana | Melhor distancia | Pior distancia | Runtime medio |
|---|---:|---:|---:|---:|---:|---:|---:|
| Antes | 4 | 100% | 17.3000 | 17.3000 | 17.3000 | 17.3000 | 577.1544 s |
| Depois | 10 | 100% | 17.3300 | 17.3000 | 17.3000 | 17.6000 | 335.6165 s |

## Interpretacao

A complementacao fortalece a leitura de robustez operacional: todas as 10
execucoes foram viaveis e mantiveram violacao zero. A mediana e a melhor
distancia permaneceram em 17.3000 km.

Entretanto, a nova semente 8 encontrou 17.6000 km, elevando a distancia media
de 17.3000 para 17.3300 km. Portanto, a bateria de 10 sementes nao fortalece a
alegacao de superioridade em distancia media do `surrogate_r250 medium`; ela
mostra que a configuracao e viavel e geralmente estavel, mas nao domina
`constraint_only medium`, que tambem manteve media 17.3000 km com runtime medio
muito menor.

## Recomendacao para artigo

Nao promover `surrogate_r250 medium` como metodo principal na v9/UFRPE. O melhor
uso cientifico e descreve-lo como uma extensao complementar assistida por
surrogate:

- mantem 100% de viabilidade;
- preserva melhor caso de 17.3000 km;
- nao melhora a media de distancia frente ao `constraint_only medium`;
- apresenta custo computacional maior.

Para o artigo IEEE, a mensagem mais defensavel continua sendo que o nucleo
`constraint_only`/dominancia por restricoes oferece melhor compromisso entre
qualidade, viabilidade e custo. O `surrogate_r250` pode ser citado como
experimento complementar que nao justificou promocao a componente principal.

## Artefatos atualizados

- `v9_ufrpe_runs.csv`
- `v9_ufrpe_summary.csv`
- `v9_ufrpe_results.json`
- `V9_UFRPE_VISUAL_STUDY_REPORT.md`
- figuras SVG em `figures/`
- logs e resultados das sementes `5`--`10` em
  `runs/v9_ufrpe/medium/surrogate_r250/`
