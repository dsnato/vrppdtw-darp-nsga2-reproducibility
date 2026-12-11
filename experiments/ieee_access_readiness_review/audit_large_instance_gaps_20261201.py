"""Conditional gap calculations from archived aggregate summaries; no route proof."""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
FIRST=ROOT/'experiments/article_vrppdtw/large_benchmark_suite_10seeds/FINAL_LARGE_BENCHMARK_SUMMARY.csv'
SECOND=ROOT/'experiments/article_vrppdtw/large_benchmark_suite_extensions_10seeds/FINAL_EXTENSION_BENCHMARK_SUMMARY.csv'
OUT=ROOT/'experiments/ieee_access_readiness_review/gaps_grandes_condicionais_20261201'
# Ropke et al., Tables 9–10, except a8-96 from Gschwind and Irnich (2012).
REFERENCE={'a5-40':498.41,'b5-50':761.40,'a6-48':604.12,'b6-48':714.83,
           'a7-56':724.04,'b7-56':823.97,'a8-64':747.46,'b8-64':839.89,
           'a8-96':1229.66,'b5-40':613.72,'a5-50':686.62,'b8-96':1185.55}
METHODS={'Pure','PPDD','kPD3'}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    rows=[]
    for source in (FIRST,SECOND):
        with source.open(encoding='utf-8',newline='') as f:
            for r in csv.DictReader(f):
                inst=r['instance']; method=r.get('label',r['method'])
                if inst not in REFERENCE or method not in METHODS: raise ValueError(f'Unexpected row {inst}/{method}')
                if int(r['n'])!=10 or int(r['feasible'])!=10: raise ValueError(f'Unexpected sample size {inst}/{method}')
                best,mean=float(r['best_distance']),float(r['mean_distance'])
                if not all(math.isfinite(x) and x>=0 for x in (best,mean)): raise ValueError('Invalid distance')
                ref=REFERENCE[inst]
                rows.append({'instance':inst,'method':method,'n':10,'reported_feasible':10,
                    'reference':ref,'best_recorded':best,'mean_recorded':mean,
                    'best_gap_percent':100*(best-ref)/ref,'mean_gap_percent':100*(mean-ref)/ref,
                    'summary_source':str(source.relative_to(ROOT))})
    expected={(i,m) for i in REFERENCE for m in METHODS}
    if len(rows)!=36 or {(r['instance'],r['method']) for r in rows}!=expected: raise ValueError('Incomplete or duplicate summary')
    OUT.mkdir()
    with (OUT/'gaps_condicionais.csv').open('x',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    manifest={'status':'exploratory_conditional_not_certified','sources':{str(p.relative_to(ROOT)):sha(p) for p in (FIRST,SECOND)},
        'generator_sha256':sha(Path(__file__)),'output_csv_sha256':sha(OUT/'gaps_condicionais.csv'),
        'reference_sources':{'Ropke_et_al_tables_9_10':'https://backend.orbit.dtu.dk/ws/files/3154678/Models%20and%20Branch-and-Cut%20Algorithms%20for%20Pickup%20and%20Delivery%20Problems%20with%20Time%20Windows_TechRep_Ropke_Cordeau_Laporte.pdf',
        'a8_96_Gschwind_Irnich_2012':'https://download.uni-mainz.de/RePEc/pdf/Discussion_Paper_1211.pdf'},
        'records':rows,'limitations':['Reported aggregate best/mean; does not validate individual historical routes.',
          'Reference/model/rounding equivalence with local implementation not established.',
          'a8-96 earlier Ropke table lists 1232.61; later cited source reports 1229.66.',
          'These are relative deviations from published values, not verified optimality gaps for the local model.',
          'No fair cross-paper runtime comparison or statistical inference.']}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'instances':len(REFERENCE),'records':len(rows),'selected':[r for r in rows if r['instance'] in ('a8-96','b8-96')]},ensure_ascii=False))

if __name__=='__main__': main()
