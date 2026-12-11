# Item 16 de Péricles: proposta de protocolo para NSGA-II 3D e NSGA-III 3D (8/12/2026)

**Estado: ACEITA pelo autor em 8/12/2026 ("Aceito as recomendações", as 5 recomendações sem ajuste) e congelada em `PROTOCOLO_CONGELADO_ITEM16_20261208.json`; campanha não lançada.** A decisão de fazer o item ("3D + NSGA-III 3D") é do autor, registrada em `PROPOSTA_ITENS15A18_20261208.md` §7. Nada aqui foi aprovado por Péricles.

## 1. O que foi implementado (módulos novos e datados; nenhum arquivo preso por hash foi editado)

### `nsga3_item16_20261208.py`: NSGA-III com restrições sobre o laço do artigo

É uma subclasse de `FactorialNSGA2`, a mesma classe da ablação e dos itens 9 a 11. Ela **não mexe no laço** (inicialização, número de filhos, cruzamento, mutações, imigrantes a cada 3 gerações, decoder, contador de avaliações e arquivo). Seguindo Deb e Jain (2014) e Jain e Deb (2014), troca só duas coisas.

1. **Seleção ambiental da frente que não cabe inteira.** O NSGA-II desempata essa frente pela distância de aglomeração; aqui ela passa por nicho com direções de referência:
   - direções de Das-Dennis;
   - normalização com ponto ideal, pontos extremos pela função ASF e interceptos do hiperplano (com recurso ao máximo por eixo se o hiperplano degenerar);
   - associação pela distância perpendicular;
   - contagem de nicho dos já selecionados e escolha que preserva nichos.

   Se a frente for inviável (sob dominância por restrições, todos os membros são inviáveis), fica a menor violação, com empate decidido ao acaso.
2. **Torneio de pais com restrições:** viável vence inviável; entre inviáveis vence a menor violação; entre viáveis a escolha é aleatória.

### `formulacoes_item16_20261208.py`: executor

Os três métodos usam a configuração V4 (população 20, `route_schedule_optimizer`, sem busca local, ALNS ou k-PD, arquivo 100), dominância por restrições e teto de avaliações.

- `factorial_2d_constraint`: a configuração do artigo, com objetivos (distância, inconveniência).
- `factorial_3d_constraint`: o mesmo laço com objetivos (distância, inconveniência, espera).
- `nsga3_3d_constraint`: o NSGA-III acima, com os mesmos 3 objetivos e p = 4 divisões (15 direções).

A saída tem o formato do item 9: pontos 3D distintos com o índice da primeira aparição. Há também a opção `--pin-cpu`, como no item 11.

### Testes (só de software)

- **Testes de unidade** (`test_nsga3_item16_20261208.py`): 6 de 6 passaram. Cobrem:
  - número de direções;
  - normalização com eixos em escalas diferentes e o caso degenerado;
  - associação;
  - nicho que espalha pelos cantos;
  - preferência pelo nicho vazio.
- **Equivalência:** o método 2D deste executor, com a semente 40001 em a2-16, reproduziu exatamente o prefixo de 1000 avaliações da execução correspondente da campanha do item 9 (355 de 355 pontos).
- **Integração:**
  - o NSGA-III é determinístico pela semente (duas execuções idênticas);
  - o nicho foi acionado (10 chamadas em 400 avaliações);
  - o resultado difere do NSGA-II 3D.
- **Análise:**
  - o HV calculado pela análise reproduziu os 36 valores do piloto;
  - o código foi exercitado com 30 sementes sintéticas perturbadas, só como teste de software.

## 2. Piloto exploratório (1 semente, 49201; 1000 avaliações; sem fixar núcleo, 6 simultâneas)

HV primário (caixa de 50%). Com uma semente, as diferenças não significam nada estatisticamente.

| Instância | 2D | 3D | NSGA-III 3D | Tempo de relógio por execução |
|---|---|---|---|---|
| a2-16 | 0,0754 | 0,0764 | 0,0755 | cerca de 47 s |
| a3-24 | 0,1855 | 0,1521 | 0,1035 | cerca de 110 s |
| a4-32 | 0,1595 | 0,2095 | 0,1915 | cerca de 192 s |
| b2-16 | 0,1230 | 0,1225 | 0,1254 | cerca de 47 s |
| b3-24 | 0,1286 | 0,1552 | 0,1305 | cerca de 110 s |
| b4-32 | 0,1486 | 0,1562 | 0,1505 | cerca de 194 s |

- Nenhum ponto ficou fora das caixas.
- Nas 6 execuções de NSGA-III, a seleção da frente dividida ocorreu de 21 a 25 vezes sobre frentes viáveis (nicho) e de 0 a 2 vezes sobre frentes inviáveis (menor violação), estas últimas só nas instâncias b.
- Os dados estão em `piloto_item16_20261208/` e `resumo_piloto.json`.
- O piloto foi rodado antes de existir a opção `--pin-cpu`; isso não muda a busca, só os tempos.

## 3. Desenho proposto

- **Instâncias:** as 6 de sempre.
- **Métodos:** os 3 acima.
- **Sementes:** 42001–42030, novas.
- **Orçamento:** 1000 avaliações, o mesmo da ablação e do item 10.
- **Execução:** cada execução presa a um núcleo rápido (0, 2, 4, 6, 8, 10), com no máximo 6 simultâneas. Os tempos são só descritivos.
- **Ordem:** os 3 métodos da mesma instância e semente rodam juntos.
- **Métrica primária:** HV 3D normalizado (distância, tempo total, espera) com as caixas fixas de `referencias_propostas_2x2_20261202.json`, braço de 50%. Pontos fora da caixa são excluídos e contados. O braço de 20% é sensibilidade descritiva.
- **Ressalva pré-declarada:** as formulações 3D otimizam 2 dos 3 eixos do HV (distância e espera), e a 2D otimiza só 1. O HV favorece as formulações 3D por construção.
- **Família confirmatória:** 12 testes de Wilcoxon pareados exatos, com Holm dentro dos 12 e α = 0,05:
  - (a) 3D − 2D em cada instância (efeito da formulação, com o mesmo algoritmo);
  - (b) NSGA-III 3D − NSGA-II 3D em cada instância (efeito do algoritmo, com a mesma formulação).
- **Descritivo, sem teste:**
  - NSGA-III − 2D;
  - intervalo bootstrap (semente 42998);
  - quartis, melhor distância, candidatos viáveis, pontos distintos, pontos fora da caixa e tempo;
  - chamadas de nicho.
- Resultado não significativo não é equivalência; não há TOST.
- **Custo:** a soma dos tempos do piloto dá cerca de 2100 s por semente, ou cerca de 6 min com 6 em paralelo. Estimo **cerca de 3 h** para 540 execuções.

## 4. Pontos que dependem do autor (recomendações)

1. **Terceiro objetivo:** espera (recomendado). Junto com distância e inconveniência, cobre o serviço ao passageiro e um eixo do HV. A alternativa (distância, tempo total, espera) coincide com os eixos do HV e acentuaria a vantagem de construção.
2. **Direções:** p = 4, com 15 direções, para manter a população 20, que é maior que o número de direções, como em Deb e Jain. A alternativa é p = 5, com 21 direções, mais que a população.
3. **Contrastes:** (a) e (b), com 12 testes e Holm, como acima.
4. **Orçamento:** 1000 avaliações (recomendado), para ficar comparável com a ablação e o item 10.
5. **Fixação de núcleo:** sim, como no item 11.
