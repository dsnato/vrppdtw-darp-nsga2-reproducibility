# Item 10 de Péricles: baseline de população inicial heurística

**Proposta. Não congelada, sem hashes de protocolo. Nenhuma campanha foi iniciada.** Depende da revisão
explícita do autor. Decisões do autor não são aprovações de Péricles.

## 1. O que o item pede e o que já existe

- **Pedido do item 10:** "baselines simples: população inicial heurística e busca aleatória com o mesmo decoder e
  orçamento".
- **A busca aleatória já está feita** na campanha v4: 180 execuções com o mesmo decoder e 1.000 avaliações.
  Como foi pré-declarado, ela é tratada só de forma descritiva.
- **Achado da leitura do código:** as quatro células fatoriais da v4 já começam com uma população inicial
  heurística mista (`NSGA2Advanced.inicializar_populacao`, que `FactorialNSGA2` não sobrescreve). As estratégias
  são aplicadas em ciclo, um indivíduo de cada vez:
  - aleatória;
  - prazo mais cedo (`earliest_deadline`);
  - vizinho mais próximo;
  - agrupamento espacial;
  - agrupamento temporal;
  - menor custo incremental.

  O cromossomo heurístico recebe uma mutação simples com probabilidade 0,35. O artigo já descreve isso na
  seção "Encoding, Initial Population, and Decoding".
- **Pergunta que falta responder:** com o mesmo decoder e as mesmas 1.000 avaliações, o NSGA-II faz melhor do que
  apenas sortear repetidamente da sua própria inicialização heurística?

## 2. Método proposto: `heuristic_sampling`

Implementado em `amostragem_heuristica_item10_20261207.py`, um módulo novo e datado. Nenhum arquivo preso por
hash foi editado; o módulo só importa os arquivos protegidos.

- **Regra de sorteio:** idêntica à de `inicializar_populacao`: mesmas estratégias, mesma ordem cíclica e mesma
  probabilidade de mutação 0,35.
- **Mesma configuração da v4:**
  - classe de solver `FactorialNSGA2`;
  - decoder `route_schedule_optimizer`;
  - cache de avaliações;
  - teto de 1.000 avaliações;
  - sem busca local, ALNS ou PPDD.
- **Parada:** quando o teto é atingido ou ao chegar a 10.000 tentativas, o mesmo limite da busca aleatória.
- **Sem evolução:** não há seleção, cruzamento nem evolução.
- **Registro:** grava `started.json`, `neutral_evaluated.json` (no mesmo formato da v4) e `result.json`, sempre
  em diretório novo, sem sobrescrever nada.

## 3. Piloto exploratório (7/12/2026), que não é resultado

Configuração:
- 6 instâncias × 2 sementes **fora da campanha** (39001 e 39002), 12 execuções;
- saídas em `piloto_item10_20261207/` e resumo em `piloto_item10_20261207/resumo_piloto.json`, gerado por
  `resumir_piloto_item10_20261207.py`.

O piloto conferiu só a mecânica:
- **Orçamento:** as 12 execuções atingiram exatamente 1.000 avaliações, com 2.185 a 2.350 tentativas cada.
  As tentativas que sobram (1.185 a 1.350) caíram no cache, porque o cromossomo heurístico sem mutação é
  determinístico.
- **Hipervolume:** pôde ser calculado nos dois braços de referência (50% e 20%) em todas as 12 execuções, sem
  ponto fora da caixa. A regra é a da v4: todos os pontos viáveis distintos, sem corte.
- **Candidatos viáveis:** 172 a 872 de 1.000 por execução.
- **Tempo do laço de amostragem:** cerca de 32–46 s nas instâncias de 16 requisições, 71–84 s nas de 24 e
  131–136 s nas de 32. O piloto inteiro levou 995 s.

**Observação para planejamento, que não é evidência:**
- Os HV do piloto ficaram na mesma faixa das medianas dos métodos fatoriais da v4. Em a3-24 e a4-32, as duas
  sementes do piloto ficaram acima da mediana da célula 2D com restrições.
- São só 2 sementes, diferentes das da v4, sem pareamento e sem teste.
- Isso indica que o baseline pode ser competitivo com 1.000 avaliações e que o resultado da campanha completa
  pode ser desfavorável ao NSGA-II em algumas instâncias. Deve ser relatado como for.

## 4. Grade proposta (para revisão)

- **Execuções:** 6 instâncias da v4 × sementes 30001–30030 = **180 execuções** de `heuristic_sampling`.
- **Reaproveitamento:** os dados dos métodos fatoriais e da busca aleatória da v4 são reutilizados sem
  reexecução.
- **Custo estimado pelo piloto:** cerca de 4,1 h sequenciais, com folga para leitura e gravação.
- **Métrica:** a mesma HV 3D normalizada da v4, com as mesmas referências
  (`referencias_propostas_2x2_20261202.json`): 50% como primária e 20% como sensibilidade. Uma execução com ponto
  fora da caixa fica bloqueada, não é cortada.

## 5. Decisões que cabem ao autor antes de congelar

1. **Tipo de análise:**
   - (A) só descritiva (mediana e quartis por instância), como a busca aleatória na v4;
   - (B) teste pré-declarado: Wilcoxon pareado exato, por instância, de `factorial_2d_constraint` (o
     candidato do artigo) contra `heuristic_sampling`, com Holm m = 6 em família própria e bootstrap
     percentil descritivo (10.000 reamostragens).

   **Recomendação: B**, declarada antes de rodar, porque o pedido é para revista. A busca aleatória
   continua descritiva: os dados dela já foram vistos, e um teste sobre ela agora seria post hoc.
2. **Pareamento:** o pareamento por semente é nominal, porque a mesma semente não gera a mesma sequência
   aleatória em métodos diferentes. A v4 tem a mesma característica.
3. **Execução:** usar a infraestrutura de blocos da v4 (sessões, revisão por bloco) ou um laço simples com
   diretórios exclusivos, como no piloto. O laço simples basta para 180 execuções curtas, mas não tem a
   auditoria de retomada da v4.

Depois da revisão do autor: congelar o protocolo com hashes num arquivo novo, rodar e analisar uma única vez.

## 6. Decisão sobre a análise (7/12/2026): B

O autor delegou a escolha ao agente, pedindo que ela se baseie no que Péricles escreveu. Isto é decisão do autor por
delegação, não aprovação de Péricles. Motivos:

- **O texto do item 10 não exige teste.** Ele pede "baselines simples ... com o mesmo decoder e orçamento". O item 11,
  em contraste, pede testes de forma explícita. Pela letra, A atenderia.
- **O objetivo é revista.** Para revista, Péricles indicou "idealmente cobrir 1–14". O artigo já usa Wilcoxon exato
  com Holm. Um baseline simples só cumpre sua função (mostrar se o algoritmo supera algo trivial) quando a comparação
  é avaliável com o mesmo rigor do resto do artigo.
- **Assimetria das escolhas.** B contém A, porque as estatísticas descritivas são relatadas de qualquer forma. Um
  teste só pode ser declarado antes dos dados; se depois ele se mostrar desnecessário, basta relatar o descritivo.
  Começar por A e acrescentar um teste depois seria análise post hoc, o que Péricles critica.
- **Item 13.** Como o piloto sugere que o baseline pode ser competitivo, um resultado não significativo é possível.
  O protocolo declara que não significância não é equivalência e não aplica TOST.
- **Busca aleatória.** Continua só descritiva, como foi declarado na v4.

Execução: laço simples com diretórios exclusivos e checagem de hashes antes de cada execução
(`lancar_item10_20261207.py`). A campanha **só começa com o "pode rodar" explícito do autor.**
