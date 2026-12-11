"""Exploratory percentile bootstrap for median paired differences, not a test."""
import csv, hashlib, json, random, statistics, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import scripts.analyze_current_confirmatory_30seeds as cfg
OUT=Path(__file__).parent/'cordeau_bootstrap_exploratory_20261128.json'
REPS=10000

def bootstrap_median_interval(differences, seed, reps=REPS):
    if not differences or reps<1: raise ValueError('Expected nonempty data and positive replications')
    rng=random.Random(seed);n=len(differences)
    values=sorted(statistics.median(rng.choices(differences,k=n)) for _ in range(reps))
    # Nearest-rank percentiles; indices are zero-based.
    return values[max(0,int(0.025*reps)-1)],values[min(reps-1,int(0.975*reps)-1)]

def main():
    if OUT.exists():raise FileExistsError(OUT)
    a=cfg.analysis;path=a.OUTPUT/'runs.csv'
    rows=list(csv.DictReader(path.open(encoding='utf-8',newline='')))
    expected={(i,m,s) for i in a.INSTANCES for m in a.METHODS for s in a.SEEDS}
    if len(rows)!=360 or {(r['instance'],r['method'],int(r['seed'])) for r in rows}!=expected:raise ValueError('Unexpected data')
    lookup={(r['instance'],r['method'],int(r['seed'])):r for r in rows}
    metrics={'distance':'best_distance','passenger_inconvenience':'best_passenger_inconvenience','runtime_seconds':'runtime_seconds'}
    results=[]
    for inst in a.INSTANCES:
        for metric,col in metrics.items():
            differences=[float(lookup[(inst,'baseline_5obj',s)][col])-float(lookup[(inst,'constraint_2obj',s)][col]) for s in a.SEEDS]
            seed=int.from_bytes(hashlib.sha256((inst+'|'+metric+'|20261128').encode()).digest()[:8],'big')
            low,high=bootstrap_median_interval(differences,seed)
            results.append({'instance':inst,'metric':metric,'pairs':len(differences),
             'median_paired_difference_baseline_minus_candidate':statistics.median(differences),
             'percentile_95_ci':[low,high], 'wins':sum(x>1e-12 for x in differences),
             'ties':sum(abs(x)<=1e-12 for x in differences),'losses':sum(x< -1e-12 for x in differences),'bootstrap_seed':seed})
    payload={'source_runs_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
      'method':'Exploratory paired nonparametric bootstrap, percentile nearest-rank, 10000 resamples; median of paired differences',
      'direction':'baseline minus candidate; positive values favor candidate for these minimization metrics',
      'limits':['Post-hoc descriptive intervals; not Holm-adjusted hypothesis tests or equivalence tests.',
         'Median of paired differences is not difference between the two marginal medians.',
         'Equal seed labels do not prove synchronized random streams; runs and data provenance remain subject to prior audit.',
         'Runtimes are observational and can be affected by hardware, system load, and execution order.',
         'Percentile intervals can be unstable or discrete with small samples and ties.'], 'results':results}
    OUT.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'output':str(OUT),'comparisons':len(results),'resamples_each':REPS,'first':results[0]}))
if __name__=='__main__':main()
