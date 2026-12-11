# Item 10 de Péricles: resultado da campanha `heuristic_sampling` (7/12/2026)

## 1. O que foi rodado

- **Protocolo congelado antes dos dados:** `PROTOCOLO_CONGELADO_ITEM10_20261207.json`, SHA-256 `47e8f54d42b62734980f9af44107b27ae17a8659b2545c2ac24ef2709db4058f`. O lançador conferiu os hashes de 25 arquivos antes de cada execução. São hashes locais, não um pré-registro independente.
- **Autorização:** a campanha foi iniciada com o "Pode rodar" do autor. A decisão de análise (B) foi do agente, por delegação do autor; **não é aprovação de Péricles**.
- **Grade:**
  - 6 instâncias de Cordeau: a2-16, a3-24, a4-32, b2-16, b3-24 e b4-32;
  - sementes 30001–30030;
  - 180 execuções, todas completas (`evaluation_budget_reached`, 1.000 avaliações);
  - 3,97 h de soma dos tempos por execução.
- **Baseline `heuristic_sampling`:**
  - sorteia repetidamente pela mesma regra de inicialização heurística do NSGA-II (mesmas 6 estratégias, mutação com p = 0,35);
  - usa o mesmo solver, decoder, cache e teto de 1.000 avaliações;
  - não tem evolução.
- **Análise:**
  - feita uma única vez com `analisar_item10_20261207.py --analisar`, escrito antes dos dados;
  - saída em `resultado_item10/analise_20261207T025421.json`, SHA-256 `8ad4f3bb718acc9343e9cfe2296dabae3de80befab159bda756c55ecb81fce80`;
  - os sidecars brutos (`neutral_evaluated.json`, 165 MB) não são versionados; os hashes deles estão em `resultado_item10/sha256_sidecars_campanha_item10.txt`.

## 2. Família pré-declarada: 2D com restrições (NSGA-II, v4) contra `heuristic_sampling`

- Usa o HV primário (referência de 50%), em que maior é melhor.
- O teste é o Wilcoxon pareado exato bilateral, com Holm sobre os 6 testes (α = 0,05).
- A diferença é NSGA-II menos baseline: **positiva favorece o NSGA-II**.

| Instância | Mediana NSGA-II 2D-restr. | Mediana heuristic_sampling | Mediana da diferença (IC bootstrap 95%, descritivo) | p exato | p Holm | Rank-biserial | Leitura |
|---|---|---|---|---|---|---|---|
| a2-16 | 0,0751 | 0,0751 | +0,0002 (−0,0003; +0,0006) | 0,598 | 1,000 | +0,11 | sem diferença detectada |
| a3-24 | 0,1238 | 0,1566 | −0,0261 (−0,0382; −0,0036) | 0,00095 | 0,0038 | −0,66 | **baseline melhor** |
| a4-32 | 0,1633 | 0,1950 | −0,0293 (−0,0361; −0,0148) | 0,000016 | 0,000096 | −0,83 | **baseline melhor** |
| b2-16 | 0,1236 | 0,1234 | −0,0000 (−0,0015; +0,0009) | 1,000 | 1,000 | +0,00 | sem diferença detectada |
| b3-24 | 0,1281 | 0,1326 | −0,0121 (−0,0170; −0,0041) | 0,0019 | 0,0056 | −0,63 | **baseline melhor** |
| b4-32 | 0,1517 | 0,1480 | +0,0033 (+0,0013; +0,0064) | 0,00019 | 0,00094 | +0,74 | **NSGA-II melhor** |

**Resultado:** com o mesmo orçamento de 1.000 avaliações, o candidato do artigo (NSGA-II, 2 objetivos, dominância com restrições) ficou:

- **abaixo** da amostragem repetida da sua própria inicialização heurística em 3 instâncias (a3-24, a4-32, b3-24);
- **acima** em 1 (b4-32);
- sem diferença detectada em 2 (a2-16 e b2-16). Pelo item 13, isso **não** é evidência de equivalência; não foi aplicado TOST.

O resultado é desfavorável ao candidato e é relatado como saiu.

## 3. Descritivo (fora da família, sem teste)

Mediana do HV primário (Q1–Q3) de todos os métodos. Os métodos da v4 vêm da campanha v4, com as mesmas sementes.

| Instância | 2D restr. | 2D Pareto | 5D restr. | 5D Pareto | random | heuristic_sampling |
|---|---|---|---|---|---|---|
| a2-16 | 0,0751 | 0,0749 | 0,0760 | 0,0754 | 0,0761 | 0,0751 |
| a3-24 | 0,1238 | 0,1367 | 0,1659 | 0,1850 | 0,1725 | 0,1566 |
| a4-32 | 0,1633 | 0,1835 | 0,1828 | 0,2153 | 0,1396 | 0,1950 |
| b2-16 | 0,1236 | 0,1200 | 0,1255 | 0,1247 | 0,1251 | 0,1234 |
| b3-24 | 0,1281 | 0,1292 | 0,1312 | 0,1591 | 0,1193 | 0,1326 |
| b4-32 | 0,1517 | 0,1526 | 0,1562 | 0,1548 | 0,1512 | 0,1480 |

Observações descritivas, **sem teste e sem valor confirmatório**:
- Nas mesmas 3 instâncias, a mediana de `heuristic_sampling` ficou acima das duas células 2D e abaixo da 5D Pareto.
- `heuristic_sampling` ficou acima da busca aleatória em a4-32 e b3-24 e abaixo em a2-16, a3-24, b2-16 e b4-32.
- O braço de sensibilidade (referência de 20%) acompanha a mesma ordem das medianas; os valores estão no JSON.
- As comparações com 5D Pareto e com random não foram declaradas; qualquer teste agora seria post hoc.

## 4. Limites

- O pareamento por semente é nominal: a mesma semente não gera o mesmo fluxo aleatório em métodos diferentes.
- O baseline gera candidatos diretamente da regra de inicialização, que já é forte nesse decoder.
- Com 1.000 avaliações, o NSGA-II 2D com restrições tem pouca evolução: com população 20, cada geração avalia até 40 descendentes, e as execuções da v4 registraram de 26 a 35 gerações (corrigido em 7/12; antes dizia "cerca de 50"). O resultado vale para esse orçamento; outros orçamentos são o item 9 (curvas de orçamento), ainda não executado.
- O HV é calculado sobre todos os pontos viáveis distintos avaliados, igual à v4.

## 5. Implicação para o artigo (para decisão do autor; nada foi alterado no texto)

O artigo não pode afirmar que o NSGA-II 2D com restrições supera uma linha de base simples com o mesmo orçamento. Nas instâncias a3-24, a4-32 e b3-24, a evidência pré-declarada mostra o contrário.

Caminhos possíveis:
- (a) reportar o resultado como limitação e discutir o papel da inicialização heurística;
- (b) reenquadrar a contribuição no decoder e na inicialização, e não na busca evolutiva;
- (c) depois do item 9, mostrar se a vantagem do NSGA-II aparece com orçamentos maiores, o que exige um novo protocolo declarado antes dos dados.

A escolha é do autor, com Péricles.
