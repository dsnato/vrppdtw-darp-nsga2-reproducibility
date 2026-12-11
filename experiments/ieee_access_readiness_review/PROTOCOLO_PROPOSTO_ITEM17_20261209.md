# Item 17: ALNS inspirado em Ropke e Pisinger (2006). PROPOSTA de protocolo

**Situação: ACEITA pelo autor em 10/12/2026 ("Sim, prossiga", desenho da seção 5 sem ajuste, resfriamento da seção 7); piloto pendente; ainda não congelada.** Até o aceite, era só proposta. Não foi aprovada por Péricles. Nenhuma campanha foi rodada. Só existem testes unitários e duas rodadas curtas de fumaça (a2-16, semente 42001).

Decisão de origem: o autor escolheu a opção (a) do item 17 em 8/12/2026 (`PROPOSTA_ITENS15A18_20261208.md`, seção 7). Essa escolha contraria a recomendação (c).

## 1. O que foi implementado

Arquivos novos, sem edição de nenhum arquivo existente:

- `alns_item17_20261209.py`: o ALNS e o executor (CLI).
- `test_alns_item17_20261209.py`: 12 testes unitários, que rodam em cerca de 4 s.

O ALNS é mono-objetivo: minimiza a distância total. Usa frota fixa, com `num_veiculos` rotas, algumas podendo ficar vazias. Usa o mesmo leitor (`read_cordeau_instance`), o mesmo agendador de rota (`optimize_route_schedule`, o do decoder `route_schedule_optimizer` do artigo) e o mesmo validador independente (`validate_routes_independently`, tolerância 1e-9).

Componentes de Ropke e Pisinger (R&P):

- **Remoção:** aleatória, pior (*worst*, aleatorizada com p_worst) e Shaw/parentesco (aleatorizada com p).
- **Inserção:** gulosa básica e regret-k, com k ∈ {2, 3, 4, m} e k ≤ m. Com m = 2, sobram gulosa e regret-2.
- **Ruído na inserção:** C' = max(0, C + U[−maxN, maxN]), com maxN = η · (maior distância). O uso do ruído é escolhido por pesos adaptativos próprios.
- **Pesos adaptativos:** roleta, segmentos de 100 iterações, pontuações σ1/σ2/σ3 e fator de reação r.
- **Aceitação por recozimento simulado:** a temperatura inicial é tal que uma solução 5% pior que a inicial seja aceita com probabilidade 0,5.
- **Banco de requisições:** requisições não inseridas ficam no banco, com penalidade por requisição maior que qualquer distância possível (lexicográfica). A solução final só é **viável** se o banco estiver vazio **e** o validador independente aceitar as rotas com os perfis do agendador.

**Viabilidade de uma rota:** carga dentro de [0, Q] e soma das violações de janela, tempo de viagem e duração ≤ 1e-9 no perfil do `optimize_route_schedule`.

- Antes de chamar o agendador, as posições passam por um filtro só de **condições necessárias**: capacidade, janelas no horário mais cedo e limites sem espera de viagem e duração. Um teste confirma que o filtro nunca descarta posição que o agendador aceitaria.
- As posições de uma rota são examinadas em ordem crescente de aumento de distância. A primeira aceita pelo agendador é a melhor posição viável daquela rota. Um teste compara isso com força bruta.

## 2. O que conta como uma avaliação

**Uma avaliação = uma solução completa** (todas as rotas): a construção inicial ou o resultado de uma iteração (destruição + reparo). Cada avaliação agenda cada rota com `optimize_route_schedule` e verifica tudo com `validate_routes_independently`.

- A construção inicial é a avaliação 1. Cada iteração gera exatamente mais uma. Com 1000 avaliações, são 1 construção e 999 iterações.
- Repetições de solução já visitada também contam, o que é conservador para o ALNS.
- As sondagens internas de uma rota durante a inserção **não** contam, assim como não contam as sondagens internas do decoder do NSGA-II ao decodificar um cromossomo. O número delas é registrado (`scheduler_calls_internal`, `insertion_probes_internal`).

Limitação: as duas unidades não são idênticas. O decoder do NSGA-II faz uma inserção completa por avaliação. O ALNS reinsere só q requisições (4 a 0,4n) por avaliação. Por isso o tempo de CPU também é registrado e deve ser relatado.

## 3. Desvios de R&P (todos deliberados ou forçados pelo problema)

1. **Problema.** R&P tratam o PDPTW. Aqui é o DARP de Cordeau, com tempo máximo de viagem e duração máxima de rota, verificados pelo agendador do projeto. O agendador é heurístico (folga para frente), não um agendamento exato. Uma rota que ele rejeita é tratada como inviável, como no NSGA-II do artigo.
2. **Frota fixa e sem estágio de minimização de veículos.** O objetivo é só distância (α = 1, β = 0). A penalidade γ do banco foi escolhida pelo projeto (maior que qualquer distância total possível), não tirada do artigo.
3. **Orçamento.** R&P usam 25 000 iterações; aqui são 999 iterações para igualar as 1000 avaliações do NSGA-II.
   - O resfriamento padrão é **"scaled"**: c' = 0,99975^(25000/999) ≈ 0,99376. Isso preserva a razão entre temperatura final e inicial de R&P.
   - A opção `--cooling-mode paper` usa c = 0,99975 por iteração, que quase não resfria em 999 iterações.
   - **Decisão do autor:** qual dos dois congelar.
4. **Temperatura inicial.** É calculada com a distância da solução inicial, **sem** o termo do banco. Não tenho certeza de que R&P excluem γ nesse cálculo. Conferir no PDF.
5. **Ruído.** É aplicado ao custo da melhor inserção viável de cada par (requisição, rota), não a cada posição dentro da rota.
6. **Regret-k com menos de k rotas viáveis.** A requisição com menos rotas viáveis vai primeiro (a de menos rotas antes), depois a de maior regret, com empate pelo menor custo. A regra exata de R&P para esse caso não foi reproduzida literalmente. Conferir.
7. **Parentesco (Shaw).**
   - O termo de compatibilidade de veículos (ω) é zero, porque a frota é homogênea.
   - Normalizações: distância pela maior distância, tempo pelo maior fim de janela e carga pela maior diferença de demanda. Em Cordeau a demanda é 1, então o termo de carga também é zero.
8. **Solução inicial.** É construída pela inserção gulosa básica, sem ruído, a partir de rotas vazias. Não tenho certeza de que R&P constroem exatamente assim.
9. **Atualização de pesos.** Um operador não usado no segmento mantém o peso.
10. **Caches.** Os caches de agendamento e de inserção por conteúdo da rota não mudam o resultado, só o tempo.

**Valores dos parâmetros** (constantes nomeadas no código): w = 0,05; c = 0,99975; σ1 = 33, σ2 = 9, σ3 = 13; r = 0,1; η = 0,025; ξ = 0,4; q ∈ [4, min(100, ξn)]; p = 6; p_worst = 3; φ = 9, χ = 3, ψ = 2, ω = 5; segmento de 100; 25 000 iterações.

Esses valores foram escritos **de memória da leitura do artigo**, não conferidos no PDF nesta sessão. **Precisam ser conferidos no PDF antes do congelamento.**

## 4. Verificações feitas

- **Testes unitários:** 12/12 OK em ~4 s. Cobrem:
  - os operadores (remoção de pares inteiros; *worst* com y = 0 remove a maior economia; inserção gera rotas viáveis e serve cada requisição uma vez);
  - o filtro necessário e a melhor inserção contra força bruta;
  - a contagem exata do orçamento;
  - o determinismo por semente;
  - que toda solução relatada viável passa no validador independente com a mesma distância;
  - a criação exclusiva de `started.json` e `result.json`, recusando diretório existente.
- **Fumaça a2-16, semente 42001, 1000 avaliações** (diretório temporário, fora do repositório):

  | Resfriamento | Melhor distância viável | Viável | Avaliações | CPU |
  |---|---|---|---|---|
  | scaled | 295,194 | sim | 1000 | 3,3 s |
  | paper | 295,194 | sim | 1000 | 4,1 s |

  - Nenhum candidato com rota inválida.
  - A melhor solução foi achada na avaliação 38.
  - Só 34 soluções distintas em 1000 avaliações: a busca repete muito em a2-16.
  - Isto **não é resultado**: uma semente, uma instância.
- **Identidade dos dados do NSGA-II (item 16).** Em a2-16 e b4-32, sementes 42001 e 42017, refiz o ponto de menor distância de `campanha_item16_20261208/<inst>/factorial_2d_constraint/<seed>/curve_points.json`:
  - peguei as rotas em `example_routes_by_first_index`;
  - reagendei com `optimize_route_schedule`;
  - validei com `validate_routes_independently` (tolerância 1e-6).
  - Distância, tempo total e espera bateram exatamente, e as soluções são viáveis.
  - Os pontos são `[distancia, tempo_total, tempo_espera, first_candidate_index]` e incluem só candidatos viáveis pelo decoder.

## 5. Desenho de comparação proposto (aguarda aceite)

- **Instâncias:** a2-16, a3-24, a4-32, b2-16, b3-24 e b4-32.
- **Sementes:** 42001 a 42030 (30), as mesmas do item 16. O pareamento por semente é só convenção, porque os geradores dos dois métodos não são o mesmo fluxo.
- **Orçamento:** 1000 avaliações (seção 2).
- **Execução:** 180 rodadas do ALNS, uma por processo, com `--pin-cpu`, depois que a campanha do item 15 liberar as CPUs. Diretório novo `campanha_item17_<data>/<inst>/alns/<seed>/`.
- **Métrica primária:** melhor distância viável em 1000 avaliações.
  - ALNS: `best_feasible_distance`.
  - NSGA-II 2D do artigo: menor `distancia` entre os pontos de `factorial_2d_constraint/<seed>/curve_points.json` com `first_candidate_index < 1000`.
  - Antes de usar, repetir a verificação de identidade (seção 4) para as 180 rodadas do NSGA-II e revalidar as 180 soluções do ALNS.
- **Teste:** Wilcoxon pareado exato bilateral por instância (`paired_analysis_guard.analyze_pair`, distância menor é melhor), Holm sobre as 6 instâncias, α = 0,05.
  - Se alguma rodada de uma instância não tiver solução viável, essa instância entra no Holm com p = 1 e é relatada descritivamente, como no item 16.
- **Descritivos:**
  - mediana das diferenças com intervalo bootstrap;
  - vitórias/empates/derrotas;
  - gap ao BKS;
  - CPU e tempo de parede (não testados);
  - taxa de soluções viáveis.
- **Antes de congelar:**
  1. conferir os parâmetros de R&P no PDF;
  2. o autor escolher o resfriamento ("scaled" ou "paper");
  3. rodar um piloto de 1 semente por instância (fora das 30) para medir o tempo nas instâncias maiores, que não foi medido.

**Limitações para o texto:**

- A implementação é "inspirada em" R&P, não o código original.
- A comparação é só em distância. O NSGA-II do artigo é biobjetivo (distância e inconveniência), e por isso esta comparação favorece o ALNS por construção. Não mede a qualidade da frente.

## 6. Conferência dos parâmetros (9/12/2026)

Os parâmetros foram conferidos na versão de relatório técnico do artigo: capítulo 4 da tese de doutorado de S. Ropke (DIKU, 2005, atualizada em 2006), que traz as versões de relatório técnico dos artigos submetidos. O PDF da revista não pôde ser acessado (HTTP 403), então eventuais diferenças entre as duas versões não foram verificadas.

- **Os 13 valores conferem:** w = 0,05; c = 0,99975; σ = 33/9/13; r = 0,1; η = 0,025; ξ = 0,4; q entre 4 e min(100, ξn); p = 6; p_worst = 3; φ/χ/ψ/ω = 9/3/2/5; segmentos de 100 iterações; 25.000 iterações.
- **Ressalva:** as letras gregas não apareceram no PDF lido. Os símbolos foram associados pela posição nas fórmulas e na lista de parâmetros; os números foram lidos diretamente.
- **Regras confirmadas no texto:**
  - a temperatura inicial usa o custo da solução inicial sem o termo do banco de pedidos (o "desvio 4" da seção 3 é, na verdade, a regra do artigo);
  - quando um pedido cabe em menos de k rotas, o regret-k insere primeiro o pedido com menos rotas viáveis (o "desvio 6" também segue o artigo);
  - a pontuação só premia soluções ainda não visitadas;
  - o ruído é uma escolha com peso adaptativo própria;
  - as inserções são: gulosa básica, regret-2, -3, -4 e regret-m.
- **O artigo não especifica** o valor da penalidade do banco de pedidos (só diz "um valor alto") nem a construção inicial nas execuções de distância. As escolhas do código continuam sendo desvios declarados.
- **Falta decidir:** o resfriamento ("scaled" ou "paper").
- **Rascunhos prontos para congelar:**
  - lançador `lancar_item17_20261209.py` (piloto: 1 semente, 43001, por instância);
  - análise pré-declarada `analisar_item17_20261209.py`, testada de ponta a ponta em dados de teste fora do repositório.

## 7. Resfriamento: decisão delegada pelo autor (9/12/2026)

O autor delegou a escolha ao agente ("decida aí o que é melhor"). É uma decisão do autor por delegação, não uma aprovação de Péricles.

- **Principal: "scaled".** A taxa vira c' = 0,99975^(25000/999) ≈ 0,99376 por iteração. Razões:
  1. O que R&P calibraram foi a forma do resfriamento para 25.000 iterações: a temperatura final é 0,99975^25000 ≈ 0,2% da inicial. Com c = 0,99975 e só 999 iterações, ela terminaria em ≈ 78% da inicial. A busca aceitaria pioras até o fim, sem a fase de intensificação. O reescalonamento preserva a razão final/inicial do artigo no orçamento comparável.
  2. Numa comparação com baseline, o concorrente recebe a melhor configuração razoável. Usar um resfriamento sabidamente inadequado ao orçamento enfraqueceria o ALNS de propósito.
- **Sensibilidade, pré-declarada e só descritiva: "paper"** (c = 0,99975 por iteração), nas mesmas 6 instâncias e 30 sementes, em `alns_paper/<seed>`.
  - Entra na análise só como medianas, quartis e diferenças pareadas medianas em relação ao ALNS principal e ao NSGA-II.
  - Nunca é testado e não entra no Holm.
  - Custo: mais 180 execuções curtas.
- **Já incorporado ao rascunho:** o lançador (`sensitivity_cooling_modes` no protocolo) e a análise, testada de ponta a ponta em dados de teste.
- **Falta:** o piloto (1 semente, 43001, por instância e braço: 12 execuções curtas) e o congelamento.

## 8. Ajustes antes dos dados e script de congelamento (10/12/2026)

- **Diferença para o BKS:** a análise prometia esse descritivo, mas não o calculava. Agora calcula, com os BKS da Tabela `tab:cordeau-bks` do artigo (a2-16 294,25; a3-24 344,83; a4-32 485,50; b2-16 309,41; b3-24 394,51; b4-32 494,82). A coluna do inventário oficial não é o BKS e não é usada.
- **Caso de borda corrigido:** a mediana da diferença do braço de sensibilidade contra o NSGA-II dava erro se nenhuma semente válida coincidisse; agora fica `None`.
- O teste de ponta a ponta com dados de teste (fora do repositório, 2 sementes em a2-16) foi refeito e passa. Não é resultado.
- **Congelamento:** `congelar_item17_20261210.py` grava `PROTOCOLO_CONGELADO_ITEM17_20261210.json` só se (1) a linha de situação desta proposta registrar o aceite do autor ("ACEITA") e (2) o piloto estiver completo (12 execuções). Com `--check`, só confere. Grade: 6 instâncias, sementes 42001–42030, 1000 avaliações, resfriamento "scaled" e sensibilidade "paper": 360 execuções. Hashes de 20 arquivos, incluindo a lista de hashes da campanha do item 16.
- **Falta:** o piloto (depois do item 18, para não disputar os núcleos nem distorcer o tempo), o aceite do autor ao desenho da seção 5 e o "pode rodar".

