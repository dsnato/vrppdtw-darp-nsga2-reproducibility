# Protocolos v4 do núcleo de 900 rodadas — 5/12/2026

**Gerados, não executados.** Este é o conjunto vigente; substitui `../protocolos_nucleo_900_20261205/` (v3), preservado e marcado como substituído. Os hashes são locais e não constituem pré-registro independente. O autor autorizou a geração; não há registro de aprovação do professor Péricles.

- Especificação: `../especificacao_candidata_nucleo_900_v4_20261205.json` (SHA-256 `3c285873…354884`, 79 artefatos). É idêntica à v3 mais `experimental_orchestrator_20261205.py`; todos os hashes da v3 conferiram antes da geração.
- Geradores: `../gerar_especificacao_candidata_v4_20261205.py` e `../gerar_protocolos_nucleo_900_v4_20261205.py`.
- Saída:
  - 900 protocolos, na ordem sorteada de 2/12, com 53 artefatos cada. Os artefatos incluem orquestrador, auditor de linhas, registrador v2, ordem e especificação v4; confirmado nos 900.
  - `master.json`: SHA-256 `8a579bd847fea02ea073264238d9db4a5173ec84f5376693bcecdb67192415fb`, `campaign_id` `nsga2-ablation-core-900-v4-20261205`.
  - `indice.json`: SHA-256 `f83048fd…89bd2e`.
- Verificação somente leitura (`../verificar_protocolos_nucleo_900_v4_20261205.py` → `verificacao_somente_leitura.json`):
  - 900/900 sem problemas, 180 por método;
  - fatorial com população 20 e 100 gerações; aleatório com 1.000 avaliações e 100.000 tentativas;
  - preflight real dos controladores aprovado;
  - nenhuma pasta de saída criada; travas inalteradas.

## Para iniciar um bloco supervisionado (somente após revisão final do autor)

```python
from experiments.ieee_access_readiness_review.experimental_orchestrator_20261205 import orchestrate
orchestrate('experiments/ieee_access_readiness_review/protocolos_nucleo_900_v4_20261205',
            expected_master_sha256='8a579bd847fea02ea073264238d9db4a5173ec84f5376693bcecdb67192415fb',
            session_dir='experiments/ieee_access_readiness_review/campanha_sessoes/<nova_pasta>',
            start=1, max_runs=N, timeout_seconds=1800, budget=1000, population=20, max_attempts=100000)
```

## Limitações

O ponto sobre PPDD e surrogate continua como no conjunto v3: são padrões inertes nos métodos fatoriais pela leitura do código, e a auditoria por rodada segue obrigatória. TOCTOU, processos fora do Job Object, tempo real de 1.000 avaliações nas instâncias maiores e timeout real continuam não testados em escala.
