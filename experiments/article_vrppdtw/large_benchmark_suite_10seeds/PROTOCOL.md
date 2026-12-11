# Protocolo da bateria grande Cordeau

Data de inicio: 2026-07-11

## Objetivo

Executar uma bateria homogenea em instancias Cordeau/DARP maiores para ampliar
a comparacao com benchmarking e avaliar robustez/scalabilidade do algoritmo.

## Instancias solicitadas

- `a5-40`
- `b5-50`
- `a6-48`
- `b6-48`
- `a7-56`
- `b7-56`
- `a8-64`
- `b8-64`
- `a8-96`

Observacao: `b8-96` existe no diretorio oficial local, mas nao foi incluida
nesta primeira bateria porque nao apareceu explicitamente na lista final do
usuario. Ela pode ser rodada depois como complemento simetrico.

## Metodos

- `constraint_only`: nucleo sem busca local/ALNS/surrogate;
- `constraint_ppdd_search`: extensao k-PD com padrao PPDD;
- `constraint_kpd3_search`: extensao k-PD ate PPPDDD.

## Orcamento operacional

- sementes: `1`--`10`;
- populacao: `10`;
- geracoes: `10`;
- tentativas PPDD/k-PD: `8`;
- tentativas de busca local: `3`;
- tamanho maximo do arquivo externo: `100`;
- runner: `experiments/article_vrppdtw/run_ablation_study.py`;
- modo de retomada: `--resume`.

## Natureza da evidencia

Esta bateria e complementar. Por envolver instancias maiores e possivelmente
tempos elevados, sua classificacao final sera decidida depois da consolidacao:

- confirmatoria complementar, se todas as execucoes planejadas terminarem;
- exploratoria, se houver interrupcao, reducao de escopo ou custo impeditivo.

## Regra de interpretacao

Os resultados devem ser comparados com BKS apenas quando houver fonte
verificada. Comparacoes de tempo com metodos exatos/heuristicos da literatura
devem ser apresentadas como comparacao contextual, pois hardware, linguagem,
formulacao e criterios de parada podem diferir.
