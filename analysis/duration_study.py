"""Audit the S24 FE paired packet-duration trials. No connected device needed."""
import csv
from statistics import median,mean
from pathlib import Path
from math import ceil

ROOT=Path(__file__).resolve().parents[1]/'data'/'duration'
def read(path):
    with path.open(newline='') as f:
        return [{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]

def p95(items):
    return sorted(items)[ceil(len(items)*.95)-1]

def trial(root,rate,swap):
    folder=root/f'duration-{rate}-{swap}'
    tx=read(folder/'sender.csv')
    rx=read(folder/'receiver.csv')
    if len(tx)!=3600 or any(r['lane'] not in (0,1) for r in rx):
        raise ValueError('Missing sender data or unknown receiver')
    for lane in (0,1):
        sent=[r for r in tx if r['lane']==lane]
        rows=[r for r in rx if r['lane']==lane]
        if [r['tick'] for r in sent]!=list(range(0,2400,lane+1)):
            raise ValueError('Sender sequence')
        times={r['tick']:r['send_us'] for r in sent}
        for j,r in enumerate(rows):
            if (r['tick'] not in times or r['decoded']!=j+1 or r['errors'] or
                not r['rx_us']<=r['enter_us']<=r['ready_us'] or
                (j and (r['tick']<=rows[j-1]['tick'] or r['rx_us']<rows[j-1]['rx_us']))):
                raise ValueError(('Invalid receiver sequence',folder,lane,j))
        active=[r for r in rows if r['tick']>=200]
        if any(r['route']!=2 or r['mode']!=1 for r in active):
            raise ValueError(('Unexpected route',folder,lane))
        base=[r for r in rows if r['tick']<200][-1]
        def delta(k):return active[-1][k]-base[k]
        fills=[r['fill_us']/1000 for r in active]
        gaps=[]
        for a,b in zip([base]+active,active):
            gap=(b['rx_us']-a['rx_us'])/1000
            send=(times[b['tick']]-times[a['tick']])/1000
            if gap>=60 or b['pauses']>a['pauses']:
                gaps.append([rate,swap,lane,b['tick'],gap,send,b['pauses']-a['pauses']])
        windows=[median(r['fill_us']/1000 for r in active if r['tick']//100==s) for s in range(2,24)]
        result=[rate,swap,10*(lane+1),len(sent)-len(rows),len(sent)-200//(lane+1)-len(active),
                median(fills),p95(fills),median(r['decode_us'] for r in active),
                p95([r['decode_us'] for r in active]),sum(r['decode_us'] for r in active)/22000,
                4*delta('empty')+delta('padded')/48,delta('trimmed')/48,delta('pauses'),
                delta('underruns'),base['warm_count'],base['active_frames'],active[-1]['active_frames']]
        yield [round(x,3) for x in result],windows,gaps

def main(root=ROOT):
    results=[];events=[];pairs=[]
    for rate,swap in [(128000,0),(128000,1),(176000,1),(176000,0)]:
        a,b=trial(root,rate,swap)
        for row,_,gaps in (a,b):
            results.append(row)
            events.extend(gaps)
            print(*row)
        diffs=[y-x for x,y in zip(a[1],b[1])]
        pairs.extend([rate,swap,i+2,round(x,4),round(y,4),round(y-x,4)]
                     for i,(x,y) in enumerate(zip(a[1],b[1])))
        print('Paired median gain',round(median(diffs),3),'wins',sum(d>0 for d in diffs))
    for filename,header,rows in [
        ('summary','test_bps,swap,packet_ms,absent,absent_after_warmup,median_fill_ms,p95_fill_ms,median_decode_us,p95_decode_us,decode_ms_s,missing_ms,trimmed_ms,pauses,underruns,warm_count,base_frames,end_frames',results),
        ('events','test_bps,swap,lane,tick,receive_gap_ms,send_interval_ms,pause_delta',events),
        ('windows','test_bps,swap,second,fill10_ms,fill20_ms,gain_ms',pairs)]:
        with (root/(filename+'.csv')).open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(header.split(','))
            w.writerows(rows)

if __name__=='__main__':main()
