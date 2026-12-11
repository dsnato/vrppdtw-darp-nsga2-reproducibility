# Item 18: proposta de protocolo (9/12/2026)

**Estado: ACEITA pelo autor em 10/12/2026, com as alterações da §6** (antes: PROPOSTA). Não foi aprovada por Péricles. Nenhuma execução da campanha foi feita. A proposta ainda está incompleta: as caixas de HV e a estimativa de custo dependem do piloto (§4), que só roda depois que a campanha do item 15 liberar os núcleos.

## 1. O que o item pede e o que o autor decidiu

Péricles pediu mais instâncias de Cordeau e janelas mais apertadas. O autor decidiu em 8/12 (PROPOSTA_ITENS15A18_20261208.md, §7):

- 6 instâncias oficiais novas com a comparação do item 10;
- variantes sintéticas com janelas apertadas, com verificação de viabilidade.

## 2. Comparação

É a mesma do item 10:

- **Métodos:** a amostragem da inicialização heurística (`heuristic_sampling`) contra o NSGA-II 2D do artigo (`factorial_2d_constraint`, parâmetros V4).
- **Orçamento:** 1000 avaliações completas e o mesmo decodificador.
- **Medida:** HV primário (caixa de 50%) dos pontos viáveis distintos (distância, tempo total, espera). Diferenças positivas favorecem o NSGA-II.
- **Executor novo:** `executar_item18_20261209.py`. Ele só importa os executores existentes, `formulacoes_item16_20261208.execute` e `amostragem_heuristica_item10_20261207.execute`; nenhum arquivo existente foi alterado.

| Família | Instâncias | Execuções |
|---|---|---|
| F1 | a2-20, b2-20, a3-30, b3-30, a5-40, b5-40 (oficiais) | 6 × 2 métodos × 30 sementes = 360 |
| F2 | variantes apertadas a2-16-tw0, a3-24-tw0, a4-32-tw0, b2-16-tw0, b3-24-tw0, b4-32-tw0 | 360 |

- **Sementes:** 48001 a 48030. São novas para que nenhuma execução reaproveite dados já vistos. As sementes do piloto são 47001 e 47002, e as da checagem de viabilidade, 46001.
- **Testes:** Wilcoxon pareado exato bilateral e Holm **dentro de cada família**, com α = 0,05.
- **Instância não avaliável:** se faltar qualquer uma das suas 60 execuções, a instância entra no Holm com p = 1.
- **Descritivo:** bootstrap pareado da mediana (10.000 reamostras, semente 48999), quartis, braço de sensibilidade (20%), pontos fora da caixa, candidatos viáveis, melhor distância e tempo.
- **Interpretação:** não significância não é equivalência, e o pareamento por semente é nominal.

**Regra de HV, diferente do item 10.** O item 10 bloqueava a instância se algum ponto caísse fora da caixa. Aqui o ponto fora é **excluído e contado**, como nos itens 11 e 16. Motivo: as caixas vêm de um piloto de só 2 sementes, e bloquear tornaria a família frágil. Uma execução sem ponto viável dentro da caixa tem HV 0, que é um valor válido. **Decisão do autor:** aceitar esta regra ou voltar à do item 10.

## 3. Variantes com janelas apertadas

Gerador: `gerar_janelas_apertadas_item18_20261209.py`. As variantes ficam em `benchmarks/cordeau_darp/janelas_apertadas_20261209/`, com manifesto de SHA-256. Os originais não foram tocados.

**Regra.** Em Cordeau, cada pedido tem uma ponta com janela de 15 min e a outra aberta, [0, 1440]. A ponta aberta recebe a janela da ponta apertada deslocada pelo serviço mais a viagem direta, alargada S minutos só para o lado de fora:

- **Ida:** a janela da entrega vira [⌊e_p + s + T⌋, ⌈l_p + s + T⌉ + S].
- **Volta:** a janela da coleta vira [⌊e_d − s − T⌋ − S, ⌈l_d − s − T⌉].
- **Valores de S:** S = 0 (tw0, estrito) e S = 15 (tw15, moderado). Todo o resto é copiado.

**Conferência.**

- Um script independente releu as 12 variantes com o leitor do projeto:
  - 0 divergências da regra;
  - matrizes, capacidade, tempo a bordo e duração idênticas às originais;
  - janela máxima de 16 min em tw0 e de 31 min em tw15.
- Pela construção, a viagem direta cabe nas duas janelas. Isso **não** prova viabilidade da instância inteira, porque a frota é fixa.

**Viabilidade.** `verificar_janelas_item18_20261209.py` roda numa CPU de eficiência (13), fora dos núcleos da campanha, por dois caminhos:

- **(a) Exato:** o MIP de distância do item 15 com limite de 300 s, e a solução auditada pelo validador independente.
- **(b) Decodificador:** uma execução do NSGA-II 2D (1000 avaliações, semente 46001), contando os candidatos viáveis.

Resultados até agora; o restante está rodando:

| Variante | MIP | Distância ótima | Validador | NSGA-II: viáveis / melhor |
|---|---|---|---|---|
| a2-16-tw0 | ótimo | 332,98 | ok | 803 / 332,98 |
| a2-16-tw15 | ótimo | 294,25 | ok | 903 / 305,18 |
| a3-24-tw0 | ótimo | 364,35 | ok | 976 / 391,27 |

Observação: o ótimo de a2-16-tw15 (294,25) é igual ao BKS da instância original. Ou seja, a folga de 15 min praticamente não restringe a distância, enquanto tw0 restringe (+13%). Por isso a proposta usa **tw0** em F2. tw15 fica só como informação de viabilidade. **Decisão do autor:** tw0, tw15 ou ambos (ambos custam mais 360 execuções e criam uma terceira família).

## 4. Piloto e caixas de HV (o ponto delicado)

Antes de congelar:

1. Rodar `lancar_item18_20261209 --phase pilot` nas 12 instâncias de F1 e F2, com as sementes 47001 e 47002 e os 2 métodos: 48 execuções nos 6 núcleos de desempenho.
2. Rodar `fixar_caixas_item18_20261209`. A regra é a mesma de `referencias_propostas_2x2_20261202.json`: limite inferior 0, e referência = (1 + margem) × o máximo, por eixo, dos pontos viáveis distintos de todas as execuções do piloto, com margem de 50% para o primário e de 20% para a sensibilidade.
3. O arquivo `referencias_item18_20261209.json` é criado em modo exclusivo e congelado junto com o protocolo.

Diferença em relação às caixas de 2/12: lá as caixas vieram de sementes de calibração de uma bateria anterior. Aqui vêm do piloto, com as duas sementes e os dois métodos.

**Custo.** Ainda desconhecido. A referência é de 31 s por execução com 16 pedidos e 130 s com 32. Com 40 pedidos, deve passar de 3 min. O piloto vai medir o custo. Estimativa grosseira: de 6 a 15 h para as 720 execuções.

## 5. Arquivos e o que falta

**Arquivos novos:**

- gerador: `gerar_janelas_apertadas_item18_20261209.py`;
- verificação: `verificar_janelas_item18_20261209.py`;
- executor: `executar_item18_20261209.py`;
- lançador (piloto e campanha, com verificação de hash antes de cada lançamento): `lancar_item18_20261209.py`;
- caixas: `fixar_caixas_item18_20261209.py`;
- análise pré-declarada (sem `--analisar`, só relata o progresso): `analisar_item18_20261209.py`.

**Falta:**

- terminar a verificação de viabilidade;
- aceite do autor (sementes, regra de HV, tw0/tw15);
- piloto;
- caixas;
- testes unitários do analisador;
- script de congelamento (`PROTOCOLO_CONGELADO_ITEM18_20261209.json` com a grade e os SHA-256);
- o "pode rodar".

A campanha deve começar depois do item 15 e antes do item 17, que também usará os 6 núcleos.

## 6. Piloto, achados e decisões aceitas (10/12/2026)

- **Piloto concluído** (9/12, 20:25–20:55): 72 execuções, 216 arquivos sem corrupção. Caixas fixadas em `referencias_item18_20261209.json`. Custo estimado da campanha: cerca de 4,5 h.
- **Verificação de viabilidade das 12 variantes:**
  - as 6 tw15 são viáveis;
  - em tw0, b2-16-tw0 e b3-24-tw0 são **inviáveis**, provado pelo MIP.
- **b2-20 e b3-30 (oficiais):** nenhuma execução do piloto (2 métodos × 2 sementes) achou solução viável. O MIP acha o ótimo auditado de b2-20 (332,64) em 1 s. A falha é do decodificador, não da instância. Em b3-30, o MIP não concluiu em 2 min.
- **Decisões aceitas pelo autor ("Aceito as duas", 10/12):**
  1. **F2 = as 6 variantes tw15**, em vez de tw0, que teria 2 instâncias inviáveis. Ressalva: em a2-16 a folga de 15 min não altera a distância mínima.
  2. **b2-20 e b3-30 permanecem em F1.** Foram escolhidas antes dos dados, e removê-las esconderia um resultado desfavorável. Como não têm caixa do piloto, usam a **caixa de reserva**: os máximos por eixo dos pontos viáveis de todas as execuções da campanha na instância, com os dois métodos juntos (cega ao método) e as mesmas margens. Se nenhuma execução achar ponto viável, todo HV é 0, as diferenças são nulas e p = 1. Isso será relatado como limitação do decodificador, junto com o número de execuções com alguma solução viável.
- **Implementação:**
  - análise e testes atualizados (15/15);
  - teste de ponta a ponta com os dados do piloto como se fossem a campanha (não é resultado);
  - congelamento em `PROTOCOLO_CONGELADO_ITEM18_20261209.json`.
- **A campanha só começa com o "pode rodar" do autor**, depois que terminar a campanha do item 15.
