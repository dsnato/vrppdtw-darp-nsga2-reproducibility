# Resultado do item 11 — k-PD com tempo de CPU comparável (8/12/2026)

## Proveniência

- **Protocolo:** congelado em `PROTOCOLO_CONGELADO_ITEM11_20261208.json` (SHA-256 `718b6bf209df7b9926753e4b0d050c6dc21bc13a5656099147418b62ab8c99cb`).
  - Decisões do autor em `PROTOCOLO_PROPOSTO_ITEM11_20261208.md` §7.
- **Campanha:** autorizada pelo autor ("Pode rodar").
  - Iniciada em 8/12 às 14:43 e concluída às 17:55 (3,20 h de relógio; 64 819 s de CPU somados).
  - 540/540 execuções completas, sem falhas e sem interrupções.
  - Cada execução ficou presa a um núcleo rápido; a distribuição foi de 86 a 92 execuções por núcleo (0, 2, 4, 6, 8, 10).
- **Dados:** pasta `campanha_item11_20261208/`, com 49 MB, não versionada.
  - Hashes em `resultado_item11/sha256_campanha_item11.txt` (2160 arquivos).
  - Log em `campanha_item11_stdout.log`.
- **Análise pré-declarada:** rodada **uma única vez** com `analisar_item11_20261208 --analisar`.
  - Arquivo: `resultado_item11/analise_20261208T205715.json`.
  - SHA-256: `2685dcf30f93346655f533104726cd6acf6819205850b2d58dc59fa00a021ab3`.

## Desenho (resumo)

- **Grade:** 6 instâncias (a2-16, a3-24, a4-32, b2-16, b3-24, b4-32) × 3 métodos × sementes 41001–41030.
- **Métodos** (NSGA-II 2D com dominância por restrições, parâmetros V4, sem LS/ALNS):
  - puro: sem k-PD;
  - PPDD: k = 2, probabilidade 0,25;
  - kPD3: k = 3, probabilidade 0,25.
- **Orçamento:** 120 s de CPU por execução.
- **Métrica primária:** HV 3D normalizado (distância, tempo total, espera) dos pontos viáveis distintos avaliados até o corte.
  - Caixa fixa do braço primário (50%).
  - Pontos fora da caixa são excluídos e contados.
- **Família confirmatória:** 12 testes (PPDD − puro e kPD3 − puro em cada instância).
  - Wilcoxon pareado exato, com correção de Holm só dentro dos 12, α = 0,05.
  - Diferença positiva favorece a variante k-PD.
- **Análises descritivas** (sem teste): cortes de 30 s e 60 s, braço de sensibilidade (20%) e kPD3 − PPDD.

## Resultado confirmatório (120 s, braço primário)

| Instância | Comparação | Mediana pareada de ΔHV | IC 95% bootstrap (descritivo) | p | p Holm | r_rb |
|---|---|---:|---|---:|---:|---:|
| a2-16 | PPDD − puro | −0,00020 | [−0,00048; 0,00006] | 0,171 | 1 | −0,29 |
| a2-16 | kPD3 − puro | −0,00027 | [−0,00051; −0,00007] | 0,152 | 1 | −0,30 |
| a3-24 | PPDD − puro | −0,00014 | [−0,01252; 0,01485] | 0,700 | 1 | 0,08 |
| a3-24 | kPD3 − puro | 0,00179 | [−0,00703; 0,03093] | 0,516 | 1 | 0,14 |
| a4-32 | PPDD − puro | −0,00375 | [−0,01242; 0,00325] | 0,119 | 1 | −0,33 |
| a4-32 | kPD3 − puro | −0,00647 | [−0,01148; 0,01325] | 0,935 | 1 | −0,02 |
| b2-16 | PPDD − puro | 0,00011 | [−0,00074; 0,00032] | 0,984 | 1 | −0,01 |
| b2-16 | kPD3 − puro | −0,00037 | [−0,00161; 0,00032] | 0,146 | 1 | −0,31 |
| b3-24 | PPDD − puro | 0,00517 | [−0,00040; 0,00907] | 0,0497 | 0,597 | 0,41 |
| b3-24 | kPD3 − puro | −0,00161 | [−0,00615; 0,00359] | 0,371 | 1 | −0,19 |
| b4-32 | PPDD − puro | −0,00006 | [−0,00257; 0,00215] | 0,808 | 1 | −0,05 |
| b4-32 | kPD3 − puro | 0,00021 | [−0,00206; 0,00233] | 0,935 | 1 | 0,02 |

**Conclusão confirmatória:** com 120 s de CPU por execução, **nenhuma das 12 comparações rejeitou a hipótese nula após Holm**.
- O único p bruto abaixo de 0,05 (b3-24, PPDD − puro, p = 0,0497) vira 0,597 após Holm.
- Os tamanhos de efeito são pequenos (|r_rb| ≤ 0,41) e as medianas pareadas são da ordem de 10⁻³ a 10⁻⁴ de HV normalizado.
- Não detectar diferença **não é equivalência**: não foi feito teste de equivalência (TOST).
- O pareamento por semente é nominal, porque com orçamento por tempo as trajetórias divergem.

## Descritivo (não confirmatório)

Medianas por método, a 120 s:

| Instância | Candidatos registrados (puro / PPDD / kPD3) | Avaliações de rota k-PD (PPDD / kPD3) | HV primário (puro / PPDD / kPD3) | Melhor distância (puro / PPDD / kPD3) |
|---|---|---|---|---|
| a2-16 | 3612 / 4531 / 3876 | 12109 / 11970 | 0,0763 / 0,0762 / 0,0763 | 314,5 / 314,5 / 314,5 |
| a3-24 | 1536 / 1732 / 1598 | 3580 / 3600 | 0,1239 / 0,1358 / 0,1358 | 391,2 / 391,0 / 389,2 |
| a4-32 | 876 / 945 / 891 | 1932 / 1988 | 0,1696 / 0,1595 / 0,1680 | 585,2 / 587,1 / 583,9 |
| b2-16 | 3544 / 3632 / 3552 | 12296 / 11687 | 0,1265 / 0,1263 / 0,1259 | 326,4 / 326,4 / 327,4 |
| b3-24 | 1537 / 1621 / 1559 | 3752 / 3704 | 0,1292 / 0,1373 / 0,1247 | 410,1 / 409,6 / 410,5 |
| b4-32 | 812 / 822 / 804 | 1768 / 1700 | 0,1517 / 0,1499 / 0,1519 | 585,7 / 587,6 / 583,3 |

- **Gasto do tempo:** com o mesmo tempo, as variantes k-PD fazem cerca de 2 a 4 vezes mais avaliações no total (rotas k-PD mais candidatos), mas registram quase o mesmo número de candidatos viáveis. O tempo extra vai para rotas k-PD; as inviáveis são avaliadas e contadas, mas não entram no registro.
- **kPD3 − PPDD:** a mediana pareada de HV a 120 s ficou entre −0,0053 (b3-24) e +0,0056 (a4-32), sem teste.
- **Pontos fora da caixa:**
  - braço primário: nenhum ponto fora da caixa em nenhum corte;
  - braço de sensibilidade (20%), a 120 s, somado nas 30 sementes:
    - a4-32: 274 pontos (PPDD) e 92 (kPD3);
    - b4-32: 2 (PPDD) e 3 (kPD3);
    - zero nas demais combinações.
  - Esses pontos foram excluídos e contados, como manda a regra pré-declarada.

## Leitura para o artigo (proposta, sem decisão)

O registro atual do k-PD no artigo é descritivo, sem alegação de desempenho, e declara o custo de 11–29× o tempo do puro com orçamento por avaliações. Este experimento acrescenta o seguinte: **com o mesmo tempo de CPU (120 s), nem PPDD nem kPD3 mostraram diferença detectável de HV em relação ao NSGA-II puro nas 6 instâncias** (12 testes, Holm). Isso reforça manter o k-PD como componente sem ganho demonstrado. Levar ao artigo depende de decisão do autor.
