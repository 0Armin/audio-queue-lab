"""Locate long intervals relative to the phone's socket observation."""
import csv
from wifi import DATA, measurements, metrics


def summarize(trace, path):
    sends, arms = measurements(path)
    for lane, rows in zip(('control','reserve'), arms):
        if len(rows)!=4400 or any(r['packet']!=i for i,r in enumerate(rows)):
            raise ValueError('Need consecutive observations')
        for threshold in (15,20,25):
            counts = {k:[0,0,0] for k in ('send_rx','rx','ready_only','short')}
            for i in range(200,4400):
                a,b=rows[i-1:i+1]
                sent=sends[i]['send_us']-sends[i-1]['send_us']
                rx=b['rx_us']-a['rx_us']
                ready=b['ready_us']-a['ready_us']
                frames=192*(b['empty']-a['empty'])+b['padded']-a['padded']
                if min(sent,rx,ready,frames)<0:
                    raise ValueError('Nonmonotone trace')
                limit=1000*threshold
                if rx>limit:
                    key='send_rx' if sent>limit else 'rx'
                else:
                    key='ready_only' if ready>limit else 'short'
                group=counts[key]
                group[0]+=1
                group[1]+=int(frames>0)
                group[2]+=int(frames)
            total=sum(g[2] for g in counts.values())
            if sum(g[0] for g in counts.values())!=4200 or round(total/48,2)!=metrics(rows[199:])['missing_ms']:
                raise ValueError('Counter accounting')
            for category,(n,affected,frames) in counts.items():
                yield [trace,lane,threshold,category,n,affected,round(frames/48,3),
                       round(100*frames/total,2) if total else '']


if __name__=='__main__':
    with (DATA/'gaps.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['trace','lane','threshold_ms','category','intervals','affected','missing_ms','pct_missing'])
        for trace,path in [('initial',DATA),('paced',DATA/'paced'),('acoustic',DATA/'acoustic')]:
            out.writerows(summarize(trace,path))
