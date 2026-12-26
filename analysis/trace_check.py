"""Evaluate the frozen queue model against time-aligned phone counters."""
import csv
import io
import subprocess
import tempfile
from statistics import median, mean
from queue_study import ROOT
import reserve
import wifi

FIELDS = ('missing','trimmed','fill')
EXTRA = ('restart_missing','restart_trimmed','restart_fill','pauses','wait')


def observations():
    for name, folder in [('initial',''),('paced','paced'),('acoustic','acoustic')]:
        _, arms = wifi.measurements(wifi.DATA/folder)
        for arm, rows in enumerate(arms):
            if len(rows)!=4400 or any(r['packet']!=i for i,r in enumerate(rows)):
                raise ValueError('Missing packet index')
            for sec in range(2,44):
                i=sec*100
                a,b=rows[i-1],rows[i+99]
                missing=4*(b['empty']-a['empty'])+(b['padded']-a['padded'])/48
                trim=(b['trimmed']-a['trimmed'])/48
                fill=median(r['fill_us'] for r in rows[i:i+100])/1000
                yield (name,arm,('control','reserve')[arm],sec),(missing,trim,fill,b['pauses']-a['pauses'])
    for trial,block in enumerate(reserve.load(),1):
        for sec in range(2,32):
            r=reserve.summarize(block,100*sec,100*sec+100)
            yield ('stress',trial,('control','reserve')[int(block[0]['reserve'])],sec),(
                r['missing'],r['trimmed'],r['median'],r['pauses'])


def predictions():
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac','-d',classes,*sorted(ROOT.glob('controller/*.java'))],check=True)
        data=subprocess.check_output(['java','-ea','-cp',classes,'dev.audioqueue.control.TraceCheck'],
                                     cwd=ROOT,text=True)
    results={}
    for r in csv.DictReader(io.StringIO(data)):
        key=(r['trace'],int(r['id']),r['policy'],int(r['second']))
        phase=int(r['phase'])
        phases=results.setdefault(key,{})
        if phase in phases:
            raise ValueError('Duplicate phase')
        phases[phase]=tuple(float(r[f]) for f in FIELDS+EXTRA)
    if any(set(phases)!=set(range(4)) for phases in results.values()):
        raise ValueError('Missing phase')
    return {k:tuple(map(mean,zip(*v.values()))) for k,v in results.items()}


def score(group):
    actual,model=zip(*group)
    def mae(j):
        return mean(abs(a[j]-p[j]) for a,p in group)
    def total(rows,j):
        return sum(r[j] for r in rows)
    hit=miss=false=0
    for a,p in group:
        hit+=a[0]>=4 and p[0]>=4
        miss+=a[0]>=4 and p[0]<4
        false+=a[0]<4 and p[0]>=4
    return (len(group),total(actual,3),total(actual,0),total(model,0),total(actual,1),total(model,1),
            mae(0),mae(1),mae(2),hit,miss,false)


def figure(groups):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 544" role="img">',
         '<title>Recorded and simulated missing audio on the adaptive player</title>',
         '<rect width="100%" height="100%" fill="#f7fafb"/>',
         '<g font-family="Arial,sans-serif" fill="#162e40" font-size="14">']
    def label(x,y,text,size=14):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}">{text}</text>')
    label(22,33,'Adaptive player · missing PCM per 100 packets (ms)',22)
    colors=['#142f45','#bf562e','#008170']
    for j,title in enumerate(['Phone counter','Original replay','Replay with pauses']):
        x=24+j*235
        svg.append(f'<rect x="{x}" y="52" width="13" height="13" fill="{colors[j]}"/>')
        label(x+20,64,title)
    for i,(name,title) in enumerate([('initial','Initial'),('paced','Paced silent'),('acoustic','Paced audible')]):
        base=200+141*i
        label(22,base-104,title,16)
        for tick in (0,50,100):
            y=base-tick
            label(132,y+4,tick)
            svg.append(f'<path d="M167 {y}h756" stroke="#cedade"/>')
        for j,(a,p) in enumerate(groups[name,1,'reserve']):
            for k,value in enumerate([a[0],p[0],p[3]]):
                svg.append(f'<rect x="{169+j*18+k*5}" y="{base-value}" width="4.6" height="{value}" fill="{colors[k]}"/>')
    for sec in (2,10,20,30,40,43):
        label(169+(sec-2)*18,504,sec)
    label(168,532,'Nominal second by packet index · the counter stops advancing while playback is paused')
    (ROOT/'docs/figures/trace_check.svg').write_text('\n'.join(svg+['</g></svg>']),encoding='utf8', newline='\n')


def main():
    obs=dict(observations())
    pred=predictions()
    if len(obs)!=372 or obs.keys()!=pred.keys():
        raise ValueError('Mismatched intervals')
    groups={}
    with (wifi.DATA/'trace_windows.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['trace','trial','policy','second','pauses',*['phone_'+k for k in FIELDS],
                      *['model_'+k for k in FIELDS+EXTRA]])
        for key,a in obs.items():
            p=pred[key]
            if min(*a,*p)<0:
                raise ValueError('Invalid duration')
            out.writerow([*key,int(a[3]),*(round(x,6) for x in (*a[:3],*p))])
            groups.setdefault(key[:3],[]).append((a,p))
    with (wifi.DATA/'trace_check.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['trace','trial','policy','windows','pauses','phone_missing','model_missing',
                      'phone_trim','model_trim','mae_missing','mae_trim','mae_fill','hit','miss','false_alarm',
                      'restart_missing','restart_trim','restart_mae_missing','restart_mae_trim','restart_mae_fill',
                      'model_pauses','model_wait'])
        for key,g in groups.items():
            revised=score([(a,p[3:6]) for a,p in g])
            values=(*score(g),revised[3],*revised[5:9],sum(p[6] for a,p in g),sum(p[7] for a,p in g))
            out.writerow([*key,*(round(x,3) for x in values)])
    figure(groups)
    for name in ['wifi','stress']:
        for policy in ['control','reserve']:
            g=[pair for (trace,_,arm),group in groups.items() if arm==policy and
               (trace=='stress')==(name=='stress') for pair in group]
            print(name,policy,[round(x,2) for x in score(g)])


if __name__=='__main__':
    main()
