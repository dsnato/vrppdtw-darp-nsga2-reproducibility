# Resultado do item 16 — NSGA-II 3D e NSGA-III 3D (9/12/2026)

## Proveniência

- **Protocolo:** congelado em `PROTOCOLO_CONGELADO_ITEM16_20261208.json` (SHA-256 `e5c9e5882866bf277acaa30bd20a8dced08bb0ce27f6fcea1461813aab5ac78b`).
  - As 5 recomendações de `PROTOCOLO_PROPOSTO_ITEM16_20261208.md` foram aceitas pelo autor sem ajuste. É uma decisão do autor, não uma aprovação de Péricles.
- **Campanha:** autorizada pelo autor ("Pode rodar"), com retomadas também autorizadas por ele ("Pode mover e relançar"; "pode executar").
  - **8/12, 21:01:** início.
  - **9/12, ~00:11:** o Windows desligou de forma inesperada (eventos Kernel-Power 41 e 6008). Nesse momento havia 364 execuções completas e 5 em andamento, que ficaram incompletas. Essas 5 foram movidas, sem apagar, para `campanha_item16_20261208/_interrompidas_20261209/`.
  - **9/12, 06:41 a 07:25:** retomada fora da sessão do agente, com as 176 execuções restantes.
  - **Execução corrompida:** a b4-32 / NSGA-III / 42021, terminada às 00:11:24, segundos antes da queda, ficou com os arquivos cheios de bytes zero. Foi detectada porque a análise parou ao lê-la, sem calcular nenhuma estatística. Foi movida para `_corrompidas_20261209/` e refeita às 14:57 com o mesmo protocolo.
  - Cada execução depende só da semente e para em 1000 avaliações; refazê-las não muda o resultado, só o tempo de parede, que é descritivo.
  - **Total:** 540/540 execuções, todas com orçamento atingido e hash da curva conferido; 75 510 s de CPU somados.
  - Execuções por núcleo rápido: 85, 95, 87, 90, 84 e 99 (CPUs 0, 2, 4, 6, 8, 10).
- **Dados:** `campanha_item16_20261208/` (37 MB, não versionada).
  - Hashes em `resultado_item16/sha256_campanha_item16.txt`: 2160 arquivos, sem as subpastas `_interrompidas` e `_corrompidas` e sem `_logs`.
  - Logs: `campanha_item16_stdout.log`, `campanha_item16_stdout_retomada_20261209.log` e `campanha_item16_stdout_refazer_20261209.log`.
- **Análise pré-declarada:** `analisar_item16_20261208 --analisar`.
  - A primeira invocação parou na leitura do arquivo corrompido, sem calcular nada e sem gravar nada.
  - A única análise completa é `resultado_item16/analise_20261209T175900.json`, SHA-256 `222cf359049f28b1289ee943ba25d478e17d1d15eb6068255ba15cbe28bcccf2`. Não reexecutar.

## Desenho (resumo)

- **Grade:** 6 instâncias de Cordeau (a2-16, a3-24, a4-32, b2-16, b3-24, b4-32) × 3 métodos × sementes 42001–42030, com 1000 avaliações cada.
- **Métodos:** todos usam o mesmo laço da configuração do artigo, com dominância por restrições.
  - **2D:** NSGA-II com distância e inconveniência (o método do artigo).
  - **3D:** NSGA-II com distância, inconveniência e espera.
  - **NSGA-III 3D:** os mesmos 3 objetivos; troca só a seleção da frente dividida, por nicho com 15 direções de Das-Dennis, e o torneio, por torneio com restrições.
- **Métrica primária:** HV 3D normalizado (distância, tempo total, espera) dos pontos viáveis distintos avaliados, com a caixa fixa do braço primário (50%). Pontos fora da caixa são excluídos e contados.
- **Família confirmatória:** 12 testes de Wilcoxon pareados exatos (3D − 2D e NSGA-III − 3D em cada instância), com Holm só dentro dos 12 e α = 0,05. Diferença positiva favorece o método da esquerda.
- **Ressalva pré-declarada:** as formulações 3D otimizam diretamente 2 dos 3 eixos do HV (distância e espera); o 2D otimiza só um. O HV favorece o 3D por construção.

## Resultado confirmatório (braço primário, 1000 avaliações)

| Instância | Comparação | Mediana pareada de ΔHV | IC 95% bootstrap (descritivo) | p | p Holm | r_rb |
|---|---|---:|---|---:|---:|---:|
| a2-16 | 3D − 2D | 0,00036 | [0,00014; 0,00097] | 0,0013 | **0,015** | 0,65 |
| a2-16 | NSGA-III − 3D | 0,00036 | [−0,00008; 0,00084] | 0,205 | 1 | 0,27 |
| a3-24 | 3D − 2D | 0,00854 | [−0,00529; 0,03482] | 0,052 | 0,470 | 0,41 |
| a3-24 | NSGA-III − 3D | 0,01575 | [−0,01184; 0,03273] | 0,100 | 0,644 | 0,35 |
| a4-32 | 3D − 2D | 0,01587 | [0,00428; 0,02004] | 0,00007 | **0,0008** | 0,78 |
| a4-32 | NSGA-III − 3D | 0,00577 | [−0,00394; 0,01099] | 0,092 | 0,644 | 0,35 |
| b2-16 | 3D − 2D | 0,00039 | [−0,00033; 0,00168] | 0,309 | 1 | 0,22 |
| b2-16 | NSGA-III − 3D | −0,00029 | [−0,00125; 0,00180] | 0,641 | 1 | 0,10 |
| b3-24 | 3D − 2D | 0,00626 | [0,00215; 0,01398] | 0,0035 | **0,035** | 0,60 |
| b3-24 | NSGA-III − 3D | −0,00151 | [−0,00695; 0,00261] | 0,416 | 1 | −0,17 |
| b4-32 | 3D − 2D | 0,00021 | [−0,00129; 0,00222] | 0,598 | 1 | 0,11 |
| b4-32 | NSGA-III − 3D | 0,00197 | [−0,00061; 0,00481] | 0,052 | 0,470 | 0,41 |

**Leitura:**
- **3D − 2D:** o NSGA-II 3D teve HV maior que o 2D em a2-16, a4-32 e b3-24 após Holm. Não houve diferença detectada em a3-24, b2-16 e b4-32.
  - Pela ressalva pré-declarada, isso **não** mostra que a formulação 3D é melhor de modo geral. Mostra que, ao otimizar também a espera, o método cobre melhor um HV que inclui a espera como eixo.
  - Em a2-16 a diferença mediana é pequena em termos absolutos (0,00036 de HV).
- **NSGA-III − 3D:** nenhuma diferença foi detectada em nenhuma das 6 instâncias. Não significância não é equivalência (sem TOST).

## Descritivo (sem teste)

HV primário: mediana [Q1; Q3] sobre 30 sementes. Os demais valores são medianas.

| Instância | Método | HV primário | HV 20% | Melhor distância | Candidatos viáveis | Pontos distintos | Tempo de parede (s) |
|---|---|---|---:|---:|---:|---:|---:|
| a2-16 | 2D | 0,0750 [0,0744; 0,0754] | 0,0198 | 316,0 | 920 | 318 | 71 |
| a2-16 | 3D | 0,0755 [0,0750; 0,0761] | 0,0202 | 317,4 | 882 | 398 | 68 |
| a2-16 | NSGA-III | 0,0759 [0,0754; 0,0763] | 0,0203 | 316,0 | 885 | 505 | 70 |
| a3-24 | 2D | 0,1346 [0,1131; 0,1609] | 0,0553 | 393,1 | 954 | 663 | 166 |
| a3-24 | 3D | 0,1633 [0,1416; 0,1822] | 0,0733 | 396,4 | 954 | 751 | 168 |
| a3-24 | NSGA-III | 0,1724 [0,1530; 0,1888] | 0,0819 | 398,9 | 950 | 798 | 170 |
| a4-32 | 2D | 0,1731 [0,1503; 0,1856] | 0,0826 | 585,1 | 539 | 355 | 290 |
| a4-32 | 3D | 0,1847 [0,1627; 0,2051] | 0,0915 | 583,9 | 564 | 444 | 282 |
| a4-32 | NSGA-III | 0,1975 [0,1627; 0,2124] | 0,0998 | 590,0 | 585 | 482 | 294 |
| b2-16 | 2D | 0,1251 [0,1232; 0,1259] | 0,0495 | 327,8 | 556 | 140 | 67 |
| b2-16 | 3D | 0,1251 [0,1229; 0,1261] | 0,0494 | 328,7 | 538 | 160 | 67 |
| b2-16 | NSGA-III | 0,1255 [0,1237; 0,1262] | 0,0498 | 328,2 | 534 | 178 | 71 |
| b3-24 | 2D | 0,1266 [0,1222; 0,1488] | 0,0500 | 411,3 | 566 | 302 | 155 |
| b3-24 | 3D | 0,1406 [0,1243; 0,1629] | 0,0597 | 413,0 | 575 | 360 | 157 |
| b3-24 | NSGA-III | 0,1373 [0,1232; 0,1609] | 0,0577 | 413,1 | 516 | 351 | 163 |
| b4-32 | 2D | 0,1532 [0,1511; 0,1555] | 0,0677 | 581,8 | 856 | 652 | 301 |
| b4-32 | 3D | 0,1534 [0,1519; 0,1565] | 0,0685 | 585,5 | 810 | 692 | 309 |
| b4-32 | NSGA-III | 0,1563 [0,1536; 0,1580] | 0,0707 | 583,8 | 822 | 705 | 321 |

- **Pontos fora da caixa:** nenhum, nos dois braços, em nenhum método.
- **NSGA-III − 2D**, mediana pareada do HV primário, sem teste porque não está na família: a2-16 0,00087; a3-24 0,03261; a4-32 0,01949; b2-16 0,00103; b3-24 0,00801; b4-32 0,00363.
- **Nicho do NSGA-III:** a mediana de chamadas em frente viável ficou entre 23 e 26 por execução. Em frente inviável, a mediana foi 0, exceto em b2-16 (2) e b3-24 (1).
- **Melhor distância:** as medianas ficaram próximas entre os métodos (diferenças de até cerca de 6 unidades, em a3-24 e a4-32). A melhor distância não foi testada.
- **Custo:** o tempo de parede é parecido entre os três métodos. Na mediana, o NSGA-III foi de 1% a 6% mais lento que o NSGA-II 3D.

## O que este resultado permite e não permite dizer

- **Permite:**
  - sob o mesmo laço e orçamento, a formulação 3D com espera teve HV 3D maior que a 2D em 3 das 6 instâncias, com a ressalva de construção;
  - trocar o NSGA-II 3D pelo NSGA-III 3D (nicho por direções de referência) não produziu diferença detectada de HV em nenhuma das 6 instâncias.
- **Não permite:**
  - afirmar que o 3D é superior ao 2D independentemente da métrica;
  - afirmar equivalência entre NSGA-III e NSGA-II;
  - generalizar para 4 ou mais objetivos, para outros orçamentos ou para outras instâncias;
  - afirmar algo sobre o NSGA-III contra o 2D, que é só descritivo.
- **Não pré-declarado e não feito:** uma comparação no espaço dos 2 objetivos do artigo (HV em distância e inconveniência), que corrigiria o viés de construção, não fez parte do protocolo.
  - Ela também não pode ser feita com estes dados: os pontos registrados em `curve_points.json` guardam só distância, tempo total e espera, sem a inconveniência.
  - Exigiria novas execuções e seria exploratória.
