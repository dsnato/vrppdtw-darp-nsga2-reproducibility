# Item 11 de Péricles: proposta de protocolo para k-PD com tempo comparável (8/12/2026)

**Estado (atualizado em 8/12): recomendações da seção 6 ACEITAS pelo autor ("Aceito as recomendações"); protocolo congelado em `PROTOCOLO_CONGELADO_ITEM11_20261208.json`; campanha NÃO lançada.** Texto original da proposta:

**Estado original: PROPOSTA, não congelada e não lançada.** Nada aqui foi aprovado por Péricles. As decisões da seção 6 cabem ao autor. Nenhuma campanha roda sem o "pode rodar" explícito do autor.

## 1. Pedido

O documento de prioridades (item 11) pede k-PD "sob tempo comparável, avaliações registradas e testes estatísticos; não esconder custo". A bateria histórica do artigo não atende a isso, porque usou esforço desigual (11 a 29 vezes o tempo do método puro nas instâncias grandes) e não aplicou teste. Por isso ela está no artigo só como registro descritivo.

## 2. O que já foi feito (preparação, sem valor confirmatório)

### Executor novo

O executor é `kpd_tempo_item11_20261208.py`, um módulo novo e datado; nenhum arquivo preso por hash foi editado.

- **Métodos:** os três usam a configuração do artigo (v4: 2D com restrições, população 20, decoder `route_schedule_optimizer`, sem busca local nem ALNS).
  - `pure`: a própria configuração do artigo;
  - `ppdd`: k-PD com k = 2, probabilidade 0,25 por filho e 8 tentativas;
  - `kpd3`: o mesmo, até k = 3.

  A probabilidade 0,25 e as 8 tentativas são os valores da bateria histórica (`constraint_ppdd_search` e `constraint_kpd3_search`). Aqui eles entram **sem** busca local e ALNS, para que o k-PD seja a única diferença em relação à configuração do artigo.
- **Orçamento:** tempo de CPU do processo, e não avaliações.
  - Cada candidato registrado leva o tempo de CPU em que foi avaliado; a métrica usa só os candidatos registrados até o limite.
  - As avaliações são contadas e registradas. O contador do solver inclui as rotas k-PD inviáveis, que `nsga2_v6_advanced` não guarda, e a diferença é relatada à parte.

### Achado sobre a medição de tempo

O processador é um i7-12700H, com 6 núcleos rápidos (2 linhas de execução cada) e 8 núcleos lentos. O mesmo segundo de CPU rende trabalho diferente conforme o núcleo e a carga.

Em a3-24, método `pure`, semente 49101, com 60 s de CPU:

| Condição | Candidatos registrados |
|---|---|
| Presa a um núcleo rápido, 6 execuções simultâneas | 866–881 (cerca de ±1%) |
| Presa a um núcleo lento | 616–629 |
| Sem fixar núcleo, 14 execuções simultâneas | cerca de 520 (convertido do piloto de 180 s) |

**Regra proposta:** cada execução fica presa (`--pin-cpu`) a um núcleo rápido diferente, nas linhas lógicas 0, 2, 4, 6, 8 e 10, com no máximo 6 execuções simultâneas. Fora disso, "tempo igual" não significa esforço igual.

### Piloto exploratório

Uma semente (49101), 6 instâncias × 3 métodos.

- **Sem fixar núcleo:** 180 s.
- **Fixado em núcleos rápidos:** 120 s, 18 de 18 execuções, em cerca de 6,5 minutos de relógio.

A sequência de busca depende só da semente: as duas versões produzem as mesmas trajetórias, e só muda o ponto de corte. Resumos em `piloto_item11_20261208/resumo_piloto*.json`.

### HV primário com 120 s fixados (uma semente, sem teste e sem conclusão)

| Instância | pure | ppdd | kpd3 | Candidatos registrados (pure / ppdd / kpd3) |
|---|---|---|---|---|
| a2-16 | 0,0768 | 0,0762 | 0,0763 | 3.781 / 4.543 / 4.232 |
| a3-24 | 0,1123 | 0,1848 | 0,1665 | 1.638 / 1.768 / 1.691 |
| a4-32 | 0,1745 | 0,1515 | 0,1752 | 926 / 1.035 / 972 |
| b2-16 | 0,1207 | 0,1248 | 0,1266 | 3.789 / 3.914 / 3.828 |
| b3-24 | 0,1194 | 0,1551 | 0,1318 | 1.656 / 1.681 / 1.620 |
| b4-32 | 0,1489 | 0,1480 | 0,1504 | 876 / 923 / 905 |

- Nenhum ponto ficou fora das caixas de referência.
- Com uma única semente, as diferenças não significam nada estatisticamente.
- Os métodos com k-PD registram mais candidatos completos no mesmo tempo, porque parte do tempo vai para rotas k-PD, que são mais baratas que decodificar um cromossomo inteiro.

## 3. Regra de HV

É a mesma do item 9:
- caixas fixas de `referencias_propostas_2x2_20261202.json`, com braço primário de 50% e de sensibilidade de 20%;
- pontos viáveis distintos registrados até o limite de CPU;
- pontos fora da caixa excluídos e contados.

## 4. Desenho proposto

- **Instâncias:** as 6 de sempre (a2-16, a3-24, a4-32, b2-16, b3-24 e b4-32).
- **Métodos:** `pure`, `ppdd` e `kpd3`.
- **Sementes:** 41001–41030, novas.
- **Orçamento:** 120 s de CPU por execução, com execução presa a núcleo rápido e no máximo 6 simultâneas. Cortes descritivos em 30 s e 60 s.
- **Ordem:** os 3 métodos da mesma instância e semente rodam juntos, para enfrentar a mesma carga.
- **Família confirmatória:**
  - 12 testes: em cada instância, `ppdd` − `pure` e `kpd3` − `pure`;
  - métrica: HV primário em 120 s;
  - Wilcoxon pareado exato bilateral, com Holm m = 12 e α = 0,05.
- **Descritivo:**
  - IC bootstrap;
  - melhor distância;
  - avaliações completas, rotas k-PD avaliadas e tempo de relógio;
  - braço de sensibilidade;
  - cortes de 30 s e 60 s;
  - `ppdd` contra `kpd3`, sem teste.
- **Não equivalência:** ausência de diferença não é equivalência (item 13).

## 5. Custo estimado

540 execuções × cerca de 128 s ÷ 6 simultâneas ≈ **3,2 h**. Com 180 s por execução, cerca de 4,7 h.

## 6. Decisões para o autor

1. **Orçamento:** 120 s de CPU (recomendado; com isso, o `pure` fica entre 900 e 3.800 avaliações, perto do orçamento do artigo nas instâncias maiores) ou 180 s.
2. **Métodos:** `pure`, `ppdd` e `kpd3` (recomendado), ou também a variante limitada pela capacidade.
3. **Família:** 12 contrastes contra `pure`, com Holm m = 12 (recomendado).
4. **Instâncias:** as 6 de sempre (recomendado). Incluir a8-96 e b8-96, que aparecem na tabela histórica do k-PD, custa muito mais, porque precisaria de um orçamento maior.
5. **Fixação de núcleo:** 6 núcleos rápidos, uma execução por núcleo físico (recomendado).

Depois das decisões, o próximo passo é escrever o lançador e a análise, congelar o protocolo com hashes e só então pedir autorização para rodar.

## 7. Decisões tomadas (8/12)

O autor aceitou as cinco recomendações: 120 s de CPU; `pure`, `ppdd` e `kpd3`; 12 contrastes contra `pure` com Holm m = 12; as 6 instâncias de sempre; fixação nos núcleos rápidos (linhas lógicas 0, 2, 4, 6, 8 e 10, no máximo 6 simultâneas); sementes 41001–41030. Isto é decisão do autor, não aprovação de Péricles. Lançador: `lancar_item11_20261208.py`. Análise pré-declarada: `analisar_item11_20261208.py` (bootstrap com semente 42999).
