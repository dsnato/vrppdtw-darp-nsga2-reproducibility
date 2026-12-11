# Protocolo de congelamento do candidato experimental

## Estado da pesquisa

O projeto ainda nao sustenta uma alegacao de estado da arte. O objetivo desta
etapa e congelar uma referencia reproduzivel, separar calibracao de validacao e
evitar ajustes orientados pelas instancias reservadas.

## Nucleo congelado

- Representacao por permutacao de requisicoes com separadores de rotas.
- Decoder `route_schedule_optimizer`.
- Dominancia por restricoes: viavel supera inviavel; entre inviaveis, prevalece
  a menor violacao agregada; entre viaveis, aplica-se a dominancia objetiva.
- Dois objetivos de selecao: distancia total e inconveniencia do passageiro.
- Busca evolutiva sem ALNS no candidato principal. O ALNS permanece como
  extensao experimental porque ainda nao demonstrou ganho Pareto robusto.
- Registro separado das restricoes e metricas operacionais, sem transforma-las
  silenciosamente em objetivos adicionais.

## Componentes que nao integram o candidato principal

| Componente | Estado | Motivo |
|---|---|---|
| Portfolio seletivo de decoders | Ablacao desabilitada | Ganhos na familia `a`, mas regressao e ausencia de selecao na familia `b` |
| `feasible_regret_2` | Ablacao desabilitada | Mesmo resultado com 57% mais tempo no ajuste barato; ate 3,2 vezes mais tempo no ajuste amplo |
| Vizinhanca Voronoi/Delaunay | Prototipo isolado | Nenhum movimento aceito em dez comparacoes independentes |
| Gate memetico `adaptive_balanced` | Em revisao | Nao generalizou de forma consistente nas instancias reservadas |
| Decoder orientado a ocupacao maxima | Rejeitado como substituto | Reduziu espera e elevou ocupacao, mas piorou distancia, QoS e viabilidade |
| ALNS forte e ALNS enxuto | Ablacao desabilitada | Melhorias pontuais de QoS ou distancia, sem ganho conjunto consistente nas familias e tamanhos validados |
| Crowding com pressao adaptativa | Ablacao desabilitada | Pesos variaram, mas duas de tres sementes representativas ficaram identicas; a unica mudanca foi trade-off |
| Selecao ambiental por hipervolume | Ablacao desabilitada | Venceu 9/9 na familia `a`, mas perdeu 2/3 em `b4-32`; proxima variante deve preservar extremos |
| Hipervolume preservando extremos | Ablacao desabilitada | Preservou extremos, mas ainda venceu HV em apenas 1/3 sementes de `b4-32` |
| Seletor crowding/HV com credito online | Ablacao desabilitada | Reduziu a regressao para 1 vitoria, 1 empate e 1 derrota em `b4-32`, sem superioridade consistente |
| Reinsercao incremental route-native | Ablacao desabilitada | Promissora em instancias pequenas, mas perdeu por 11 a 6 em dominancia na escala media, reduziu viabilidade e quase nunca preservou as fronteiras de rota apos projecao |

## Separacao experimental

1. **Calibracao:** `a2-20`, `a3-24`, `b2-20` e `b3-24`.
2. **Validacao interna:** instancias Cordeau nao usadas para escolher parametros,
   incluindo tamanhos pequenos e medios das familias `a` e `b`.
3. **Escala:** `a8-96`, usada para observar custo e convergencia, sem recalibrar
   o metodo a partir do resultado isolado.
4. **Aplicacao:** `v9_ufrpe`, analisada em suas unidades operacionais proprias e
   sem comparacao numerica direta com as distancias abstratas de Cordeau.

As mesmas sementes, o mesmo orcamento de avaliacoes e a mesma configuracao
devem ser usados em cada comparacao pareada. Qualquer alteracao posterior cria
uma nova versao do candidato e exige nova validacao.

## Protocolo recomendado para a bateria final

- Executar primeiro uma sonda de custo com 3 sementes.
- Se o tempo for aceitavel, executar 10 sementes pareadas por instancia; usar
  30 sementes para as comparacoes centrais destinadas a inferencia estatistica.
- Comparar pelo menos: NSGA-II base de cinco objetivos e o candidato 2D com
  dominancia por restricoes. ALNS entra apenas como ablacao experimental.
- Medir taxa de execucoes com frente viavel, distancia, inconveniencia, HV,
  numero de avaliacoes e tempo de execucao.
- Reportar mediana e intervalo interquartil. Aplicar Wilcoxon pareado por
  instancia e correcao de Holm quando houver multiplas comparacoes.
- Informar tamanho de efeito; nao interpretar apenas o valor-p.
- Comparar distancia com BKS somente para solucoes viaveis de Cordeau.

### Orcamento congelado para a bateria confirmatoria atual

A escada de custo comparou 50 e 100 avaliacoes completas. O protocolo de 100
avaliacoes foi então executado em seis instancias, dois metodos e tres sementes
(36 execucoes). Todas as execucoes foram viaveis e consumiram exatamente o mesmo
orcamento.

- Populacao: 10 individuos.
- Teto: 100 avaliacoes completas por execucao.
- Metodos: baseline de cinco objetivos e candidato congelado 2D
  distancia--inconveniencia.
- Instancias: `a2-16`, `a3-24`, `a4-32`, `b2-16`, `b3-24` e `b4-32`.
- Sementes da sonda: 15101--15103.
- Expansao: primeiro 10 sementes; 30 sementes para a bateria confirmatoria.

Na sonda, o candidato venceu 12/18 comparacoes pareadas de distancia e 14/18 de
QoS. A projecao sequencial e de aproximadamente 1,27 hora para dez sementes e
3,80 horas para trinta sementes nesta maquina. Tres sementes nao sustentam
inferencia; elas apenas justificam custo, viabilidade e o congelamento do
orcamento.

### Bateria confirmatoria concluida

O protocolo congelado foi executado com 30 sementes, totalizando 360 execucoes.
Todas produziram frente viavel e consumiram exatamente 100 avaliacoes. Apos
Wilcoxon pareado exato e correcao de Holm conjunta nas 24 comparacoes:

- distancia favoreceu significativamente o candidato nas seis instancias;
- inconveniencia favoreceu significativamente o candidato nas seis instancias;
- hipervolume favoreceu significativamente o candidato nas seis instancias;
- runtime nao apresentou diferenca significativa em nenhuma instancia.

Foram significativas 18/24 comparacoes. Os efeitos rank-biseriais das metricas
de qualidade foram positivos e variaram de +0,624 a +1,000. A conclusao
sustentada e superioridade do candidato sobre o baseline interno sob este
protocolo, nao superioridade sobre o estado da arte externo.

## Resultado da sonda de custo

A sonda inicial usou `a2-16` e `b2-16`, tres sementes, populacao 6 e quatro
geracoes. O orcamento foi deliberadamente pequeno e nao permite inferencia
estatistica.

| Instancia | Metodo | Viaveis | Distancia mediana | QoS mediana | Avaliacoes medianas | Tempo mediano (s) |
|---|---|---:|---:|---:|---:|---:|
| a2-16 | baseline 5 objetivos | 3/3 | 323.5915 | 123.9895 | 50 | 8.84 |
| a2-16 | restricoes 2 objetivos | 3/3 | 323.0902 | 117.0231 | 29 | 4.52 |
| a2-16 | ALNS forte 2 objetivos | 3/3 | 322.2899 | 117.0231 | 50 | 8.65 |
| b2-16 | baseline 5 objetivos | 3/3 | 335.9273 | 144.9733 | 51 | 9.42 |
| b2-16 | restricoes 2 objetivos | 3/3 | 341.1483 | 139.9310 | 31 | 5.20 |
| b2-16 | ALNS forte 2 objetivos | 3/3 | 341.1483 | 127.0703 | 50 | 10.08 |

O ALNS apresentou ganho de distancia em `a2-16` e ganho de QoS em `b2-16`, mas
nao dominou os controles nas duas metricas. A formulacao 2D sem ALNS foi a mais
barata. Como o numero real de avaliacoes variou entre os metodos, o proximo
executor deve impor limite comum de avaliacoes; comparar apenas o mesmo numero
de geracoes nao e suficiente.

O executor passou a aceitar um teto estrito de novas avaliacoes. Uma execucao de
controle em `a2-16`, com limite 30, encerrou os tres metodos exatamente em 30
avaliacoes e preservou frentes viaveis. Nesse controle, a variante 2D simples
igualou a melhor distancia do ALNS e obteve QoS menor. O resultado nao e uma
comparacao estatistica, mas confirma que a bateria final deve usar o teto comum
e que o ALNS precisa justificar explicitamente as avaliacoes que consome.

### Triagem pareada com 50 avaliacoes

Foram executadas tres sementes independentes por instancia, com populacao 6 e
teto comum de 50 novas avaliacoes.

| Instancia | Metodo | Viaveis | Distancia mediana | QoS mediana | Tempo mediano (s) |
|---|---|---:|---:|---:|---:|
| a2-16 | baseline 5 objetivos | 3/3 | 323.5915 | 125.2173 | 3.71 |
| a2-16 | restricoes 2 objetivos | 3/3 | 319.3796 | 97.3862 | 4.42 |
| a2-16 | ALNS forte 2 objetivos | 3/3 | 322.2899 | 102.5365 | 3.10 |
| b2-16 | baseline 5 objetivos | 3/3 | 337.3653 | 151.7658 | 4.63 |
| b2-16 | restricoes 2 objetivos | 3/3 | 337.1178 | 137.8970 | 3.98 |
| b2-16 | ALNS forte 2 objetivos | 3/3 | 347.4122 | 134.6069 | 3.92 |

A variante 2D sem ALNS superou o candidato memetico nas duas medianas em
`a2-16`. Em `b2-16`, o ALNS melhorou QoS, mas piorou distancia. A hipotese de
trabalho e que a intensificacao precoce consome parte excessiva do pequeno
orcamento antes que a populacao explore regioes promissoras. O proximo teste
deve reservar uma fracao inicial das avaliacoes para evolucao pura e ativar o
ALNS somente depois desse aquecimento.

Uma sonda posterior aplicou aquecimento de 40% em `a2-16`, mantendo sementes e
orcamento. As medianas e os resultados por semente permaneceram iguais aos do
ALNS sem aquecimento. Portanto, a hipotese de ativacao precoce nao foi
confirmada nessa instancia. Antes de testar novos percentuais, e necessario
instrumentar chamadas, avaliacoes consumidas, melhorias aceitas e sobrevivencia
dos descendentes refinados na selecao ambiental.

### Diagnostico instrumentado do ALNS

A repeticao das seis rodadas do candidato reproduziu as medianas anteriores e
registrou o caminho dos refinamentos:

| Instancia | Chamadas | Avaliacoes ALNS | Saidas alteradas | Candidatos avaliados | Sobreviventes ambientais | No arquivo final |
|---|---:|---:|---:|---:|---:|---:|
| a2-16 | 8 | 45 | 3 | 7 | 4 | 3 |
| b2-16 | 9 | 49 | 2 | 8 | 5 | 3 |

O ALNS consumiu cerca de 30% do orcamento agregado em `a2-16` e 33% em
`b2-16`, mas alterou a saida em apenas 3/8 e 2/9 chamadas. Parte dos candidatos
sobreviveu a selecao, portanto o mecanismo nao e inutil; o principal desperdicio
esta nas chamadas que percorrem todo o orcamento local e retornam o cromossomo
original. O proximo ajuste deve interromper cedo refinamentos estagnados.

### ALNS enxuto com parada antecipada

Uma iteracao ALNS podia consumir ate cinco avaliacoes por executar quatro
intensificadores. A variante enxuta limitou esse numero a um e encerrou a
chamada apos uma iteracao sem melhoria nem mudanca no arquivo local.

| Instancia | Distancia mediana | QoS mediana | Chamadas | Avaliacoes ALNS | Saidas alteradas | Paradas antecipadas |
|---|---:|---:|---:|---:|---:|---:|
| a2-16 | 323.5915 | 102.5365 | 14 | 41 | 2 | 12 |
| b2-16 | 337.1178 | 127.4996 | 12 | 38 | 3 | 11 |

Em `b2-16`, a variante enxuta igualou a distancia mediana da formulacao 2D sem
ALNS e melhorou sua QoS de 137.8970 para 127.4996. Em `a2-16`, manteve a QoS do
ALNS completo, mas perdeu sua pequena vantagem de distancia. O resultado e
promissor por demonstrar melhor alocacao do orcamento na familia `b`, mas ainda
nao justifica promocao sem validacao em outras instancias e mais sementes.

### Validacao da hipotese enxuta em instancias de 32 requisicoes

Os parametros da variante enxuta foram mantidos e avaliados em `a4-32` e
`b4-32`, que nao participaram da escolha desta configuracao especifica. Essas
instancias nao sao globalmente ineditas no projeto, portanto funcionam como
validacao da hipotese, e nao como conjunto de teste intocado de todo o estudo.

| Instancia | Metodo | Viaveis | Distancia mediana | QoS mediana | Tempo mediano (s) |
|---|---|---:|---:|---:|---:|
| a4-32 | restricoes 2 objetivos | 3/3 | 604.0412 | 203.9427 | 15.88 |
| a4-32 | ALNS enxuto | 3/3 | 604.0412 | 203.9427 | 21.77 |
| b4-32 | restricoes 2 objetivos | 3/3 | 600.1255 | 193.0531 | 23.65 |
| b4-32 | ALNS enxuto | 3/3 | 629.3771 | 187.9294 | 16.39 |

Em `a4-32`, a qualidade empatou e o ALNS foi mais lento. Em `b4-32`, o ALNS
melhorou QoS, mas piorou distancia. **Decisao: nao promover a variante enxuta ao
nucleo congelado.** Ela permanece como ablacao que evidencia um deslocamento
para conforto do passageiro, sem ganho Pareto robusto entre familias e tamanhos.

## Validacao direta da reducao objetiva

O baseline de cinco objetivos foi executado nas mesmas sementes, instancias e
teto de 50 avaliacoes usados pela formulacao 2D com dominancia por restricoes.

| Instancia | Metodo | Viaveis | Distancia mediana | QoS mediana | Tempo mediano (s) |
|---|---|---:|---:|---:|---:|
| a4-32 | baseline 5 objetivos | 3/3 | 604.0412 | 238.7479 | 17.30 |
| a4-32 | restricoes 2 objetivos | 3/3 | 604.0412 | 203.9427 | 15.88 |
| b4-32 | baseline 5 objetivos | 3/3 | 640.7756 | 221.1939 | 19.27 |
| b4-32 | restricoes 2 objetivos | 3/3 | 600.1255 | 193.0531 | 23.65 |

Na comparacao pareada, a formulacao 2D venceu distancia em 1/3 sementes de
`a4-32` e 3/3 de `b4-32`; venceu QoS em 2/3 sementes em ambas. Houve melhoria
simultanea sem piora no outro indicador em 1/3 e 3/3 sementes, respectivamente.
Esse e o sinal experimental mais consistente da etapa, mas tres sementes ainda
nao permitem teste estatistico conclusivo. A proxima expansao deve chegar a dez
sementes antes de qualquer afirmacao forte.

### Expansao para dez sementes

As mesmas configuracoes foram executadas nas sementes `9401` a `9410`. Todas as
40 execucoes produziram frente viavel e consumiram exatamente 50 novas
avaliacoes. Foi aplicado Wilcoxon pareado exato, bicaudal, com postos medios e
correcao de Holm nos quatro testes.

| Instancia | Metrica | Baseline mediana | 2D mediana | V/E/D | p-Holm | r bisserial |
|---|---|---:|---:|---:|---:|---:|
| a4-32 | distancia | 604.0412 | 604.0412 | 3/6/1 | 0.875000 | +0.200 |
| a4-32 | QoS | 243.2215 | 203.9427 | 9/1/0 | 0.015625 | +1.000 |
| b4-32 | distancia | 629.3783 | 616.3121 | 7/0/3 | 0.320312 | +0.527 |
| b4-32 | QoS | 231.8983 | 193.1125 | 9/1/0 | 0.015625 | +1.000 |

A melhoria de QoS foi consistente e permaneceu significativa apos Holm nas duas
instancias. Para distancia, ha tendencia favoravel em `b4-32`, mas nenhuma das
duas comparacoes foi estatisticamente significativa. A conclusao sustentada e
que a formulacao 2D aumenta a pressao seletiva sobre inconveniencia sem evidencia
de degradacao sistematica da distancia; os dados nao sustentam superioridade
geral em todos os indicadores.

## Criterio de promocao

Uma extensao somente entra no nucleo se melhorar a configuracao congelada em
mais de uma familia de instancias, mantiver viabilidade e apresentar beneficio
compativel com seu custo. Resultados isolados permanecem como ablacao ou
trabalho futuro.

## Estrategia de publicacao do repositorio

Durante o PIBIC e antes da submissao, recomenda-se repositorio privado com
acesso ao orientador e aos coautores. Antes da abertura, remover dados sensiveis,
segredos, artefatos temporarios e resultados nao auditados; adicionar licenca,
citacao, instrucoes reproduziveis e uma release imutavel vinculada ao artigo.
Quando autorizada pelo orientador, a versao publica pode ser arquivada em um
repositorio com DOI, preservando a correspondencia exata entre codigo,
configuracao e resultados publicados.
