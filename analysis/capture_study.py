"""Audit 48 kHz WASAPI timing rows from the 10 ms endpoint and summarize by block."""
from pathlib import Path
from statistics import mean, median
import csv
import math
import sys

DATA=Path(__file__).resolve().parents[1]/'data'
FIELDS='block mode packet_ms packets mean_ms p95_ms paired_gain_ms p05_gain_ms p95_gain_ms mean_serial_ms enc_us p95_interval_ms close_pairs'.split()


def pct(xs,p):
    return sorted(xs)[math.ceil(len(xs)*p/100)-1]


def analyze(path):
    with path.open(newline='') as f:
        rows=[{k:(v if k=='mode' else float(v)) for k,v in row.items()} for row in csv.DictReader(f)]
    if len(rows)!=14400 or any(not math.isfinite(v) for r in rows for k,v in r.items() if k!='mode'):
        raise ValueError('Expected eight complete 4 s blocks at 480 frames per batch')
    for block,mode in enumerate(('poll','event','event','poll')*2):
        data=[r for r in rows if r['block']==block]
        chunks=[r for r in data if not r['packet_ms']]
        if len(chunks)!=400 or any(r['mode']!=mode for r in data):
            raise ValueError('Missing batch or mode change')
        for i,c in enumerate(chunks):
            if (c['frame']!=480*i or c['batch']!=i or c['frames']!=480 or
                    (i and c['flags']) or (i and c['stamp_us']<=chunks[i-1]['stamp_us']) or
                    c['read_us']<c['stamp_us']+10000):
                raise ValueError(f'Bad batch at {block}/{i}')
        bysize={}
        for ms in (20,10,5):
            lane=[r for r in data if r['packet_ms']==ms]
            if len(lane)!=4000//ms:
                raise ValueError('Packet count')
            for j,r in enumerate(lane):
                end=(j+1)*ms*48
                i=(end-1)//480
                c=chunks[i]
                if ms==20:
                    mid=(c['stamp_us']+chunks[i-1]['stamp_us'])/2+5000
                else:
                    mid=c['stamp_us']+((end-1)%480+1)/.048-ms*500
                if (r['batch']!=i or r['frame']!=end or abs(mid-r['mid_us'])>.01 or
                        c['read_us']!=r['read_us'] or not r['done_us']>=r['begin_us']>=r['read_us']):
                    raise ValueError(f'Invalid packet in block {block}')
            lane=lane[500//ms:]
            enc=[r['done_us']-r['begin_us'] for r in lane]
            delay=[(r['read_us']-r['mid_us']+e)/1000 for r,e in zip(lane,enc)]
            serial=[(r['done_us']-r['mid_us'])/1000 for r in lane]
            intervals=[(b['done_us']-a['done_us'])/1000 for a,b in zip(lane,lane[1:])]
            span=20//ms
            bysize[ms]=[mean(delay[i:i+span]) for i in range(0,len(delay),span)]
            gain=[a-b for a,b in zip(bysize[20],bysize[ms])]
            pairs=0
            if ms==5:
                pairs=sum(t<1 for t in intervals[::2])
            yield [block,mode,ms,len(lane),*(round(x,4) for x in
                (mean(delay),pct(delay,95),mean(gain),pct(gain,5),pct(gain,95),mean(serial),
                 mean(enc),pct(intervals,95))),pairs]


def main():
    source=Path(sys.argv[1]) if len(sys.argv)>1 else DATA/'capture.csv'
    dest=source.with_name(source.stem+'_summary.csv')
    records=list(analyze(source))
    with dest.open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(FIELDS)
        out.writerows(records)
    for mode in ('poll','event'):
        for ms in (20,10,5):
            g=[r for r in records if r[1:3]==[mode,ms]]
            print(mode,ms,'mean, median block p95, gain, serial, sub-ms pairs',
                  round(mean(r[4] for r in g),3),round(median(r[5] for r in g),3),
                  round(mean(r[6] for r in g),3),round(mean(r[9] for r in g),3),sum(r[-1] for r in g))


if __name__=='__main__':
    main()
