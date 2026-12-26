"""Reproduce the capacity recovery comparison with Python 3.10+ and JDK 17+."""
import csv
import io
import subprocess
import tempfile
from collections import defaultdict
from statistics import mean
from queue_study import ROOT

FIELDS = 'final_ms shrinks gap_ms missing_ms trim_ms fill_ms last4_ms'.split()


def summarize(rows, validate):
    groups = defaultdict(dict)
    for row in rows:
        key = tuple(row[k] for k in ['network','shape','hold','startup','recovery'])
        case = int(row['seed']), int(row['phase'])
        if case in groups[key]:
            raise ValueError('Duplicate case')
        groups[key][case] = {k:float(row[k]) for k in FIELDS}
    first = 1701 if validate else 1201
    expected = {(seed,phase) for seed in range(first,first+12) for phase in range(4)}
    if len(groups) != (78 if validate else 108) or any(g.keys()!=expected for g in groups.values()):
        raise ValueError('Incomplete design')
    for key, group in groups.items():
        ref = groups[(*key[:3], 'count', 'keep')]
        extra = sum(row['gap_ms'] > ref[case]['gap_ms'] for case,row in group.items())
        yield [*key, *(round(mean(r[k] for r in group.values()),3) for k in FIELDS),extra]


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac','-d',classes,*sorted(ROOT.glob('controller/*.java'))],check=True)
        command = ['java','-ea','-cp',classes,'dev.audioqueue.control.RecoveryReplay']
        results = []
        for args in ([], ['validate']):
            data = subprocess.check_output(command+args,text=True)
            stage = 'validation' if args else 'exploration'
            results.extend([stage,*r] for r in summarize(csv.DictReader(io.StringIO(data)),bool(args)))
    with (ROOT/'data/recovery.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['stage','network','shape','hold','startup','recovery',*['mean_'+k for k in FIELDS],
                      'cases_with_extra_gap_vs_count_keep'])
        out.writerows(results)
