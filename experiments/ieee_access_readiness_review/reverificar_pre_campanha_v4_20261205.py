"""Pre-campaign re-verification of the v4 set (read-only; launches nothing).

Repeats, for all 900 runs, the checks of `verificar_protocolos_nucleo_900_v4_20261205.py`
(protocol hash and artifact bytes, master binding, parameters, real controllers'
preflight) at review time, after the pilots, and adds:
- no campaign output folder and no campaign session folder exists;
- no canonical claim exists for any campaign identity (claims are listed before and after);
- the interpreter running this check (the controllers launch `sys.executable`).
Writes one new report file (exclusive creation).
"""
import json
import platform
import sys
from pathlib import Path

from experiments.ieee_access_readiness_review import verificar_protocolos_nucleo_900_v4_20261205 as v4

ROOT, DEST, CLAIMS = v4.ROOT, v4.DEST, v4.CLAIMS
OUT = DEST / 'reverificacao_pre_campanha_20261205.json'


def main():
    index = json.loads((DEST / 'indice.json').read_text(encoding='utf-8'))
    msha = v4.sha(DEST / 'master.json')
    claims_before = sorted(p.name for p in CLAIMS.glob('*'))
    # Reuse the original verifier unchanged, redirecting only its exclusive report path.
    original_open = Path.open

    def redirected(self, *args, **kwargs):
        if self == DEST / 'verificacao_somente_leitura.json' and args and args[0] == 'x':
            return original_open(OUT.with_name('_tmp_reverificacao.json'), *args, **kwargs)
        return original_open(self, *args, **kwargs)

    Path.open = redirected
    try:
        v4.main()
    finally:
        Path.open = original_open
    tmp = OUT.with_name('_tmp_reverificacao.json')
    base = json.loads(tmp.read_text(encoding='utf-8'))
    tmp.unlink()
    claims_after = sorted(p.name for p in CLAIMS.glob('*'))
    dests = {str(Path(r['output_dir']).resolve()).lower() for r in index['runs']}
    hashes = {r['protocol_sha256'] for r in index['runs']}
    claimed, unreadable = [], []
    for name in claims_after:
        try:
            data = json.loads((CLAIMS / name).read_text(encoding='utf-8'))
        except Exception:  # noqa: BLE001 - non-JSON claim files are listed, not judged
            unreadable.append(name)
            continue
        text = json.dumps(data).lower()
        dest = str(data.get('destination', '')).lower() if isinstance(data, dict) else ''
        if dest in dests or any(h in text for h in hashes) or 'protocolos_nucleo_900' in text:
            claimed.append(name)
    report = {**base,
              'master_sha256_expected_match': msha == index['master_sha256'],
              'campaign_sessions_dir_exists': (v4.REVIEW / 'campanha_sessoes').exists(),
              'claims_count': len(claims_after),
              'claims_unchanged_total': claims_before == claims_after,
              'campaign_identities_already_claimed': claimed,
              'claims_unreadable_as_json': unreadable,
              'interpreter': {'executable': sys.executable, 'version': sys.version, 'platform': platform.platform()},
              'note': 'Re-verification at review time; not a freeze and not independent preregistration.'}
    with OUT.open('x', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(json.dumps({k: report[k] for k in ('status', 'runs_checked', 'by_method', 'output_dirs_created',
                                             'claims_unchanged_total', 'campaign_identities_already_claimed',
                                             'campaign_sessions_dir_exists', 'claims_count')}, indent=1))


if __name__ == '__main__':
    main()
