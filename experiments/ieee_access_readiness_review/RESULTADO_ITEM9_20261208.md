# Item 9 de Péricles: resultado das curvas de orçamento (8/12/2026)

## 1. O que foi rodado

- **Protocolo congelado antes dos dados:** `PROTOCOLO_CONGELADO_ITEM9_20261207.json`, SHA-256 `2edb10ffc4a85e59bcca0847864600ee77d6e56984c07a691ba359796bc2008a`.
  - São hashes locais de 20 arquivos, não um pré-registro independente.
  - As decisões foram do autor ("Sim, prossiga"), **não são aprovação de Péricles**.
- **Grade:**
  - 6 instâncias de Cordeau;
  - 2 métodos: NSGA-II 2D com restrições (configuração do artigo) e `heuristic_sampling` (item 10);
  - sementes 40001–40030, novas e independentes da v4 e do item 10;
  - teto de 10.000 avaliações;
  - 360 execuções, todas completas (`evaluation_budget_reached`), somando 205 h de processamento, com 14 processos em paralelo.
- **Interrupção:** em 7/12 a máquina desligou sozinha. Ficaram 67 execuções completas, que foram mantidas, e 13 sem resultado, que foram movidas para `campanha_item9_interrompidas_20261207/` e refeitas com as mesmas sementes. O manifesto está em `manifesto_interrupcao_1.json`.
- **Análise:**
  - `analisar_item9_20261207.py --analisar`, escrita antes dos dados e rodada uma única vez;
  - o lançador conferiu os hashes de novo imediatamente antes;
  - saída em `resultado_item9/analise_20261208T081349.json`, SHA-256 `e132edb988bbe392f0157e6e0fdeaef9a0e893d997005040dfe95ca91d92d588`;
  - os dados brutos (97 MB) não são versionados; os hashes deles estão em `resultado_item9/sha256_campanha_item9.txt` (720 arquivos).
- **Regra de HV:** pontos fora da caixa de referência seriam excluídos e contados. **Nenhum ponto ficou fora** em nenhuma execução nem em nenhum corte, então o HV é o mesmo que a regra da v4 daria.

## 2. Família pré-declarada: HV primário em 10.000 avaliações

- O teste é o Wilcoxon pareado exato bilateral, com Holm sobre os 6 testes (α = 0,05).
- A diferença é NSGA-II menos amostragem: **positiva favorece o NSGA-II**.

| Instância | Mediana NSGA-II | Mediana amostragem | Mediana da diferença (IC bootstrap 95%, descritivo) | p exato | p Holm | Rank-biserial | Leitura |
|---|---|---|---|---|---|---|---|
| a2-16 | 0,0772 | 0,0773 | −0,0001 (−0,0003; −0,0000) | 0,019 | 0,056 | −0,49 | sem diferença após Holm |
| a3-24 | 0,1902 | 0,1910 | −0,0032 (−0,0119; +0,0030) | 0,15 | 0,30 | −0,30 | sem diferença detectada |
| a4-32 | 0,1609 | 0,2112 | −0,0514 (−0,0541; −0,0410) | 1,9×10⁻⁸ | 1,1×10⁻⁷ | −0,98 | **amostragem melhor** |
| b2-16 | 0,1281 | 0,1281 | +0,0000 (−0,0009; +0,0006) | 0,97 | 0,97 | −0,01 | sem diferença detectada |
| b3-24 | 0,1359 | 0,1641 | −0,0265 (−0,0340; −0,0112) | 3,9×10⁻⁷ | 1,5×10⁻⁶ | −0,93 | **amostragem melhor** |
| b4-32 | 0,1645 | 0,1562 | +0,0079 (+0,0070; +0,0097) | 6,1×10⁻⁸ | 3,1×10⁻⁷ | +0,96 | **NSGA-II melhor** |

**Resultado:** com 10.000 avaliações, dez vezes o orçamento do artigo, o NSGA-II 2D com restrições ficou:

- **abaixo** da amostragem repetida da sua inicialização heurística em a4-32 e b3-24;
- **acima** em b4-32;
- sem diferença detectada em a2-16, a3-24 e b2-16. Pelo item 13, isso **não** é equivalência; não houve TOST.

A hipótese de que a vantagem do NSGA-II apareceria com mais orçamento **não** é sustentada de forma geral. O resultado é relatado como saiu.

## 3. Curvas (descritivo, sem teste)

Mediana do HV primário, NSGA-II / amostragem, e mediana da diferença pareada:

| Instância | 1.000 | 2.000 | 5.000 | 10.000 |
|---|---|---|---|---|
| a2-16 | 0,0751 / 0,0750 (−0,0000) | 0,0758 / 0,0760 (−0,0005) | 0,0767 / 0,0770 (−0,0002) | 0,0772 / 0,0773 (−0,0001) |
| a3-24 | 0,1311 / 0,1538 (−0,0230) | 0,1429 / 0,1638 (−0,0217) | 0,1823 / 0,1878 (−0,0076) | 0,1902 / 0,1910 (−0,0032) |
| a4-32 | 0,1522 / 0,1892 (−0,0352) | 0,1535 / 0,1997 (−0,0357) | 0,1586 / 0,2096 (−0,0470) | 0,1609 / 0,2112 (−0,0514) |
| b2-16 | 0,1254 / 0,1245 (+0,0005) | 0,1259 / 0,1253 (+0,0003) | 0,1262 / 0,1262 (−0,0003) | 0,1281 / 0,1281 (+0,0000) |
| b3-24 | 0,1306 / 0,1566 (−0,0104) | 0,1322 / 0,1580 (−0,0112) | 0,1338 / 0,1619 (−0,0262) | 0,1359 / 0,1641 (−0,0265) |
| b4-32 | 0,1543 / 0,1487 (+0,0056) | 0,1584 / 0,1510 (+0,0067) | 0,1627 / 0,1543 (+0,0078) | 0,1645 / 0,1562 (+0,0079) |

Observações descritivas, **sem teste**:

- **a3-24:** a diferença encolhe de −0,023 para −0,003 ao longo do orçamento. É a única instância em que o NSGA-II se aproxima da amostragem.
- **a4-32 e b3-24:** a diferença **aumenta** contra o NSGA-II com mais orçamento.
- **b4-32:** a vantagem do NSGA-II se mantém e cresce pouco.
- **Ponto de 1.000 avaliações:** com sementes novas, a direção das diferenças repete a do item 10, que tinha a amostragem melhor em a3-24, a4-32 e b3-24 e o NSGA-II melhor em b4-32. Isso é uma replicação descritiva, sem teste.
- **Braço de sensibilidade (20%) em 10.000:** mesmas direções (a4-32 −0,037, b3-24 −0,019, b4-32 +0,006, a3-24 −0,004).

## 4. Limites

- O pareamento por semente é nominal.
- A equivalência por truncamento foi verificada em 2 casos, não provada.
- Os tempos dos cortes intermediários não correspondem a execuções independentes.
- Só se testou 10.000 avaliações; orçamentos maiores não foram examinados.
- Só foram comparados 2 métodos; 5D Pareto e random ficaram fora.
- O NSGA-II usa a configuração da v4, sem ajuste para orçamentos maiores, como população e taxas. Uma configuração ajustada poderia se comportar de outro modo, mas isso seria outro experimento.

## 5. Implicação para o artigo (para decisão do autor; nada foi alterado no texto)

- O resultado reforça a leitura do item 10: no orçamento do artigo e também com 10 vezes mais avaliações, a busca evolutiva não supera de forma geral a amostragem da inicialização heurística.
- A frase das limitações que diz "orçamentos maiores exigem protocolo novo" pode ser substituída pelo resultado deste item.
- Uma subseção curta com a tabela da §2 e as curvas da §3 (ou uma figura) caberia na mesma seção do item 10.
