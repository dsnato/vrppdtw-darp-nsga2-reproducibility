# Resultado da campanha v4 (900 rodadas) — análise pré-declarada

Data: 6/12/2026. Situação: análise executada **uma única vez**, pelo script declarado antes dos dados. Este
documento resume os arquivos de resultado e não substitui a leitura deles. **Péricles ainda não revisou nem
aprovou nada disto.** Os hashes são locais e não equivalem a um pré-registro independente.

## Arquivos

- `resultado_campanha_v4/analise_20261206T210103.json`: execução única de
  `analisar_campanha_v4_20261205 --analisar`, com as secundárias, os hashes das entradas e o `primary_status`.
- `resultado_campanha_v4/primaria_20261206T210148.json`: os 12 contrastes primários e a sensibilidade.
  - **Lacuna de registro:** o script de análise chamou `run_secondary`, que executa a primária
    internamente mas devolve só o status dela. Os 12 contrastes foram calculados e não foram gravados.
  - **Correção:** `registrar_primaria_campanha_v4_20261206.py` relê os mesmos registros. Recusa se algum
    hash diferir do que ficou gravado na análise ou se a referência mudar. Em seguida, chama a mesma função
    determinística (`run_contrast_rule_flow`: Wilcoxon exato, Holm m = 12, sem números aleatórios) e confere
    se o status bate com o gravado.
  - Nenhuma escolha estatística foi feita nessa correção.
- Entradas: 5 sessões (`campanha_sessoes/bloco_001` … `bloco_005`) e o mestre `8a579bd8…`.
  Referência: `referencias_propostas_2x2_20261202.json` (sha `1c30e82f…`).

## Estado da grade

Foram registradas 900 de 900 células, e todas terminaram como complete na primeira tentativa. Não houve
repetição, inspeção nem célula declarada ausente, e os **12 contrastes são avaliáveis** (nenhum entrou com
p = 1 por perda). A sensibilidade (referência secundária) foi calculada em todas as linhas. O campo
`robustness` vem como `requires_human_review` por desenho: a leitura da robustez cabe a uma pessoa.

## Primária: restrição − Pareto, por instância e dimensão

A métrica é o HV na referência primária; quanto maior, melhor. Diferença positiva = restrição melhor.
O teste é Wilcoxon pareado exato com n = 30 sementes, e o Holm cobre a família de 12 (α = 0,05).
O IC é o bootstrap percentil pareado de 95% (10.000 reamostragens, seed 31999) e é **descritivo**.

| Instância | Dim | Mediana dif. | IC95 bootstrap | W+ / W− | p bruto | p Holm | Rejeita | r (rank-biserial) | sinais +/− |
|---|---|---|---|---|---|---|---|---|---|
| a2-16 | 2D | +0,00052 | [−0,00004; +0,00096] | 322/143 | 0,0667 | 0,381 | não | +0,385 | 20/10 |
| a2-16 | 5D | +0,00047 | [+0,00012; +0,00085] | 323/142 | 0,0636 | 0,381 | não | +0,389 | 21/9 |
| a3-24 | 2D | −0,00548 | [−0,02518; +0,00487] | 189/276 | 0,382 | 1 | não | −0,187 | 13/17 |
| a3-24 | 5D | −0,00400 | [−0,02099; +0,00092] | 193/272 | 0,428 | 1 | não | −0,170 | 11/19 |
| a4-32 | 2D | −0,02016 | [−0,02811; +0,00050] | 128/337 | 0,0310 | 0,217 | não | −0,449 | 10/20 |
| **a4-32** | **5D** | −0,02303 | [−0,05433; −0,01015] | 49/416 | 0,0000497 | **0,00055** | **sim (Pareto melhor)** | −0,789 | 5/25 |
| **b2-16** | **2D** | +0,00383 | [+0,00203; +0,00468] | 423/42 | 0,0000208 | **0,00025** | **sim (restrição melhor)** | +0,819 | 26/4 |
| **b2-16** | **5D** | +0,00107 | [+0,00043; +0,00221] | 377/88 | 0,00219 | **0,0197** | **sim (restrição melhor)** | +0,622 | 21/9 |
| b3-24 | 2D | −0,00053 | [−0,00936; +0,00313] | 190/275 | 0,393 | 1 | não | −0,183 | 13/17 |
| **b3-24** | **5D** | −0,02283 | [−0,03123; −0,00640] | 68/397 | 0,00038 | **0,0038** | **sim (Pareto melhor)** | −0,708 | 7/23 |
| b4-32 | 2D | −0,00197 | [−0,00426; +0,00254] | 181/284 | 0,299 | 1 | não | −0,222 | 13/17 |
| b4-32 | 5D | +0,00204 | [+0,00012; +0,00331] | 353/112 | 0,0121 | 0,0964 | não | +0,518 | 20/10 |

**Leitura factual:**
- **Rejeições após Holm (4 de 12):**
  - a restrição tem HV maior em b2-16 2D e em b2-16 5D;
  - Pareto tem HV maior em a4-32 5D e em b3-24 5D.
- **Sem rejeição (8 de 12).** Não rejeitar não demonstra equivalência.
- **Direção não uniforme:** o sinal do efeito muda entre instâncias e dimensões. Os dados não sustentam a
  afirmação de que uma regra de dominância seja melhor em geral.
- **ICs que excluem zero sem rejeição no Holm:** a2-16 5D e b4-32 5D. São descritivos e não mudam a decisão.
- As diferenças medianas são pequenas em valor absoluto de HV (até ≈ 0,023). Este documento não avalia a
  relevância prática dessas diferenças.

**Sensibilidade (referência secundária):** as 4 rejeições e as 8 não rejeições são as mesmas da primária.
Os p de Holm na sensibilidade são 0,00062, 0,000072, 0,045 e 0,0046. Na a2-16 5D, o p bruto cai para 0,045,
mas o Holm fica em 0,28.

## Secundária: interação dimensão × dominância por instância

É a diferença (5D restrição − Pareto) − (2D restrição − Pareto), testada por Wilcoxon exato com Holm próprio
sobre as 6 instâncias. É uma análise secundária e não altera a primária.

| Instância | Mediana | IC95 bootstrap | p bruto | p Holm (m = 6) | Rejeita |
|---|---|---|---|---|---|
| a2-16 | −0,00015 | [−0,00049; +0,00052] | 0,824 | 1 | não |
| a3-24 | −0,00906 | [−0,03320; +0,02576] | 0,903 | 1 | não |
| a4-32 | −0,02054 | [−0,03441; +0,00101] | 0,0155 | 0,0618 | não |
| b2-16 | −0,00315 | [−0,00499; +0,00042] | 0,0310 | 0,0930 | não |
| **b3-24** | −0,01505 | [−0,02571; −0,00696] | 0,00256 | **0,0154** | **sim** |
| **b4-32** | +0,00416 | [+0,00149; +0,00613] | 0,00871 | **0,0435** | **sim** |

O efeito da regra de dominância muda com a dimensão em b3-24 e b4-32, em sentidos opostos. Nas outras quatro
instâncias não há evidência de interação.

## Busca aleatória (descritiva)

O arquivo de análise traz mediana, quartis, mínimo e máximo do HV de cada método por instância. Não há teste
contra os métodos fatoriais, como foi declarado.
- **A aleatória teve a menor mediana** em a4-32 (0,140), b3-24 (0,119) e b4-32 (0,151).
- **A aleatória teve a maior mediana** em a2-16 (0,0761, contra 0,0749 a 0,0760 dos fatoriais).
- **Foi a segunda maior** em a3-24 e em b2-16.
- Isso sugere que, nas instâncias menores, o orçamento de 1.000 avaliações separa pouco os métodos.
  É uma observação a discutir, não um teste.

Isso é descrição, não inferência.

## Limitações

- Os 12 resultados vêm de um desenho pré-declarado com hashes locais, não de um pré-registro independente.
- **Lacuna de registro:** a primária foi gravada numa segunda chamada da mesma função determinística, sobre
  as mesmas entradas conferidas por hash. Isso está declarado acima.
- **Parâmetros:** são operacionais (pop 20, 100 gerações, orçamento de 1.000), não ótimos comprovados.
- **Escopo:** 6 instâncias de Cordeau. Os resultados não se generalizam além delas sem novos dados.
- **Tempo:** a parede máxima por rodada foi 198,2 s, no bloco 5. Tempo e contadores iguais não provam custo
  igual.
- Nada disto foi revisado ou aprovado pelo Péricles.
