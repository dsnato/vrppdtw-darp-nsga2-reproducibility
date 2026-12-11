# Item 17: resultado (10/12/2026)

**Origem:** item 17 de Péricles, comparação com um método externo. O autor escolheu, em 8/12, um ALNS inspirado em Ropke e Pisinger (2006).

**Protocolo:** `PROTOCOLO_CONGELADO_ITEM17_20261210.json`, SHA `69c23989347599a790fb0f7005a143280116bb127349a157481bf1c277c85bd5`.
- É um congelamento com hashes locais, não um pré-registro independente.
- O desenho foi aceito pelo autor, não aprovado por Péricles.

**Análise:** rodada uma única vez em 10/12, gerando `resultado_item17/analise_20261210T191134.json` (SHA `b726bb8aa8d603b0c82ee2751811acb49b05163b39c04355157b8020772848ff`). **Não reexecutar.**

## Execução

- **Período:** 10/12, das 15:47 às 16:11 (0,39 h), sem falhas.
- **Autorização:** do autor ("Sim, os dois").
- **Incidente sem efeito:** uma primeira tentativa, às 15:47:18, parou antes de executar qualquer coisa porque o caminho do protocolo estava errado no `.cmd` (não achou o arquivo). Corrigi o caminho e relancei.
- **Completude:** 360/360 execuções:
  - ALNS principal, resfriamento "scaled": 180;
  - braço de sensibilidade, resfriamento "paper": 180.
  - São 6 instâncias, sementes 42001–42030 e 1000 avaliações em cada execução.
- **Integridade:**
  - 1080 arquivos, nenhum vazio nem preenchido com zeros;
  - 360 `result.json` legíveis;
  - hashes em `resultado_item17/sha256_campanha_item17.txt`.
- **Dados do NSGA-II:** vêm da campanha do item 16 (`factorial_2d_constraint`, mesmas sementes). Os bytes conferiram com `resultado_item16/sha256_campanha_item16.txt`.
- **Problemas registrados pela análise:** nenhum. Todas as 180 soluções do ALNS principal passaram no validador independente, com a distância recalculada.

## Resultado primário

**Métrica:** melhor distância viável em 1000 avaliações; menor é melhor.

**Teste:** Wilcoxon pareado exato bilateral, com Holm sobre as 6 instâncias (α = 0,05). A diferença é ALNS menos NSGA-II; valores negativos favorecem o ALNS.

| Instância | ALNS (mediana) | NSGA-II (mediana) | Diferença mediana [IC 95% bootstrap] | Vitórias do ALNS | r_rb | p Holm | Gap ao BKS: ALNS / NSGA-II |
|---|---|---|---|---|---|---|---|
| a2-16 | 295,19 | 316,03 | −20,83 [−22,00; −20,49] | 30/30 | −1,00 | 1,1e-8 | 0,32% / 7,40% |
| a3-24 | 344,83 | 393,09 | −46,42 [−49,25; −43,21] | 30/30 | −1,00 | 1,1e-8 | 0,00% / 14,00% |
| a4-32 | 487,34 | 585,11 | −97,77 [−102,19; −92,42] | 30/30 | −1,00 | 1,1e-8 | 0,38% / 20,52% |
| b2-16 | 309,41 | 327,83 | −18,42 [−20,34; −18,00] | 30/30 | −1,00 | 1,1e-8 | 0,00% / 5,95% |
| b3-24 | 395,05 | 411,32 | −16,26 [−18,29; −13,34] | 30/30 | −1,00 | 1,1e-8 | 0,14% / 4,26% |
| b4-32 | 505,94 | 581,82 | −80,20 [−82,51; −70,29] | 30/30 | −1,00 | 1,1e-8 | 2,25% / 17,58% |

**Valor-p.** Em todas as instâncias o ALNS venceu nas 30 sementes, sem empates. O p exato é o mínimo possível com n = 30, 2/2³⁰ ≈ 1,9e-9, e o Holm sobre 6 o leva a 1,1e-8.

**Gap ao BKS.** É o da Tabela `tab:cordeau-bks` do artigo, que dá o BKS com 2 casas. Por isso o ALNS chega a ficar 0,0007% abaixo dele em a2-16 (294,248 contra 294,25), um efeito do arredondamento.

## Descritivos

- **Tempo do ALNS (mediana de CPU):** 4,1 s em a2-16, 6,9 s em b2-16, 12,4 s em b3-24, 17,3 s em a3-24, 22,2 s em b4-32 e 28,2 s em a4-32. O tempo de parede é parecido. O tempo do NSGA-II não entra nesta análise.
- **Sensibilidade, resfriamento "paper" (só descritiva, não testada):**
  - todas as execuções têm solução viável válida;
  - a diferença mediana em relação ao ALNS principal fica entre −0,03 e +0,0003, ou seja, praticamente nula;
  - em relação ao NSGA-II, vai de −16 a −96, mesma direção do braço principal.

## Leitura

1. **Em distância, o ALNS foi melhor que o NSGA-II 2D do artigo em todas as 6 instâncias e em todas as 180 sementes pareadas, com o mesmo número de avaliações.** Ficou a no máximo 2,25% do BKS (mediana); o NSGA-II ficou de 4,3% a 20,5% acima dele.
2. **Isto era esperado e foi declarado antes dos dados.** O ALNS é mono-objetivo e otimiza só a distância, enquanto o NSGA-II distribui o esforço numa frente de distância e inconveniência. A comparação não mede a qualidade da frente.
3. Mesmo assim, o resultado é forte. Junto com os itens 10, 15 e 18, indica que, como otimizador de distância, a configuração do artigo fica bem atrás de uma heurística especializada do estado da arte.
4. **Limitações:**
   - **A unidade de avaliação não é idêntica entre os métodos.** No ALNS, uma avaliação é uma solução completa após destruição e reparo; as sondagens internas de inserção não contam. No NSGA-II, é uma decodificação completa de um cromossomo.
   - **A implementação é inspirada em Ropke e Pisinger (2006), não é o código original:** frota fixa, DARP com o agendador do projeto, resfriamento reescalonado para 999 iterações e penalidade do banco escolhida pelo projeto.
   - **Os parâmetros foram conferidos na versão de relatório técnico** do artigo (tese de Ropke), não no PDF da revista.
   - **Uma única configuração de orçamento.**
   - **O pareamento por semente é nominal.**

## Arquivos

- **Dados:** `campanha_item17_20261209/` (não versionado).
- **Log:** `campanha_item17_stdout.log`.
- **Lançador:** `campanha_item17_20261210.cmd`.
- **Análise:** `resultado_item17/analise_20261210T191134.json`.
- **Hashes da campanha:** `resultado_item17/sha256_campanha_item17.txt`.
