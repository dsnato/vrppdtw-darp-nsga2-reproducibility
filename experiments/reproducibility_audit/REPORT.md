# Auditoria de reprodutibilidade confirmatoria

## Resultado

O script `scripts/verify_confirmatory_artifacts.py` regenerou a analise completa
de 30 sementes a partir das fontes consolidadas de 10+20 sementes.

- linhas verificadas: 360;
- comparacoes significativas apos Holm: 18;
- `runs.csv`: identico por SHA-256;
- `statistics.csv`: identico por SHA-256;
- `statistics.json`: identico por SHA-256;
- `STATISTICAL_REPORT.md`: identico por SHA-256;
- resultado global: aprovado.

O ambiente auditado usa Python 3.12.13 e NumPy 2.3.5. A etapa estatistica usa
apenas a biblioteca padrao. O manifesto de arquivos essenciais esta em
`ARTIFACT_MANIFEST.sha256`.

## Limites

A arvore de trabalho contem muitos artefatos historicos do usuario e nao esta
pronta para abertura publica integral. Esta auditoria nao escolhe licenca, nao
cria release, nao publica dados e nao remove arquivos. Essas acoes dependem de
autorizacao do pesquisador e do orientador.
