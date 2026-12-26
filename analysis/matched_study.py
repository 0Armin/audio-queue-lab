"""Audit one-track Android replays against a single recorded receiver schedule."""
from pathlib import Path
import csv
import io
import subprocess
import tempfile
from statistics import median,mean
from math import ceil

DATA=Path(__file__).resolve().parents[1]/'data'
ORDER=(0,4,2,3,1,5,5,1,3,2,4,0)
COUNTERS=('empty','padded','pauses','trimmed','underruns','wait_us')


def read(path):
    with path.open(newline='') as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]


def schedule():
    events=read(DATA/'duration/duration-176000-1/receiver.csv')
    at={r['tick']:r['rx_us'] for r in events if r['lane']==0}
    return [(at[t]-at[1000]+500)//1000 for t in range(1000,2400)]


def validate(rows,index,targets,order=ORDER):
    mode=order[index]%3
    stride=2 if mode==1 else 1
    ms=8 if order[index]<3 else 16
    if len(rows)*stride!=1400:
        raise ValueError('Partial replay')
    for i,r in enumerate(rows):
        if (r['trial']!=index or r['mode']!=mode or r['track_ms']!=ms or r['packet']!=i or
                r['target_ms']!=targets[(i+1)*stride-1] or r['errors'] or
                r['ready_us']<r['enter_us'] or
                (i and r['enter_us']<rows[i-1]['ready_us']) or
                (i and any(r[k]<rows[i-1][k] for k in COUNTERS))):
            raise ValueError(f'Invalid trial {index}, packet {i}')
        if i*stride>=200 and (r['route']!=2 or r['perf']!=1 or r['active_frames']!=ms*48):
            raise ValueError(f'Playback changed in trial {index}, packet {i}')
    return stride


def pct(values,p):
    return sorted(values)[ceil(len(values)*p/100)-1]


def measure(rows,start,end):
    active=rows[start:end]
    def delta(k):
        return active[-1][k]-rows[start-1][k]
    lateness=[r['enter_us']/1000-r['target_ms'] for r in active]
    fill=[r['fill_us']/1000 for r in active]
    gaps=[rows[i]['enter_us']-rows[i-1]['enter_us'] for i in range(start,end)]
    return dict(missing_ms=4*delta('empty')+delta('padded')/48,
                trimmed_ms=delta('trimmed')/48,pauses=delta('pauses'),
                restart_wait_ms=delta('wait_us')/1000,underruns=delta('underruns'),
                median_fill_ms=median(fill),p95_fill_ms=pct(fill,95),
                p95_late_ms=pct(lateness,95),max_late_ms=max(lateness),
                max_enter_gap_ms=max(gaps)/1000,decode_ms_s=sum(r['decode_us'] for r in active)/
                (len(active)*(20 if active[0]['mode']==1 else 10)))


def analyze(root):
    targets=schedule()
    summary=[];windows=[]
    for index,code in enumerate(ORDER):
        rows=read(root/f'{index}.csv')
        stride=validate(rows,index,targets)
        prefix=dict(trial=index,repeat=1+index//6,track_ms=rows[0]['track_ms'],
                    packet_ms=stride*10,kbps=176 if code%3==2 else 128)
        n=100//stride
        summary.append(dict(**prefix,**measure(rows,2*n,14*n)))
        for sec in range(2,14):
            windows.append(dict(**prefix,second=sec,**measure(rows,sec*n,(sec+1)*n)))
    return summary,windows


def write(path,rows):
    with path.open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        for r in rows:
            out.writerow({k:round(v,4) if isinstance(v,float) else v for k,v in r.items()})


def check_model(summary):
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(['javac','-d',classes,*sorted(DATA.parent.glob('controller/*.java'))],check=True)
        text=subprocess.check_output(['java','-ea','-cp',classes,'dev.audioqueue.control.MatchedCheck'],
                                     cwd=DATA.parent,text=True)
    phases=list(csv.DictReader(io.StringIO(text)))
    scores=[]
    for r,margin in ((r,m) for r in summary for m in ((16,20,24,30) if r['packet_ms']==10 else (20,))):
        matched=[p for p in phases if int(p['trial'])==r['trial'] and int(p['margin'])==margin]
        if sorted(int(p['phase']) for p in matched)!=[0,1,2,3]:
            raise ValueError('Missing phase')
        row={k:r[k] for k in ('trial','track_ms','packet_ms','kbps','pauses','underruns')}
        row['modeled_margin_ms']=margin
        for k in ('missing_ms','trimmed_ms','median_fill_ms'):
            row['observed_'+k]=r[k]
            row['model_'+k]=mean(float(p[k]) for p in matched)
        scores.append(row)
    return scores


def chart(root,rows):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 470" role="img">',
         '<title>One recorded stall pattern replayed on the S24 FE, two passes per setting</title>',
         '<rect width="980" height="470" fill="#f3f6f7"/>',
         '<g font-family="Arial,sans-serif" fill="#17344a">']
    def label(x,y,s,size=15):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}">{s}</text>')
    label(26,38,'S24 FE   /   One player, same recorded interruptions',25)
    label(26,66,'Each dot is one pass. Labels show the two-pass mean in milliseconds.')
    keys=['median_fill_ms','missing_ms','trimmed_ms']
    titles=['Median queue','Missing PCM over 12 s','Trimmed PCM over 12 s']
    limits=[ceil(max(r[k] for r in rows)/step)*step for k,step in zip(keys,[10,100,100])]
    label(26,108,'Packet · bitrate')
    for j,key in enumerate(keys):
        x=212+j*248
        label(x,108,titles[j],16)
        label(x,129,'0',12)
        svg.append(f'<text x="{x+178}" y="129" font-size="12" text-anchor="end">{limits[j]}</text>')
    for section,ms in enumerate((8,16)):
        top=153+section*142
        label(26,top,f'{ms} ms output buffer',16)
        for i,(d,rate) in enumerate(((20,128),(10,128),(10,176))):
            y=top+29+i*35
            group=[r for r in rows if (r['track_ms'],r['packet_ms'],r['kbps'])==(ms,d,rate)]
            label(26,y+5,f'{d} ms · {rate} kbps')
            for j,key in enumerate(keys):
                x=212+j*248
                vals=[r[key] for r in group]
                svg.append(f'<path d="M{x} {y}h178" stroke="#c4d2d7" stroke-width="2"/>')
                for v,dy in zip(vals,(-4,4)):
                    color='#235b91' if d==20 else '#007668'
                    svg.append(f'<circle cx="{x+178*v/limits[j]:.2f}" cy="{y+dy}" r="4.3" fill="{color}"/>')
                label(x+190,y+5,round(mean(vals),1))
    label(26,453,'Columns have separate scales. Missing and discarded audio can overlap. Queue estimates exclude speaker latency.',14)
    (root.parent.parent/'docs/figures/matched.svg').write_text('\n'.join(svg+['</g></svg>']),encoding='utf8', newline='\n')


def main():
    root=DATA/'matched'
    summary,windows=analyze(root)
    write(root/'summary.csv',summary)
    write(root/'windows.csv',windows)
    write(root/'check.csv',check_model(summary))
    chart(root,summary)
    comparisons=[]
    for i,rule in enumerate(('current','excess','excess','current')):
        raw=read(root/'clip'/f'{i}.csv')
        validate(raw,i,schedule(),(0,0,0,0))
        comparisons.append(dict(trial=i,rule=rule,**measure(raw,200,1400)))
    write(root/'clip'/'summary.csv',comparisons)
    def avg(rule,metric):
        return mean(r[metric] for r in comparisons if r['rule']==rule)
    passed=(avg('excess','missing_ms')<=.75*avg('current','missing_ms') and
            avg('excess','median_fill_ms')<=4+avg('current','median_fill_ms') and
            all(avg('excess',k)<=avg('current',k) for k in ('pauses','underruns')))
    print('Excess-only exploratory gate:',passed)
    for ms in (8,16):
        for d,rate in [(10,128),(20,128),(10,176)]:
            group=[r for r in summary if (r['track_ms'],r['packet_ms'],r['kbps'])==(ms,d,rate)]
            assert len(group)==2
            print(ms,d,rate,*(round(mean(r[k] for r in group),2) for k in
                ('missing_ms','trimmed_ms','median_fill_ms','pauses','underruns','restart_wait_ms','p95_late_ms')))


if __name__=='__main__':
    main()
