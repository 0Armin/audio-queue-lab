"""Compare resumption rules on paired schedules, without using phone hardware."""
from collections import defaultdict
import csv
import io
import math
from statistics import mean
import subprocess
import tempfile
from queue_study import ROOT

METRICS = 'first stable sustained uncovered tail longest breaks repauses trim'.split()
KEYS = 'stage shape packet_ms track_ms rule'.split()


def summarize(rows):
    groups=defaultdict(dict)
    for row in rows:
        key=tuple(row[k] for k in KEYS)
        pair=int(row['seed']),int(row['phase'])
        if pair in groups[key]:
            raise ValueError('Duplicate case')
        r={k:float(row[k]) for k in METRICS}
        if not all(math.isfinite(x) and x>=0 for x in r.values()):
            raise ValueError('Invalid measurement')
        if not r['first']<=r['stable']<=r['sustained'] or r['longest']>r['uncovered']+.00001:
            raise ValueError('Invalid timeline')
        groups[key][pair]=r
    if len(groups)!=72:
        raise ValueError('Missing design cells')
    for key,group in groups.items():
        seeds=[0] if key[1]=='recorded' else range(2101,2125) if key[0]=='exploration' else range(3101,3125)
        if set(group)!={(s,p) for s in seeds for p in range(4)}:
            raise ValueError('Invalid pairing')
        base=groups[(*key[:-1],'current')]
        worse=[sum(r[k]>base[p][k]+.00001 for p,r in group.items())
               for k in ('sustained','breaks','repauses','trim')]
        yield [*key,len(group),*(round(mean(r[k] for r in group.values()),3) for k in METRICS),*worse]


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac','-d',classes,*sorted(ROOT.glob('controller/*.java'))],check=True)
        data=subprocess.check_output(['java','-ea','-cp',classes,'dev.audioqueue.control.RestartStudy'],
                                     cwd=ROOT,text=True)
    results=list(summarize(csv.DictReader(io.StringIO(data))))
    with (ROOT/'data/restart.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(KEYS+['runs']+['mean_'+k for k in METRICS]+
                     ['later_sustained_cases','extra_break_cases','extra_repause_cases','more_trim_cases'])
        out.writerows(results)
