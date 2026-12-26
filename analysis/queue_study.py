"""Rebuild model summaries and figure with Python 3.10+ and a JDK 17+."""
import csv
import io
import math
from pathlib import Path
from statistics import mean
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
METRICS = ['median_ms', 'p95_ms', 'missing_ms', 'trimmed_ms']


def run():
    groups = {}
    seen = set()
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac', '-d', classes, *sorted(ROOT.glob('controller/*.java'))], check=True)
        for args, count in [([], 240), (['validation'], 1728)]:
            data = subprocess.check_output(['java', '-ea', '-cp', classes,
                'dev.audioqueue.control.QueueReplay', *args], cwd=ROOT, text=True)
            rows = list(csv.DictReader(io.StringIO(data)))
            assert len(rows) == count
            for r in rows:
                key = (r['trace'], int(r['packet_ms']), r['policy'], int(r['track_ms']))
                identity = key + (int(r['trial']), int(r['phase']))
                assert identity not in seen and 0 <= identity[-1] < 4
                seen.add(identity)
                values = [float(r[m]) for m in METRICS]
                assert all(math.isfinite(x) and x >= 0 for x in values)
                assert values[0] <= values[1] and values[2] <= 4 * int(r['reads'])
                groups.setdefault(key, []).append(values)
    assert len(groups) == 60
    result = {}
    with (ROOT / 'data/model.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['trace','packet_ms','policy','track_ms','runs',*['mean_'+m for m in METRICS]])
        for key, rows in groups.items():
            assert len(rows) == {'initial':8,'paced':8,'acoustic':8,'stress':16}.get(key[0],48)
            result[key] = [round(mean(v), 3) for v in zip(*rows)]
            writer.writerow([*key, len(rows), *result[key]])
    return result


def figure(result):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 640" role="img">',
           '<title>Simulated audio queue with 20 ms packets</title>',
           '<rect width="100%" height="100%" fill="#f7fafb"/>',
           '<g font-family="Arial,sans-serif" fill="#162e40">']
    def label(x, y, text, size=15, bold=False):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}">{text}</text>')
    label(26,39,'Audio queue simulation · 20 ms packets',26,True)
    label(26,68,'Mean of 12 seeds × 4 playback phases. Shorter bars indicate smaller values. Each column has its own scale.')
    columns = [(0,'Median fill (ms)'),(2,'Missing (ms / 30 s)'),(3,'Trimmed (ms / 30 s)')]
    for j, (_, title) in enumerate(columns):
        label(208+j*243,106,title,16,True)
    choices = [('control',8),('reserve',8),('reserve',12),('reserve',16)]
    peaks = [max(1,max(v[k] for key,v in result.items() if key[1]==20 and key[2:] in choices)) for k,_ in columns]
    for i,(scenario,title) in enumerate([('stable','Steady arrivals'),('single','One 36 ms hold'),('mixed','Repeated 8–40 ms holds')]):
        y=138+i*158
        label(26,y,title,16,True)
        for n,(policy,track) in enumerate(choices):
            row=y+28+n*28
            label(26,row,f'{policy.capitalize()} · {track} ms',15,n==1)
            for j,(k,_) in enumerate(columns):
                value=result[scenario,20,policy,track][k]
                x=208+j*243
                color=['#677785','#00786b','#5b83b6','#5b83b6'][n]
                svg.append(f'<rect x="{x}" y="{row-12}" width="{158*value/peaks[j]:.2f}" height="12" fill="{color}"/>')
                label(x+164,row,f'{value:.1f}')
    label(26,617,'Fill estimates buffered audio. Missing and trimmed time describe separate failure modes. Speaker delay is unmeasured.',14)
    (ROOT/'docs/figures/model.svg').write_text('\n'.join(svg+['</g></svg>']),encoding='utf8', newline='\n')


if __name__ == '__main__':
    figure(run())
